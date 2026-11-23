"""Scripted stand-in for a real model so the full UI/graph/sandbox path can be demoed offline.

Enabled with MR_AGENT_DEMO=1. Responses are canned, but the code route is real: the files
are executed in the Docker sandbox, and the first attempt contains a deliberate bug so you
can watch the self-correction loop fix it.
"""

import re
from typing import Any

from langchain_core.messages import AIMessage

from app.nodes import BUILD_FAILURE_MARKER
from app.schemas import CodeBundle, CodeFile, Insights, RouteDecision, UINode, WireframeSpec

DESIGN_WORDS = {"design", "wireframe", "layout", "screen", "mockup", "ui", "page", "dashboard"}
CODE_WORDS = {"build", "code", "write", "implement", "function", "fix", "script", "test", "create"}

_BUGGY_MODULE = '''import re


def slugify(text: str) -> str:
    """Turn text into a URL-friendly slug."""
    return re.sub(r"[^a-z0-9]+", "-", text.lower())
'''
_FIXED_MODULE = '''import re


def slugify(text: str) -> str:
    """Turn text into a URL-friendly slug."""
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
'''
_TESTS = """import unittest

from slugger import slugify


class SlugifyTests(unittest.TestCase):
    def test_basic(self):
        self.assertEqual(slugify("Hello, World!"), "hello-world")

    def test_collapses_separators(self):
        self.assertEqual(slugify("  a --- b  "), "a-b")


if __name__ == "__main__":
    unittest.main()
"""


def _words(text: str) -> set[str]:
    return set(re.findall(r"[a-z]+", text.lower()))


def _last_human(messages: list[Any]) -> str:
    for message in reversed(messages):
        if getattr(message, "type", "") == "human":
            return str(message.content)
    return ""


def _text_field(label: str, **props: str | bool) -> UINode:
    return UINode(component="TextField", props={"fullWidth": True, **props}, text=label)


def _wireframe() -> WireframeSpec:
    return WireframeSpec(
        title="Sign-in screen",
        description="Demo wireframe: a centred card with credentials and a submit button.",
        root=UINode(
            component="Container",
            props={"maxWidth": "xs"},
            children=[
                UINode(
                    component="Card",
                    children=[
                        UINode(component="Typography", props={"variant": "h5"}, text="Sign in"),
                        UINode(
                            component="Stack",
                            props={"spacing": 2},
                            children=[
                                _text_field("Email", type="email"),
                                _text_field("Password", type="password"),
                                UINode(
                                    component="Button",
                                    props={"variant": "contained"},
                                    text="Continue",
                                ),
                            ],
                        ),
                    ],
                )
            ],
        ),
    )


class _DemoStructured:
    def __init__(self, schema: type) -> None:
        self._schema = schema

    def invoke(self, messages: list[Any]) -> Any:
        name = self._schema.__name__
        if name == RouteDecision.__name__:
            words = _words(_last_human(messages))
            if words & DESIGN_WORDS:
                return RouteDecision(
                    route="design", confidence=0.9, reason="Demo: UI-related request."
                )
            if words & CODE_WORDS:
                return RouteDecision(
                    route="code", confidence=0.9, reason="Demo: software-building request."
                )
            return RouteDecision(route="advisor", confidence=0.9, reason="Demo: general question.")
        if name == Insights.__name__:
            return Insights(insights=["Demo insight: the supplied data was scanned for errors."])
        if name == WireframeSpec.__name__:
            return _wireframe()
        if name == CodeBundle.__name__:
            retry = BUILD_FAILURE_MARKER in str(messages[0].content)
            return CodeBundle(
                summary="Demo: a slugify() helper with unit tests.",
                files=[
                    CodeFile(path="slugger.py", content=_FIXED_MODULE if retry else _BUGGY_MODULE),
                    CodeFile(path="test_slugger.py", content=_TESTS),
                ],
                command="python -m unittest discover -v",
            )
        raise ValueError(f"DemoLLM cannot produce {name}")


class DemoLLM:
    def __init__(self, role: str) -> None:
        self.role = role

    def with_structured_output(self, schema: type, **_: Any) -> _DemoStructured:
        return _DemoStructured(schema)

    def invoke(self, messages: list[Any]) -> AIMessage:
        return AIMessage(
            content=(
                "(Demo mode) Recommended approach: keep the service layered, inject "
                "dependencies, validate inputs at the boundary, and cover each module with "
                "unit tests. Point LLM_BASE_URL at a model server to get real answers."
            )
        )
