"""HTTP API and the web page. Answers can be streamed step by step as server-sent events."""

import hmac
import json
import queue
import threading
from collections.abc import Iterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated, Any

from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from pydantic import BaseModel, Field

from . import __version__
from .config import Settings, get_settings
from .index import IndexNotReady
from .llm import LLMError, LLMNotConfigured
from .models import Result
from .service import MAX_QUESTION, Assistant, Mode
from .trace import Step, TraceRecord, load

_PAGE = Path(__file__).parent / "static" / "index.html"


class Question(BaseModel):
    question: str = Field(min_length=1, max_length=MAX_QUESTION)
    mode: Mode = "auto"


def create_app(settings: Settings | None = None, assistant: Assistant | None = None) -> FastAPI:
    settings = settings or get_settings()
    slots = threading.BoundedSemaphore(settings.max_concurrent_questions)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        # Loading the models here, not on the first question, makes a bad setup fail at start-up.
        app.state.assistant = assistant or Assistant(settings)
        yield

    app = FastAPI(title="Research Paper Assistant", version=__version__, lifespan=lifespan)

    def authorise(authorization: Annotated[str, Header()] = "") -> None:
        keys = settings.api_key_set
        token = authorization.removeprefix("Bearer ").encode()
        if keys and not any(hmac.compare_digest(token, k.encode()) for k in keys):
            raise HTTPException(401, "missing or wrong API key", {"WWW-Authenticate": "Bearer"})

    def take_slot() -> None:
        if not slots.acquire(blocking=False):
            raise HTTPException(429, "too many questions at once; try again shortly", {"Retry-After": "10"})

    guarded = [Depends(authorise)]

    @app.exception_handler(IndexNotReady)
    async def not_ready(_: Request, e: IndexNotReady) -> JSONResponse:
        return JSONResponse({"detail": str(e)}, 503)

    @app.exception_handler(LLMError)
    async def model_failed(_: Request, e: LLMError) -> JSONResponse:
        return JSONResponse({"detail": str(e)}, 503 if isinstance(e, LLMNotConfigured) else 502)

    @app.exception_handler(ValueError)
    async def bad_value(_: Request, e: ValueError) -> JSONResponse:
        return JSONResponse({"detail": str(e)}, 422)

    @app.post("/v1/ask", dependencies=guarded)
    def ask(q: Question, request: Request) -> Result:
        take_slot()
        try:
            return request.app.state.assistant.ask(q.question, q.mode)
        finally:
            slots.release()

    @app.post("/v1/ask/stream", dependencies=guarded)
    def ask_stream(q: Question, request: Request) -> StreamingResponse:
        """Events: `step` for each finished step, then one `result` or one `error`."""
        take_slot()
        events: queue.Queue[tuple[str, dict[str, Any]] | None] = queue.Queue()

        def work() -> None:
            try:
                result = request.app.state.assistant.ask(q.question, q.mode, lambda s: events.put(("step", _brief(s))))
                events.put(("result", result.model_dump()))
            except (LLMError, IndexNotReady, ValueError) as e:
                events.put(("error", {"detail": str(e)}))
            except Exception:
                events.put(("error", {"detail": "something went wrong on the server; the trace has the details"}))
                raise
            finally:
                slots.release()  # held by the work, not the connection: a reader who leaves frees nothing early
                events.put(None)

        def stream() -> Iterator[str]:
            while True:
                try:
                    event = events.get(timeout=15)
                except queue.Empty:
                    yield ": still working\n\n"  # keeps proxies from closing a quiet connection
                    continue
                if event is None:
                    return
                yield f"event: {event[0]}\ndata: {json.dumps(event[1])}\n\n"

        threading.Thread(target=work, daemon=True).start()
        return StreamingResponse(stream(), media_type="text/event-stream", headers={"Cache-Control": "no-cache"})

    @app.get("/v1/papers", dependencies=guarded)
    def papers(request: Request) -> list[dict[str, str]]:
        return [
            {"paper_id": p.paper_id, "short": p.short, "title": p.title, "year": p.published, "url": p.url}
            for p in request.app.state.assistant.box.papers.values()
        ]

    @app.get("/v1/runs/{run_id}", dependencies=guarded)
    def run(run_id: str) -> TraceRecord:
        record = load(run_id, settings.runs_dir)
        if record is None:
            raise HTTPException(404, "no such run")
        return record

    @app.get("/healthz")
    def healthy() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/readyz")
    def ready(request: Request) -> dict[str, Any]:
        index = request.app.state.assistant.box.index
        index.require()
        return {"status": "ready", "passages": index.count()}

    @app.get("/", include_in_schema=False)
    def page() -> FileResponse:
        return FileResponse(_PAGE)

    return app


def _brief(s: Step) -> dict[str, Any]:
    return s.model_dump(include={"i", "kind", "name", "seconds", "input", "output", "error"})
