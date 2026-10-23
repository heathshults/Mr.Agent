"""Test doubles shared across the suite."""

from dataclasses import dataclass, field
from typing import Any

import pytest
from langchain_core.messages import AIMessage
from langgraph.checkpoint.memory import MemorySaver

from app.graph import build_graph
from app.memory import InMemoryStore
from app.sandbox import SandboxResult
from app.schemas import (
    CodeBundle,
    CodeFile,
    RouteDecision,
    UINode,
    WireframeSpec,
)


class _Runnable:
    def __init__(self, queue: list[Any], prompts: list[Any]) -> None:
        self._queue = queue
        self._prompts = prompts

    def invoke(self, messages: list[Any]) -> Any:
        self._prompts.append(messages)
        item = self._queue.pop(0) if len(self._queue) > 1 else self._queue[0]
        if isinstance(item, Exception):
            raise item
        return item


@dataclass
class ScriptedLLM:
    """Returns queued structured outputs per schema; the last queued item repeats."""

    structured: dict[type, list[Any]] = field(default_factory=dict)
    text: str = "Local test advice."
    prompts: dict[str, list[Any]] = field(default_factory=dict)

    def factory(self, role: str) -> "ScriptedLLM":
        return self

    def with_structured_output(self, schema: type, **_: Any) -> _Runnable:
        return _Runnable(self.structured[schema], self.prompts.setdefault(schema.__name__, []))

    def invoke(self, messages: list[Any]) -> AIMessage:
        self.prompts.setdefault("text", []).append(messages)
        return AIMessage(content=self.text)


class FakeSandbox:
    def __init__(self, results: list[SandboxResult]) -> None:
        self._results = results
        self.calls: list[tuple[dict[str, str], str]] = []

    def run(self, files: dict[str, str], command: str) -> SandboxResult:
        self.calls.append((files, command))
        return self._results.pop(0) if len(self._results) > 1 else self._results[0]


def bundle(content: str = "print(1)") -> CodeBundle:
    return CodeBundle(
        summary="Built a thing.",
        files=[CodeFile(path="main.py", content=content)],
        command="python -m unittest",
    )


def wireframe() -> WireframeSpec:
    return WireframeSpec(
        title="Login",
        description="A login card.",
        root=UINode(component="Card", children=[UINode(component="Button", text="Go")]),
    )


def route(name: str) -> RouteDecision:
    return RouteDecision(route=name, confidence=1.0, reason=f"because {name}")


@pytest.fixture
def memory() -> InMemoryStore:
    return InMemoryStore()


@pytest.fixture
def make_graph(memory):
    def _make(llm: ScriptedLLM, sandbox: FakeSandbox | None = None, max_fix_attempts: int = 3):
        return build_graph(
            llm_factory=llm.factory,
            sandbox=sandbox or FakeSandbox([SandboxResult(True, "ok", 0)]),
            memory=memory,
            checkpointer=MemorySaver(),
            max_fix_attempts=max_fix_attempts,
        )

    return _make
