"""Run from the staged Vercel directory with the project's Python interpreter."""

import json
import sys
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path.cwd()))
from api.index import app, httpx
from fastapi.testclient import TestClient

client = TestClient(app)
q = "Which embedding model did Voyager use for its skill library?"
for name in ("groq", "gemini", "local"):
    headers = {"X-Citefold-Provider": name, "X-Provider-Key": "mock-key-only"}

    def response(url, name=name, **kw):
        assert name != "local"
        assert "mock-key-only" in str(kw["headers"])
        assert "mock-key-only" not in str(kw.get("json"))
        assert ("groq.com/" if name == "groq" else "googleapis.com/") in url
        if name == "groq":
            if "json" not in kw:
                assert url.endswith("/v1/models")
                return httpx.Response(
                    200, request=httpx.Request("GET", url), json={"data": [{"id": "openai/gpt-oss-120b"}]}
                )
            assert kw["json"]["model"] == "openai/gpt-oss-120b"
        data = (
            {
                "choices": [{"message": {"content": "Answer [1]"}}],
                "usage": {"prompt_tokens": 120, "completion_tokens": 10},
            }
            if name == "groq"
            else {
                "candidates": [{"content": {"parts": [{"text": "Answer [1]"}]}}],
                "usageMetadata": {"promptTokenCount": 120, "totalTokenCount": 130},
            }
        )
        return httpx.Response(200, request=httpx.Request("GET", url), json=data)

    with patch.object(httpx, "get", response), patch.object(httpx, "post", response):
        assert client.post("/v1/session/" + name, headers=headers).status_code == 200
        res = client.post("/v1/ask/stream", headers=headers, json={"question": q})
        assert "mock-key-only" not in res.text
        result = json.loads(res.text.split("event: result\ndata: ")[1])
        hit = result["answer"]["citations"][0]
        assert hit["page"] == 6
        if name != "local":
            assert result["answer"]["text"] == "Answer [1]"
        assert client.get("/v1/papers/2305.16291/pages/6", params={"quote": hit["quote"]}).json()["marks"]
        print(name, "passed")

# A provider that refuses must reach the reader as a sentence, in the shape the page expects.
refused = httpx.Response(429, request=httpx.Request("POST", "https://api.groq.com"), json={})
with patch.object(httpx, "post", lambda *_, **__: refused):
    headers = {"X-Citefold-Provider": "groq", "X-Provider-Key": "mock-key-only"}
    res = client.post("/v1/ask/stream", headers=headers, json={"question": q})
    assert "rate limit" in json.loads(res.text.split("event: error\ndata: ")[1])["detail"]
    print("provider error passed")

for reply in ("Missing source", "Invalid source [999]"):
    with patch("api.index.remote", return_value=(reply, 12, 4)) as model:
        res = client.post("/v1/ask/stream", headers=headers, json={"question": q})
        answer = json.loads(res.text.split("event: result\ndata: ")[1])["answer"]
        assert answer["status"] == "answered" and reply not in answer["text"]
        assert "Passages from the papers [1]" in answer["text"]
        assert model.call_count == 2
        assert answer["citations"][0]["page"] == 6

with patch("api.index.remote", side_effect=[("Missing", 10, 2), ("Agent Workflow Memory [1]", 20, 5)]) as model:
    res = client.post("/v1/ask/stream", headers=headers, json={"question": "AWM"})
    result = json.loads(res.text.split("event: result\ndata: ")[1])
    assert result["answer"]["text"] == "Agent Workflow Memory [1]"
    assert result["usage"]["input_tokens"] == 30 and result["usage"]["output_tokens"] == 7
    first = result["answer"]["citations"][0]
    assert "Agent Workflow Memory (AWM)" in first["quote"] and first["quote"].endswith(".")
    assert client.get("/v1/papers/{}/pages/1".format(first["paper_id"]), params={"quote": first["quote"]}).json()[
        "marks"
    ]
    assert "Try again" in model.call_args.args[2]


with patch("api.index.remote") as model:
    res = client.post("/v1/ask/stream", headers=headers, json={"question": "zznocorpusmatchzz"})
    assert json.loads(res.text.split("event: result\ndata: ")[1])["answer"]["status"] == "not_found"
    model.assert_not_called()
print("citation and empty search checks passed")
