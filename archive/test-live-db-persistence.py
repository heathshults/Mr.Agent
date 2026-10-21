# Configure a strict Thread ID for your project session
config = {"configurable": {"thread_id": "comm_project_2026_alpha"}}

# Initial Execution Loop (User introduces themselves)
initial_input = {
    "messages": [{"role": "user", "content": "Hi, I am building a custom analytics CRM. My code stack must use FastAPI."}],
    "user_id": "user_dev_99",
    "project_id": "e_comm_platform"
}

print("\n--- Running First Turn ---")
for event in compiled_system.stream(initial_input, config):
    print(event)

# --- SIMULATING AN APPLICATION SHUTDOWN / DISCONNECT ---
# Notice in the next step we pass NO input payload and NO user_id, 
# only the thread_id. LangGraph will reconstruct the state from Postgres.

print("\n--- Running Second Turn (Fetching from Postgres Memory) ---")
follow_up_input = {
    "messages": [{"role": "user", "content": "What framework did I tell you I was using again?"}]
}

for event in compiled_system.stream(follow_up_input, config):
    # The Advisor Agent will look at the history stored in Postgres and say: "You are using FastAPI."
    print(event)
