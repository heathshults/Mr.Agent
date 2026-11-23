"""Assembly of the multi-agent graph."""

from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph import END, START, StateGraph

from app.llm import LLMFactory
from app.memory import InMemoryStore, MemoryStore
from app.nodes import Agents
from app.sandbox import Sandbox
from app.state import ProjectState

ROUTES = {
    "advisor": "analytics_engine",
    "design": "wireframe_designer",
    "code": "code_writer",
    "code_verified": "full_stack_coder",
    "clarify": "clarify",
    "out_of_scope": "out_of_scope",
}


def pick_route(state) -> str:
    route = state.get("route") or "advisor"
    return "code_verified" if route == "code" and state.get("verify") else route


def build_graph(
    *,
    llm_factory: LLMFactory,
    sandbox: Sandbox,
    memory: MemoryStore | None = None,
    checkpointer: BaseCheckpointSaver | None = None,
    max_fix_attempts: int = 3,
):
    agents = Agents(
        llm_factory=llm_factory,
        memory=memory or InMemoryStore(),
        sandbox=sandbox,
        max_fix_attempts=max_fix_attempts,
    )
    builder = StateGraph(ProjectState)
    builder.add_node("intake", agents.intake)
    builder.add_node("supervisor", agents.supervisor)
    builder.add_node("analytics_engine", agents.analytics)
    builder.add_node("advisor_expert", agents.advisor)
    builder.add_node("wireframe_designer", agents.designer)
    builder.add_node("full_stack_coder", agents.coder)
    builder.add_node("code_writer", agents.code_writer)
    builder.add_node("code_runner", agents.runner)
    builder.add_node("finalize", agents.finalize)

    builder.add_edge(START, "intake")
    builder.add_edge("intake", "supervisor")
    builder.add_conditional_edges(
        "supervisor",
        pick_route,
        ROUTES,
    )
    builder.add_edge("code_writer", "finalize")
    builder.add_node("clarify", agents.clarify)
    builder.add_edge("clarify", "finalize")
    builder.add_node("out_of_scope", agents.out_of_scope)
    builder.add_edge("out_of_scope", "finalize")
    builder.add_edge("analytics_engine", "advisor_expert")
    builder.add_edge("advisor_expert", "finalize")
    builder.add_edge("wireframe_designer", "finalize")
    builder.add_conditional_edges(
        "full_stack_coder",
        agents.after_coder,
        {
            "code_runner": "code_runner",
            "full_stack_coder": "full_stack_coder",
            "finalize": "finalize",
        },
    )
    builder.add_conditional_edges(
        "code_runner",
        agents.after_runner,
        {"coder": "full_stack_coder", "finalize": "finalize"},
    )
    builder.add_edge("finalize", END)
    return builder.compile(checkpointer=checkpointer)
