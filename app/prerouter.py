"""Deterministic pre-routing for unambiguous requests, run before the LLM router."""

import re

ACTION = r"(write|give|show|create|generate|build|implement|make|example|snippet|sample)"
CODE_WORD = (
    r"(css|scss|sass|html|javascript|typescript|python|java|golang|rust|sql|regex|bash|"
    r"snippet|function|script|class|code)"
)
DESIGN_WORD = r"(wireframe|mockup|mock-up|screen|layout|page|design|dashboard)"

_CODE_RULE = re.compile(
    rf"\b{ACTION}\b.*\b{CODE_WORD}\b|\b{CODE_WORD}\b.*\b{ACTION}\b", re.IGNORECASE
)
_DESIGN_ONLY = re.compile(r"\b(wireframe|mockup|mock-up)\b", re.IGNORECASE)
_ANY_DESIGN = re.compile(rf"\b{DESIGN_WORD}\b", re.IGNORECASE)


def pre_route(text: str) -> str | None:
    """Return 'code' or 'design' when the request is unambiguous, else None (ask the LLM).

    Requests mentioning both code and design words are left to the model.
    """
    if _DESIGN_ONLY.search(text):
        return "design"
    if _CODE_RULE.search(text) and not _ANY_DESIGN.search(text):
        return "code"
    return None
