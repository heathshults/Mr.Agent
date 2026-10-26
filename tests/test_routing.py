import pytest
from langchain_core.messages import HumanMessage

from app.nodes import DEFAULT_CLARIFY_QUESTION, OUT_OF_SCOPE_MESSAGE
from app.prerouter import pre_route
from app.schemas import RouteDecision
from tests.conftest import ScriptedLLM


def run(graph, text):
    return graph.invoke(
        {"messages": [HumanMessage(content=text)], "verify": False},
        {"configurable": {"thread_id": "t"}},
    )


def decision(route="code", confidence=0.5, question=None):
    return RouteDecision(
        route=route, confidence=confidence, reason="r", clarifying_question=question
    )


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("can you give an example of nested css with pseudo classes?", "code"),
        ("Write a Python function that parses CSV", "code"),
        ("Make a wireframe for a dashboard", "design"),
        ("Explain how CSS specificity works", None),
        ("Design a login screen", None),
        ("Write a function to design a page layout", None),
        ("What is the difference between REST and GraphQL?", None),
    ],
)
def test_pre_router(text, expected):
    assert pre_route(text) == expected


def test_prerouted_requests_skip_the_llm_router(make_graph):
    llm = ScriptedLLM(structured={RouteDecision: [decision("advisor", 1.0)]}, text="```css```")
    result = run(make_graph(llm), "Give an example of nested css")

    assert result["route"] == "code"
    assert "RouteDecision" not in llm.prompts


def test_confident_decision_routes_directly(make_graph):
    llm = ScriptedLLM(structured={RouteDecision: [decision("advisor", 0.9)]})
    result = run(make_graph(llm), "tell me about caching")
    assert result["route"] == "advisor"


def test_slightly_unsure_asks_the_user_a_question(make_graph):
    llm = ScriptedLLM(
        structured={RouteDecision: [decision("code", 0.5, "Code or a screen design?")]}
    )
    result = run(make_graph(llm), "help with my page")

    assert result["route"] == "clarify"
    assert result["messages"][-1].content == "Code or a screen design?"


def test_unsure_without_a_question_uses_the_default_one(make_graph):
    llm = ScriptedLLM(structured={RouteDecision: [decision("design", 0.4)]})
    result = run(make_graph(llm), "help with my page")
    assert result["messages"][-1].content == DEFAULT_CLARIFY_QUESTION


def test_zero_confidence_goes_straight_to_the_advisor(make_graph):
    llm = ScriptedLLM(structured={RouteDecision: [decision("design", 0.0)]}, text="Triaged.")
    result = run(make_graph(llm), "make it better")

    assert result["route"] == "advisor"
    assert result["messages"][-1].content == "Triaged."
    assert "advisor will triage" in result["route_reason"]


def test_routing_case_file_is_well_formed():
    import json
    from pathlib import Path

    cases = json.loads((Path(__file__).parent / "routing_cases.json").read_text())
    valid = {"advisor", "design", "code", "clarify", "out_of_scope"}
    assert len(cases) >= 20
    for case in cases:
        assert case["route"] in valid
        assert set(case.get("or", [])) <= valid


def test_out_of_scope_gets_a_polite_refusal_with_referral(make_graph):
    llm = ScriptedLLM(
        structured={
            RouteDecision: [
                RouteDecision(
                    route="out_of_scope",
                    confidence=0.95,
                    reason="medical",
                    referral="A doctor or pharmacist is the right resource.",
                )
            ]
        }
    )
    result = run(make_graph(llm), "What should I take for a headache?")

    assert result["route"] == "out_of_scope"
    reply = result["messages"][-1].content
    assert reply.startswith(OUT_OF_SCOPE_MESSAGE)
    assert "pharmacist" in reply
    assert "advisor" not in llm.prompts and "text" not in llm.prompts


def test_out_of_scope_without_referral_still_replies(make_graph):
    llm = ScriptedLLM(
        structured={
            RouteDecision: [RouteDecision(route="out_of_scope", confidence=0.9, reason="x")]
        }
    )
    result = run(make_graph(llm), "Plan my vacation")
    assert result["messages"][-1].content == OUT_OF_SCOPE_MESSAGE


def test_unsure_out_of_scope_asks_instead_of_refusing(make_graph):
    llm = ScriptedLLM(
        structured={
            RouteDecision: [RouteDecision(route="out_of_scope", confidence=0.5, reason="x")]
        }
    )
    assert run(make_graph(llm), "Tell me about licensing")["route"] == "clarify"
