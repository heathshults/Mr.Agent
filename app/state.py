"""Shared state for the whole agent mesh."""

from typing import Annotated, Any

from langchain_core.messages import BaseMessage
from langgraph.graph.message import add_messages
from typing_extensions import TypedDict


class ProjectState(TypedDict, total=False):
    # Conversation (persisted per thread by the checkpointer)
    messages: Annotated[list[BaseMessage], add_messages]

    # Identity
    user_id: str
    project_id: str

    # Per-turn working data (reset by the intake node every turn)
    route: str
    route_reason: str
    route_confidence: float
    clarifying_question: str
    referral: str
    memory_context: str
    extracted_insights: list[str]
    current_analytics_report: dict[str, Any]
    wireframe_spec: dict[str, Any] | None
    files: dict[str, str]
    run_command: str
    code_summary: str
    build_passed: bool | None
    build_output: str
    fix_attempts: int
    coder_failed: bool
    verify: bool
