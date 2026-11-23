from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import MemorySaver # Use PostgresSaver in production

# 1. Initialize the Graph
builder = StateGraph(AdvisorState)

# 2. Add our Brain Layers
builder.add_node("memory_retriever", memory_retrieval_node)
builder.add_node("analytics_engine", analytics_node)
builder.add_node("advisor_expert", advisor_node)

# 3. Define the Flow
builder.add_edge(START, "memory_retriever")
builder.add_edge("memory_retriever", "analytics_engine")
builder.add_edge("analytics_engine", "advisor_expert")
builder.add_edge("advisor_expert", END)

# 4. Compile with native Session Checkpointing
memory_checkpointer = MemorySaver()
compiled_brain_layer = builder.compile(checkpointer=memory_checkpointer)
