"""Regression tests for behaviour observed with a real local model."""

from langchain_core.exceptions import OutputParserException
from langchain_core.messages import HumanMessage
from pydantic import ValidationError

from app.nodes import CODE_FAILURE_MESSAGE, DESIGN_FAILURE_MESSAGE
from app.sandbox import SandboxResult
from app.schemas import CodeBundle, RouteDecision, UINode, WireframeSpec
from tests.conftest import FakeSandbox, ScriptedLLM, bundle, route, wireframe


def run(graph, text, verify=True):
    return graph.invoke(
        {"messages": [HumanMessage(content=text)], "verify": verify},
        {"configurable": {"thread_id": "t"}},
    )


def test_non_scalar_props_such_as_sx_are_dropped_not_fatal():
    node = UINode.model_validate(
        {
            "component": "Card",
            "props": {"variant": "outlined", "sx": {"p": 4, "width": 400}, "tags": ["a"]},
            "children": [{"component": "Button", "props": {"sx": {"m": 1}}}],
        }
    )
    assert node.props == {"variant": "outlined"}
    assert node.children[0].props == {}


def test_non_dict_props_become_empty():
    assert UINode.model_validate({"component": "Box", "props": "oops"}).props == {}


def test_designer_retries_once_after_malformed_output(make_graph):
    bad = OutputParserException("bad tool args")
    llm = ScriptedLLM(
        structured={RouteDecision: [route("design")], WireframeSpec: [bad, wireframe()]}
    )
    result = run(make_graph(llm), "Design a login page")

    assert result["wireframe_spec"]["title"] == "Login"
    assert len(llm.prompts["WireframeSpec"]) == 2


def test_designer_degrades_gracefully_when_output_stays_invalid(make_graph):
    llm = ScriptedLLM(
        structured={RouteDecision: [route("design")], WireframeSpec: [OutputParserException("x")]}
    )
    result = run(make_graph(llm), "Design a login page")

    assert result["wireframe_spec"] is None
    assert result["messages"][-1].content == DESIGN_FAILURE_MESSAGE


def test_coder_with_invalid_output_skips_the_sandbox_and_reports(make_graph):
    try:
        CodeBundle.model_validate({"files": "not-a-list"})
    except ValidationError as exc:
        invalid = exc
    llm = ScriptedLLM(structured={RouteDecision: [route("code")], CodeBundle: [invalid]})
    sandbox = FakeSandbox([SandboxResult(True, "", 0)])
    result = run(make_graph(llm, sandbox), "Build something")

    assert sandbox.calls == []
    assert result["coder_failed"] is True
    assert result["messages"][-1].content == CODE_FAILURE_MESSAGE


def test_coder_drops_garbage_file_paths_so_they_cannot_poison_retries(make_graph):
    from app.schemas import CodeFile

    garbled = CodeBundle(
        summary="x",
        files=[
            CodeFile(path="ok.py", content="1"),
            CodeFile(path='}"\\n2,"Another \\', content="junk"),
        ],
        command="true",
    )
    llm = ScriptedLLM(structured={RouteDecision: [route("code")], CodeBundle: [garbled]})
    sandbox = FakeSandbox([SandboxResult(True, "OK", 0)])
    result = run(make_graph(llm, sandbox), "Build it")

    assert list(result["files"]) == ["ok.py"]
    assert result["build_passed"] is True


def test_server_side_tool_call_parse_failure_is_retried(make_graph):
    import httpx
    import openai

    response = httpx.Response(500, request=httpx.Request("POST", "http://x"))
    server_error = openai.InternalServerError(
        "Failed to parse input at pos 6631", response=response, body=None
    )
    llm = ScriptedLLM(
        structured={RouteDecision: [route("code")], CodeBundle: [server_error, bundle("ok")]}
    )
    result = run(make_graph(llm, FakeSandbox([SandboxResult(True, "OK", 0)])), "Build it")

    assert result["build_passed"] is True


def test_unrelated_server_errors_still_propagate(make_graph):
    import httpx
    import openai
    import pytest

    response = httpx.Response(500, request=httpx.Request("POST", "http://x"))
    boom = openai.InternalServerError("database exploded", response=response, body=None)
    llm = ScriptedLLM(structured={RouteDecision: [boom]})
    with pytest.raises(openai.InternalServerError):
        run(make_graph(llm), "hi")


def test_coder_recovers_when_the_retry_is_valid(make_graph):
    llm = ScriptedLLM(
        structured={
            RouteDecision: [route("code")],
            CodeBundle: [OutputParserException("bad"), bundle("good")],
        }
    )
    result = run(make_graph(llm, FakeSandbox([SandboxResult(True, "OK", 0)])), "Build it")

    assert result["build_passed"] is True
    assert result["files"]["main.py"] == "good"


def test_coder_failed_flag_is_reset_each_turn(make_graph):
    llm = ScriptedLLM(structured={RouteDecision: [route("code")], CodeBundle: [bundle()]})
    graph = make_graph(llm)
    assert run(graph, "first")["coder_failed"] is False
    assert run(graph, "second")["coder_failed"] is False
