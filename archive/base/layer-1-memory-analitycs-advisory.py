# Wrapper for memory, analytics, and advisory nodes.
# This layer fetches cross-session developer data from your main database and Vector DB to ground the LLM in the specific engineer's history and requirements.
from base.ProjectState import ProjectState
from langchain_core.messages import SystemMessage
from langchain_openai import ChatOpenAI

def memory_retrieval_node(state: ProjectState):
    user_id = state["user_id"]
    project_id = state["project_id"]

    # Simulated connection to external databases
    user_profile = f"User {user_id} prefers strict TypeScript, Next.js App Router, Fastify backend, and Tailwind."
    past_project_context = f"Project {project_id} previously deployed v1.0.1 with strict linting rules."

    memory_context = SystemMessage(
        content=f"[SYSTEM MEMORY INJECTION]\nUser Profile: {user_profile}\nPast Architecture: {past_project_context}"
    )
    return {"messages": [memory_context]}

def analytics_node(state: ProjectState):
    last_message = state["messages"][-1].content.lower()
    insights = []

    if "analyze logs" in last_message or "error code" in last_message:
        insights.append("Identified severe memory pressure on database connections during high throughput.")

    return {"extracted_insights": insights}

def advisor_node(state: ProjectState):
    llm = ChatOpenAI(model="gpt-4o", temperature=0.2)

    system_prompt = (
        "You are an Elite AI Systems Architect and Strategic Advisor. "
        "Review historical context and extracted technical insights to output "
        "concrete architectural instructions enforcing production best practices."
    )

    messages = [SystemMessage(content=system_prompt)] + state["messages"]
    response = llm.invoke(messages)
    return {"messages": [response]}