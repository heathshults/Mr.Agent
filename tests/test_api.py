import json
import logging

import pytest
from fastapi.testclient import TestClient
from langgraph.checkpoint.memory import MemorySaver

from app.api import create_app
from app.config import Settings
from app.graph import build_graph
from app.llm import MissingApiKeyError
from app.sandbox import SandboxResult
from app.schemas import CodeBundle, RouteDecision
from tests.conftest import FakeSandbox, ScriptedLLM, bundle, route


@pytest.fixture
def settings():
    return Settings(
        llm_api_key=None,
        llm_base_url="http://x",
        llm_timeout_seconds=5,
        model="m",
        router_model="m",
        database_url=None,
        max_fix_attempts=3,
        sandbox_image="img",
        sandbox_timeout_seconds=5,
        demo_mode=False,
        cors_origins=("http://localhost:3000",),
    )


def client_for(graph, settings):
    return TestClient(create_app(graph=graph, settings=settings))


def parse_sse(body: str):
    events = []
    for block in filter(None, body.split("\n\n")):
        lines = dict(line.split(": ", 1) for line in block.splitlines())
        events.append((lines["event"], json.loads(lines["data"])))
    return events


def test_health(make_graph, settings):
    with client_for(make_graph(ScriptedLLM()), settings) as client:
        body = client.get("/api/health").json()
    assert body["status"] == "ok"
    assert body["memory_backend"] == "injected"
    assert body["llm_configured"] is False


def test_chat_returns_reply_and_reuses_thread(make_graph, settings):
    llm = ScriptedLLM(structured={RouteDecision: [route("advisor")]}, text="Hello!")
    with client_for(make_graph(llm), settings) as client:
        first = client.post("/api/chat", json={"message": "hi"}).json()
        assert first["reply"] == "Hello!"
        assert first["route"] == "advisor"
        again = client.post(
            "/api/chat", json={"message": "again", "thread_id": first["thread_id"]}
        ).json()
        assert again["thread_id"] == first["thread_id"]
        history = client.get(f"/api/threads/{first['thread_id']}").json()["messages"]
    assert [m["role"] for m in history] == ["user", "assistant", "user", "assistant"]


def test_chat_code_route_includes_files_and_build(make_graph, settings):
    llm = ScriptedLLM(structured={RouteDecision: [route("code")], CodeBundle: [bundle()]})
    graph = make_graph(llm, FakeSandbox([SandboxResult(True, "OK", 0)]))
    with client_for(graph, settings) as client:
        body = client.post("/api/chat", json={"message": "build it", "verify": True}).json()
    assert body["files"] == {"main.py": "print(1)"}
    assert body["build"]["passed"] is True
    assert body["build"]["attempts"] == 1


def test_stream_emits_steps_then_final(make_graph, settings):
    llm = ScriptedLLM(structured={RouteDecision: [route("code")], CodeBundle: [bundle()]})
    sandbox = FakeSandbox([SandboxResult(False, "x", 1), SandboxResult(True, "", 0)])
    with client_for(make_graph(llm, sandbox), settings) as client:
        response = client.post("/api/chat/stream", json={"message": "build it", "verify": True})
    events = parse_sse(response.text)
    kinds = [kind for kind, _ in events]
    nodes = [data["node"] for kind, data in events if kind == "step"]

    assert kinds[0] == "start" and kinds[-1] == "final"
    assert nodes == [
        "intake",
        "supervisor",
        "full_stack_coder",
        "code_runner",
        "full_stack_coder",
        "code_runner",
        "finalize",
    ]
    assert events[-1][1]["build"]["attempts"] == 2


def test_stream_logs_steps_without_prompt_or_response(make_graph, settings, caplog):
    llm = ScriptedLLM(structured={RouteDecision: [route("advisor")]}, text="private response")
    with (
        caplog.at_level(logging.INFO, logger="uvicorn.error.mr_agent"),
        client_for(make_graph(llm), settings) as client,
    ):
        response = client.post("/api/chat/stream", json={"message": "private prompt"})

    assert parse_sse(response.text)[-1][0] == "final"
    assert "Agent run started" in caplog.text
    assert "node=supervisor" in caplog.text
    assert "Agent run completed" in caplog.text
    assert "private prompt" not in caplog.text
    assert "private response" not in caplog.text


def test_missing_api_key_is_reported_clearly(settings):
    def factory(role):
        raise MissingApiKeyError("No LLM API key is set.")

    graph = build_graph(
        llm_factory=factory,
        sandbox=FakeSandbox([SandboxResult(True, "", 0)]),
        checkpointer=MemorySaver(),
    )
    with client_for(graph, settings) as client:
        plain = client.post("/api/chat", json={"message": "hi"})
        stream = client.post("/api/chat/stream", json={"message": "hi"})
    assert plain.status_code == 503
    assert "API key" in plain.json()["detail"]
    assert parse_sse(stream.text)[-1][1]["code"] == "missing_api_key"


@pytest.mark.parametrize(
    "payload",
    [{"message": ""}, {"message": "x" * 8001}, {"message": "hi", "thread_id": "../bad"}, {}],
)
def test_invalid_requests_are_rejected(make_graph, settings, payload):
    with client_for(make_graph(ScriptedLLM()), settings) as client:
        assert client.post("/api/chat", json=payload).status_code == 422


def test_unexpected_errors_do_not_leak_details(make_graph, settings):
    llm = ScriptedLLM(structured={RouteDecision: [RuntimeError("secret internals")]})
    with client_for(make_graph(llm), settings) as client:
        response = client.post("/api/chat", json={"message": "hi"})
    assert response.status_code == 502
    assert "secret" not in response.text
