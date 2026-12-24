"""HTTP API and the web page. Answers can be streamed step by step as server-sent events."""

import base64
import hashlib
import hmac
import json
import logging
import queue
import re
import threading
import time
import traceback
from collections.abc import Callable, Iterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated, Any

from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from pydantic import BaseModel, Field

from . import __version__, ops
from .config import Settings, get_settings
from .index import INDEX_DOWN, IndexNotReady
from .llm import LLMError, LLMNotConfigured
from .models import Result
from .service import MAX_QUESTION, Assistant, Mode
from .trace import Step, TraceRecord, load

_PAGE = Path(__file__).parent / "static" / "index.html"
# The page's one script is allowed by its hash, so a script that slipped into an answer would not run.
_SCRIPT = base64.b64encode(
    hashlib.sha256(re.findall(r"<script>(.*?)</script>", _PAGE.read_text(), re.S)[0].encode()).digest()
).decode()
_PAGE_HEADERS = {
    "Content-Security-Policy": f"default-src 'none'; script-src 'sha256-{_SCRIPT}'; style-src 'unsafe-inline'; "
    "connect-src 'self'; img-src data:; base-uri 'none'; form-action 'none'; frame-ancestors 'none'",
    "Referrer-Policy": "no-referrer",
}
_INDEX_DOWN = "the search index is not reachable; try again shortly"


class Question(BaseModel):
    question: str = Field(min_length=1, max_length=MAX_QUESTION)
    mode: Mode = "auto"


def create_app(settings: Settings | None = None, assistant: Assistant | None = None) -> FastAPI:
    settings = settings or get_settings()
    slots = threading.BoundedSemaphore(settings.max_concurrent_questions)
    budget = ops.DailyBudget(settings.daily_budget_usd, settings.runs_dir)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        # Loading the models here, not on the first question, makes a bad setup fail at start-up.
        app.state.assistant = assistant or Assistant(settings)
        stop = threading.Event()
        if settings.trace_days:
            threading.Thread(
                target=ops.prune_daily, args=(settings.runs_dir, settings.trace_days, stop), daemon=True
            ).start()
        yield
        stop.set()

    app = FastAPI(title="Research Paper Assistant", version=__version__, lifespan=lifespan)

    def authorise(authorization: Annotated[str, Header()] = "") -> None:
        keys = settings.api_key_set
        token = authorization.removeprefix("Bearer ").encode()
        if keys and not any(hmac.compare_digest(token, k.encode()) for k in keys):
            raise HTTPException(401, "missing or wrong API key", {"WWW-Authenticate": "Bearer"})

    def take_slot() -> None:
        if wait := budget.wait():
            raise HTTPException(
                429, "today's spending limit is reached; it resets at midnight UTC", {"Retry-After": str(wait)}
            )
        if not slots.acquire(blocking=False):
            raise HTTPException(429, "too many questions at once; try again shortly", {"Retry-After": "10"})

    def answer(q: Question, request: Request, show: Callable[[Step], None] | None = None) -> Result:
        """Asks, and logs how it went without logging what was asked."""
        started = time.monotonic()
        key = ops.key_name(request.headers.get("authorization", "").removeprefix("Bearer "))

        def on_step(s: Step) -> None:
            budget.add(s.usage.cost_usd)
            if show:
                show(s)

        try:
            r: Result = request.app.state.assistant.ask(q.question, q.mode, on_step)
        except Exception as e:
            seconds = round(time.monotonic() - started, 2)
            expected = isinstance(e, (LLMError, IndexNotReady, ValueError))
            detail = {} if expected else {"trace": traceback.format_exc()}
            ops.event("failed", logging.ERROR, key=key, seconds=seconds, error=type(e).__name__, **detail)
            raise
        ops.event(
            "answered", key=key, run_id=r.run_id, mode=r.mode, status=r.answer.status, seconds=r.seconds,
            tool_calls=r.tool_calls, tokens=r.usage.total_tokens, cost_usd=round(r.usage.cost_usd, 4),
        )  # fmt: skip
        return r

    guarded = [Depends(authorise)]

    @app.middleware("http")
    async def headers(request: Request, call_next: Any) -> Any:
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        return response

    @app.exception_handler(IndexNotReady)
    async def not_ready(_: Request, e: IndexNotReady) -> JSONResponse:
        return JSONResponse({"detail": str(e)}, 503)

    async def index_down(_: Request, e: Exception) -> JSONResponse:
        return JSONResponse({"detail": _INDEX_DOWN}, 503)

    for kind in INDEX_DOWN:
        app.add_exception_handler(kind, index_down)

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
            return answer(q, request)
        finally:
            slots.release()

    @app.post("/v1/ask/stream", dependencies=guarded)
    def ask_stream(q: Question, request: Request) -> StreamingResponse:
        """Events: `step` for each finished step, then one `result` or one `error`."""
        take_slot()
        events: queue.Queue[tuple[str, dict[str, Any]] | None] = queue.Queue()

        def work() -> None:
            try:
                result = answer(q, request, lambda s: events.put(("step", _brief(s))))
                events.put(("result", result.model_dump()))
            except (LLMError, IndexNotReady, ValueError) as e:
                events.put(("error", {"detail": str(e)}))
            except INDEX_DOWN:
                events.put(("error", {"detail": _INDEX_DOWN}))
            except Exception:  # already logged
                events.put(("error", {"detail": "something went wrong on the server; its log has the details"}))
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
        return FileResponse(_PAGE, headers=_PAGE_HEADERS)

    return app


def _brief(s: Step) -> dict[str, Any]:
    return s.model_dump(include={"i", "kind", "name", "seconds", "input", "output", "error"})
