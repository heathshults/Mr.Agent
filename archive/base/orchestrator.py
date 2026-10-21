from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import MemorySaver

# 1. Instantiate state graph builder
workflow = StateGraph(ProjectState)

# 2. Add System Processing Nodes
workflow.add_node("memory_retriever", memory_retrieval_node)
workflow.add_node("analytics_engine", analytics_node)
workflow.add_node("advisor_expert", advisor_node)
workflow.add_node("wireframe_designer", wireframe_node)
workflow.add_node("asset_creator", asset_generator_node)
workflow.add_node("full_stack_coder", full_stack_coder_node)
workflow.add_node("code_compiler", code_compiler_node)

# 3. Dynamic Router Definition
def supervisor_router(state: ProjectState):
    msg = state["messages"][-1].content.lower()
    if "design" in msg or "wireframe" in msg or "logo" in msg:
        return "wireframe_designer"
    elif "build" in msg or "code" in msg or "fix" in msg:
        return "full_stack_coder"
    elif "analyze" in msg or "advice" in msg:
        return "analytics_engine"
    return END

# 4. Bind Structural Path Mapping Rules
workflow.add_edge(START, "memory_retriever")

# Route through base configuration into the supervisor router
workflow.add_conditional_edges("memory_retriever", supervisor_router, {
    "wireframe_designer": "wireframe_designer",
    "full_stack_coder": "full_stack_coder",
    "analytics_engine": "analytics_engine",
    END: END
})

# Layout Wireframe & Asset Path Flow
workflow.add_edge("wireframe_designer", "asset_creator")
workflow.add_edge("asset_creator", END)

# Analytics & Advisory Flow
workflow.add_edge("analytics_engine", "advisor_expert")
workflow.add_edge("advisor_expert", END)

# Engineering Cyclic Loop Registration
workflow.add_edge("full_stack_coder", "code_compiler")
workflow.add_conditional_edges("code_compiler", routing_troubleshooter_edge, {
    "full_stack_coder": "full_stack_coder",
    "supervisor": END
})

# 5. Compile with Persistent Checkpointing Session Storage
checkpointer = MemorySaver()
multi_agent_system = workflow.compile(checkpointer=checkpointer)

print("Autonomous Agent Mesh successfully initialized and compiled.")