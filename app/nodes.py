"""Agent nodes. Each node is a method so dependencies (LLM, memory, sandbox) are injected."""

import json
import logging
from dataclasses import dataclass
from typing import Any

import openai
from langchain_core.exceptions import OutputParserException
from langchain_core.messages import AIMessage, BaseMessage, SystemMessage
from pydantic import ValidationError

from app.llm import CODER_ROLE, ROUTER_ROLE, LLMFactory, structured
from app.memory import MemoryStore
from app.sandbox import Sandbox, is_safe_path
from app.schemas import CodeBundle, Insights, RouteDecision, WireframeSpec
from app.state import ProjectState

logger = logging.getLogger(__name__)

DEFAULT_USER = "anonymous"
DEFAULT_PROJECT = "default"
ANALYTICS_HINTS = ("log", "error", "exception", "stack", "trace", "metric", "latency", "cpu")
ANALYTICS_MIN_CHARS = 200
ROUTE_FALLBACK = "advisor"
STRUCTURED_RETRIES = 1
DESIGN_FAILURE_MESSAGE = (
    "I couldn't produce a valid wireframe this time. Please try again or rephrase the request."
)
CODE_FAILURE_MESSAGE = (
    "❌ The model did not return valid code. Please try again or rephrase the request."
)
_PARSE_ERRORS = (OutputParserException, ValidationError)
_PARSE_FAILURE_MARKER = "Failed to parse"


def _is_server_parse_failure(exc: Exception) -> bool:
    """The local inference server could not parse the model's tool call (HTTP 500)."""
    return isinstance(exc, openai.APIStatusError) and _PARSE_FAILURE_MARKER in str(exc)


ROUTER_PROMPT = (
    "You are the supervisor of an engineering assistant. Choose exactly one specialist for the "
    "user's latest request, using the conversation for context. "
    "advisor = conceptual questions, explanations, advice, architecture, analysis of logs or data. "
    "design = ONLY requests to design a visual screen, page layout or wireframe for a product. "
    "code = any request for code, a snippet, a code example or syntax (in any language, "
    "including CSS, HTML, SQL), or to write, build, fix or test software. "
    "A request for an example of a language feature is code, not design."
)
ADVISOR_PROMPT = (
    "You are an elite AI systems architect and strategic advisor. Give concrete, actionable "
    "guidance that enforces production engineering best practices. Be concise."
)
ANALYTICS_PROMPT = (
    "Extract concise, factual technical findings (errors, bottlenecks, anomalies, root-cause "
    "hints) from the user's message. Return an empty list if there is nothing to analyse."
)
DESIGN_PROMPT = (
    "You are a senior product designer. Produce a screen wireframe as a tree of Material UI "
    "(MUI) components that a React developer can implement directly. Use real MUI component "
    "names (Box, Stack, Grid, Card, Typography, TextField, Button, AppBar, ...) and keep the "
    "tree focused on the requested screen."
)
BUILD_FAILURE_MARKER = "PREVIOUS BUILD FAILURE:"
CODE_WRITER_PROMPT = (
    "You are a senior software engineer. Write the requested code in whatever language or "
    "framework fits the request. For each file, write its path as a short heading, then the "
    "complete code in a fenced block tagged with the language. Follow with a brief note on "
    "how to use it. The user will copy the code into their own project, so do not add test "
    "harnesses unless they ask for them."
)
CODER_PROMPT = (
    "You are a senior software engineer. Write complete, working code with no placeholders. "
    "Constraints: the code runs in an offline Docker container with Python 3.13 and ONLY the "
    "standard library (no pip installs). ALWAYS include a separate test file named test_*.py "
    "using unittest with at least three test cases; a run that executes zero tests fails. Return every file that "
    "must exist (full contents, relative paths) and a shell `command` that runs the tests, "
    "normally `python -m unittest discover -v`. If a failed-build log is appended below, fix "
    "the root cause rather than weakening the tests."
)


