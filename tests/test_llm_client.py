"""Exercises the real ChatOpenAI client (the OpenAI-compatible path) against a local stub."""

import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import ClassVar

import pytest
from langchain_core.messages import HumanMessage
from langgraph.checkpoint.memory import MemorySaver

from app.config import Settings
from app.graph import build_graph
from app.llm import MissingApiKeyError, build_llm_factory
from app.sandbox import SandboxResult
from tests.conftest import FakeSandbox

TOOL_ARGS = {
    "RouteDecision": {"route": "advisor", "reason": "stub"},
    "Insights": {"insights": ["stub insight"]},
}


class _Handler(BaseHTTPRequestHandler):
    requests: ClassVar[list[dict]] = []

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        type(self).requests.append(
            {"path": self.path, "auth": self.headers.get("Authorization"), "body": body}
        )
        message: dict = {"role": "assistant", "content": "Grok says hi."}
        if body.get("tools"):
            name = body["tools"][0]["function"]["name"]
            message = {
                "role": "assistant",
                "content": None,
                "tool_calls": [
                    {
                        "id": "call_1",
                        "type": "function",
                        "function": {"name": name, "arguments": json.dumps(TOOL_ARGS[name])},
                    }
                ],
            }
        payload = {
            "id": "x",
            "object": "chat.completion",
            "created": 0,
            "model": body["model"],
            "choices": [{"index": 0, "message": message, "finish_reason": "stop"}],
            "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2},
        }
        data = json.dumps(payload).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args):
        pass


@pytest.fixture
def stub_server():
    _Handler.requests = []
    server = HTTPServer(("127.0.0.1", 0), _Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{server.server_port}/v1", _Handler.requests
    server.shutdown()


def settings(base_url: str, key: str | None) -> Settings:
    return Settings(
        llm_api_key=key,
        llm_base_url=base_url,
        llm_timeout_seconds=30,
        model="grok-test",
        router_model="grok-router",
        database_url=None,
        max_fix_attempts=3,
        sandbox_image="img",
        sandbox_timeout_seconds=5,
        demo_mode=False,
        cors_origins=(),
    )


def test_graph_runs_through_the_openai_compatible_client(stub_server):
    base_url, requests = stub_server
    graph = build_graph(
        llm_factory=build_llm_factory(settings(base_url, "test-key")),
        sandbox=FakeSandbox([SandboxResult(True, "", 0)]),
        checkpointer=MemorySaver(),
    )
    result = graph.invoke(
        {"messages": [HumanMessage(content="What is DDD?")]},
        {"configurable": {"thread_id": "t"}},
    )

    assert result["route"] == "advisor"
    assert result["messages"][-1].content == "Grok says hi."
    assert all(r["path"] == "/v1/chat/completions" for r in requests)
    assert all(r["auth"] == "Bearer test-key" for r in requests)
    models = {r["body"]["model"] for r in requests}
    assert models == {"grok-router", "grok-test"}


def test_missing_key_raises_a_clear_error():
    factory = build_llm_factory(settings("http://unused/v1", None))
    with pytest.raises(MissingApiKeyError, match="API key"):
        factory("advisor")
