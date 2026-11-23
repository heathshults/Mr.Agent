"""Structured outputs the agents ask the LLM to produce."""

from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator

Route = Literal["advisor", "design", "code", "out_of_scope"]


class RouteDecision(BaseModel):
    """Which specialist should handle the user's latest request."""

    route: Route = Field(
        description="advisor: questions, advice, analysis of logs/data. "
        "design: UI wireframes, layouts, screens. "
        "code: write, build, fix or test software. "
        "out_of_scope: not about software engineering or UI design (e.g. legal, medical, "
        "travel, general trivia)."
    )
    confidence: float = Field(
        ge=0,
        le=1,
        description="How sure you are of the route: 1 = certain, 0.5 = torn between options, "
        "0 = no idea.",
    )
    reason: str = Field(description="One short sentence explaining the choice.")
    referral: str | None = Field(
        default=None,
        description="If out_of_scope, one short suggestion of where the user could go instead.",
    )
    clarifying_question: str | None = Field(
        default=None,
        description="If confidence is below 0.7, one short question that would settle the route.",
    )


class Insights(BaseModel):
    """Technical findings extracted from user-supplied logs or data."""

    insights: list[str] = Field(default_factory=list, description="Concise factual findings.")


class UINode(BaseModel):
    """One node of a MUI component tree."""

    component: str = Field(description="MUI component name, e.g. Grid, Card, Button, TextField.")
    props: dict[str, Any] = Field(
        default_factory=dict, description="Simple scalar MUI props only, e.g. variant, color, size."
    )
    text: str | None = Field(default=None, description="Text content or label, if any.")
    children: list["UINode"] = Field(default_factory=list)

    @field_validator("props", mode="before")
    @classmethod
    def keep_scalar_props(cls, value: Any) -> dict[str, str | int | float | bool]:
        """Drop objects/arrays (e.g. `sx`) that models like to add; the UI only renders scalars."""
        if not isinstance(value, dict):
            return {}
        return {k: v for k, v in value.items() if isinstance(v, str | int | float | bool)}


class WireframeSpec(BaseModel):
    """A screen wireframe expressed as a MUI component tree."""

    title: str
    description: str
    root: UINode


class CodeFile(BaseModel):
    path: str = Field(description="Relative file path, e.g. app/slug.py")
    content: str


class CodeBundle(BaseModel):
    """Complete set of files to run, plus the command that verifies them."""

    summary: str = Field(description="What was built or changed, in two sentences.")
    files: list[CodeFile]
    command: str = Field(description="Shell command that runs the tests, e.g. python -m unittest")
