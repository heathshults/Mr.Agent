from langchain_core.exceptions import OutputParserException
from langchain_core.messages import HumanMessage

from app.nodes import BUILD_FAILURE_MARKER
from app.sandbox import SandboxResult
from app.schemas import CodeBundle, Insights, RouteDecision, WireframeSpec
from tests.conftest import FakeSandbox, ScriptedLLM, bundle, route, wireframe


def run(graph, text, thread="t1", user="u1", project="p1", verify=True):
    return graph.invoke(
        {
            "messages": [HumanMessage(content=text)],
            "user_id": user,
            "project_id": project,
            "verify": verify,
        },
        {"configurable": {"thread_id": thread}},
    )


def test_advisor_route_extracts_insights_and_answers(make_graph):
    llm = ScriptedLLM(
        structured={
            RouteDecision: [route("advisor")],
            Insights: [Insights(insights=["DB CPU at 89%"])],
        },
        text="Add connection pooling.",
    )
    result = run(make_graph(llm), "Analyze these logs: error timeout on checkout")

    assert result["route"] == "advisor"
    assert result["extracted_insights"] == ["DB CPU at 89%"]
    assert result["messages"][-1].content == "Add connection pooling."
    assert "DB CPU at 89%" in llm.prompts["text"][0][0].content


def test_analytics_is_skipped_for_short_non_data_messages(make_graph):
    llm = ScriptedLLM(structured={RouteDecision: [route("advisor")]})
    result = run(make_graph(llm), "What is hexagonal architecture?")

    assert result["extracted_insights"] == []
    assert Insights.__name__ not in llm.prompts


def test_design_route_returns_wireframe(make_graph):
    llm = ScriptedLLM(structured={RouteDecision: [route("design")], WireframeSpec: [wireframe()]})
    result = run(make_graph(llm), "Design a login page")

    assert result["wireframe_spec"]["root"]["component"] == "Card"
    assert "Login" in result["messages"][-1].content


def test_code_route_self_heals_after_a_failed_build(make_graph):
    llm = ScriptedLLM(
        structured={
            RouteDecision: [route("code")],
            CodeBundle: [bundle("broken"), bundle("fixed")],
        }
    )
    sandbox = FakeSandbox([SandboxResult(False, "AssertionError", 1), SandboxResult(True, "OK", 0)])
    result = run(make_graph(llm, sandbox), "Write a slugify function")

    assert result["build_passed"] is True
    assert result["fix_attempts"] == 2
    assert result["files"]["main.py"] == "fixed"
    first, second = llm.prompts["CodeBundle"][0][0].content, llm.prompts["CodeBundle"][1][0].content
    assert BUILD_FAILURE_MARKER not in first
    assert BUILD_FAILURE_MARKER in second
    assert "AssertionError" in second
    assert "passed" in result["messages"][-1].content


def test_code_route_stops_after_max_attempts(make_graph):
    llm = ScriptedLLM(structured={RouteDecision: [route("code")], CodeBundle: [bundle()]})
    sandbox = FakeSandbox([SandboxResult(False, "boom", 1)])
    result = run(make_graph(llm, sandbox, max_fix_attempts=2), "Build something")

    assert result["build_passed"] is False
    assert result["fix_attempts"] == 2
    assert len(sandbox.calls) == 2
    assert "still failing" in result["messages"][-1].content


def test_sandbox_exception_is_reported_as_failed_build(make_graph):
    class ExplodingSandbox:
        def run(self, files, command):
            raise RuntimeError("docker down")

    llm = ScriptedLLM(structured={RouteDecision: [route("code")], CodeBundle: [bundle()]})
    result = run(make_graph(llm, ExplodingSandbox(), max_fix_attempts=1), "Build it")

    assert result["build_passed"] is False
    assert "docker down" in result["build_output"]


def test_unparseable_router_output_falls_back_to_advisor(make_graph):
    llm = ScriptedLLM(structured={RouteDecision: [OutputParserException("bad json")]})
    result = run(make_graph(llm), "hello there")

    assert result["route"] == "advisor"
    assert result["messages"][-1].content == "Local test advice."


def test_thread_history_and_per_turn_state_across_turns(make_graph):
    llm = ScriptedLLM(
        structured={
            RouteDecision: [route("advisor"), route("design")],
            WireframeSpec: [wireframe()],
        }
    )
    graph = make_graph(llm)
    run(graph, "first question")
    second = run(graph, "now design a screen")

    humans = [m.content for m in second["messages"] if m.type == "human"]
    assert humans == ["first question", "now design a screen"]
    assert second["route"] == "design"
    assert second["build_passed"] is None


def test_long_term_memory_is_recalled_in_a_new_thread(make_graph, memory):
    llm = ScriptedLLM(structured={RouteDecision: [route("advisor")]}, text="Use FastAPI.")
    graph = make_graph(llm)
    run(graph, "I always build with FastAPI", thread="t1")
    run(graph, "Which framework do I use with FastAPI?", thread="t2")

    system_prompt = llm.prompts["text"][-1][0].content
    assert "FastAPI" in system_prompt
    assert "No stored memory yet." not in system_prompt


def test_memory_failures_do_not_break_the_run(make_graph, memory):
    class BrokenMemory:
        def add(self, *a):
            raise RuntimeError("db down")

        def search(self, *a, **k):
            raise RuntimeError("db down")

    from langgraph.checkpoint.memory import MemorySaver

    from app.graph import build_graph

    llm = ScriptedLLM(structured={RouteDecision: [route("advisor")]})
    graph = build_graph(
        llm_factory=llm.factory,
        sandbox=FakeSandbox([SandboxResult(True, "", 0)]),
        memory=BrokenMemory(),
        checkpointer=MemorySaver(),
    )
    assert run(graph, "hi")["messages"][-1].content == "Local test advice."


def test_code_without_verify_returns_plain_text_and_never_touches_the_sandbox(make_graph):
    llm = ScriptedLLM(
        structured={RouteDecision: [route("code")]}, text="```js\nconsole.log(1)\n```"
    )
    sandbox = FakeSandbox([SandboxResult(True, "ok", 0)])
    result = run(make_graph(llm, sandbox), "Write a fetch interceptor in JavaScript", verify=False)

    assert result["messages"][-1].content == "```js\nconsole.log(1)\n```"
    assert sandbox.calls == []
    assert CodeBundle.__name__ not in llm.prompts