@dataclass
class Agents:
    llm_factory: LLMFactory
    memory: MemoryStore
    sandbox: Sandbox
    max_fix_attempts: int = 3
    last_parse_error: str = ""

    # -- helpers ---------------------------------------------------------------------------
    @staticmethod
    def _text(message: BaseMessage) -> str:
        content = message.content
        return content if isinstance(content, str) else json.dumps(content)

    @classmethod
    def _last_user_text(cls, state: ProjectState) -> str:
        for message in reversed(state.get("messages", [])):
            if message.type == "human":
                return cls._text(message)
        return ""

    @staticmethod
    def _dialog(state: ProjectState) -> list[BaseMessage]:
        return [m for m in state.get("messages", []) if m.type in ("human", "ai")]

    def _prompt(self, system: str, state: ProjectState, extra: str = "") -> list[BaseMessage]:
        context = state.get("memory_context", "")
        head = f"{system}\n\nKnown context about this user/project:\n{context}"
        if extra:
            head += f"\n\n{extra}"
        return [SystemMessage(content=head), *self._dialog(state)]

    # -- nodes -----------------------------------------------------------------------------
    def intake(self, state: ProjectState) -> dict[str, Any]:
        user_id = state.get("user_id") or DEFAULT_USER
        project_id = state.get("project_id") or DEFAULT_PROJECT
        query = self._last_user_text(state)
        try:
            memories = self.memory.search(user_id, project_id, query)
        except Exception:  # memory is best-effort; never block the request
            logger.exception("Memory retrieval failed")
            memories = []
        context = "\n".join(f"- {m}" for m in memories) or "No stored memory yet."
        return {
            "user_id": user_id,
            "project_id": project_id,
            "memory_context": context,
            "route": "",
            "route_reason": "",
            "extracted_insights": [],
            "current_analytics_report": {},
            "wireframe_spec": None,
            "code_summary": "",
            "build_passed": None,
            "build_output": "",
            "coder_failed": False,
            "fix_attempts": 0,
        }

    def _ask(self, role: str, schema: type, messages: list[BaseMessage]) -> Any | None:
        """Invoke a structured-output call, retrying once on malformed output.

        Local models occasionally emit invalid tool arguments; returns None if every
        attempt is unparseable so callers can degrade gracefully instead of crashing.
        """
        runnable = structured(self.llm_factory(role), schema)
        for attempt in range(1 + STRUCTURED_RETRIES):
            try:
                return runnable.invoke(messages)
            except (*_PARSE_ERRORS, openai.APIStatusError) as exc:
                if isinstance(exc, openai.APIStatusError) and not _is_server_parse_failure(exc):
                    raise
                logger.warning(
                    "%s output unparseable (attempt %d): %s",
                    schema.__name__,
                    attempt + 1,
                    exc,
                    exc_info=True,
                )
                self.last_parse_error = f"{type(exc).__name__}: {str(exc)[:300]}"
        return None

    def supervisor(self, state: ProjectState) -> dict[str, Any]:
        decision = self._ask(ROUTER_ROLE, RouteDecision, self._prompt(ROUTER_PROMPT, state))
        if decision is None:
            logger.warning("Router output was unparseable; falling back to %s", ROUTE_FALLBACK)
            return {"route": ROUTE_FALLBACK, "route_reason": "Router fallback."}
        return {"route": decision.route, "route_reason": decision.reason}

    def analytics(self, state: ProjectState) -> dict[str, Any]:
        text = self._last_user_text(state)
        looks_like_data = len(text) >= ANALYTICS_MIN_CHARS or any(
            hint in text.lower() for hint in ANALYTICS_HINTS
        )
        if not looks_like_data:
            return {"extracted_insights": [], "current_analytics_report": {"insight_count": 0}}
        found = self._ask(
            "analytics", Insights, [SystemMessage(content=ANALYTICS_PROMPT), *self._dialog(state)]
        )
        insights = list(found.insights) if found else []
        return {
            "extracted_insights": insights,
            "current_analytics_report": {"insight_count": len(insights)},
        }

    def advisor(self, state: ProjectState) -> dict[str, Any]:
        insights = state.get("extracted_insights") or []
        extra = "Extracted technical insights:\n" + "\n".join(f"- {i}" for i in insights)
        response = self.llm_factory("advisor").invoke(
            self._prompt(ADVISOR_PROMPT, state, extra if insights else "")
        )
        return {"messages": [AIMessage(content=self._text(response))]}

    def designer(self, state: ProjectState) -> dict[str, Any]:
        spec = self._ask("designer", WireframeSpec, self._prompt(DESIGN_PROMPT, state))
        if spec is None:
            return {
                "wireframe_spec": None,
                "messages": [AIMessage(content=DESIGN_FAILURE_MESSAGE)],
            }
        reply = f"**{spec.title}** — {spec.description}"
        return {
            "wireframe_spec": spec.model_dump(),
            "messages": [AIMessage(content=reply)],
        }

    def code_writer(self, state: ProjectState) -> dict[str, Any]:
        """Plain-text code generation: no sandbox, any language, nothing to parse."""
        response = self.llm_factory(CODER_ROLE).invoke(self._prompt(CODE_WRITER_PROMPT, state))
        return {"messages": [AIMessage(content=self._text(response))]}

    def coder(self, state: ProjectState) -> dict[str, Any]:
        extra_parts = []
        existing = state.get("files") or {}
        if existing:
            extra_parts.append("CURRENT FILES:\n" + json.dumps(existing))
        if state.get("build_output") and state.get("build_passed") is False:
            extra_parts.append(f"{BUILD_FAILURE_MARKER}\n" + state["build_output"])
        bundle = self._ask(
            CODER_ROLE, CodeBundle, self._prompt(CODER_PROMPT, state, "\n\n".join(extra_parts))
        )
        if bundle is None:
            return {
                "coder_failed": True,
                "fix_attempts": state.get("fix_attempts", 0) + 1,
                "build_output": f"Model output was not valid: {self.last_parse_error}",
                "build_passed": False,
            }
        good = [f for f in bundle.files if is_safe_path(f.path)]
        if len(good) < len(bundle.files):
            logger.warning("Dropped %d file(s) with invalid paths", len(bundle.files) - len(good))
        merged = {**existing, **{f.path: f.content for f in good}}
        return {
            "files": merged,
            "run_command": bundle.command,
            "code_summary": bundle.summary,
            "coder_failed": False,
        }

    def after_coder(self, state: ProjectState) -> str:
        if not state.get("coder_failed"):
            return "code_runner"
        # Unparseable model output counts as an attempt; retry until the budget is spent.
        if state.get("fix_attempts", 0) >= self.max_fix_attempts:
            return "finalize"
        return "full_stack_coder"

    def runner(self, state: ProjectState) -> dict[str, Any]:
        attempts = state.get("fix_attempts", 0) + 1
        try:
            result = self.sandbox.run(state.get("files") or {}, state.get("run_command", ""))
            passed, output = result.passed, result.output
        except Exception as exc:
            logger.exception("Sandbox failed")
            passed, output = False, f"Sandbox error: {exc}"
        return {"build_passed": passed, "build_output": output, "fix_attempts": attempts}

    def after_runner(self, state: ProjectState) -> str:
        if state.get("build_passed") or state.get("fix_attempts", 0) >= self.max_fix_attempts:
            return "finalize"
        return "coder"

    def finalize(self, state: ProjectState) -> dict[str, Any]:
        route = state.get("route", "")
        update: dict[str, Any] = {}
        if route == "code" and state.get("verify"):
            attempts = state.get("fix_attempts", 0)
            if state.get("coder_failed"):
                outcome = CODE_FAILURE_MESSAGE
            elif state.get("build_passed"):
                status = f"✅ Tests passed in the sandbox after {attempts} attempt(s)."
                outcome = f"{state.get('code_summary', '')}\n\n{status}".strip()
            else:
                status = (
                    f"❌ Tests still failing after {attempts} attempt(s). "
                    "See the build output; tell me how you'd like to proceed."
                )
                outcome = f"{state.get('code_summary', '')}\n\n{status}".strip()
            update["messages"] = [AIMessage(content=outcome)]
        else:
            last_ai = next((m for m in reversed(state["messages"]) if m.type == "ai"), None)
            outcome = self._text(last_ai) if last_ai else ""

        try:
            self.memory.add(
                state.get("user_id") or DEFAULT_USER,
                state.get("project_id") or DEFAULT_PROJECT,
                f"[{route}] User asked: {self._last_user_text(state)[:300]} | "
                f"Outcome: {outcome[:500]}",
            )
        except Exception:
            logger.exception("Memory write failed")
        return update
