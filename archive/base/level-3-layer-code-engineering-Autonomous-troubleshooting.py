def full_stack_coder_node(state: ProjectState):
    llm = ChatOpenAI(model="claude-3-5-sonnet", temperature=0.0) # Using coding specific models

    system_prompt = (
        "You are a Senior Full-Stack Engineer. Generate or patch the application files. "
        "Modify the current codebase file map accordingly. Avoid partial code implementations."
    )

    # Send current codebase map alongside the instruction thread
    code_context = f"Current Codebase: {json.dumps(state['current_codebase'])}"
    if state.get("build_errors"):
        code_context += f"\nPREVIOUS BUILD FAILURE ERROR LOGS:\n{state['build_errors']}"

    messages = [SystemMessage(content=system_prompt), SystemMessage(content=code_context)] + state["messages"]
    response = llm.invoke(messages)

    # Custom parser translates LLM blocks into updated file structures
    updated_files = {"src/app/page.tsx": "export default function Page() { return <div>Hello App</div> }"}

    return {"current_codebase": updated_files, "build_errors": None}

def code_compiler_node(state: ProjectState):
    """
    Simulates writing files to an isolated Sandbox Runtime environment
    and executing standard compiler / testing suites.
    """
    codebase = state["current_codebase"]

    # Concrete automated checking simulation
    if "src/app/page.tsx" in codebase and "export default" not in codebase["src/app/page.tsx"]:
        return {
            "build_errors": "Compilation Error: Component missing default export configuration.",
            "test_results": {"passed": False}
        }

    return {"build_errors": None, "test_results": {"passed": True}}

# Conditional routing edge logic
def routing_troubleshooter_edge(state: ProjectState):
    if state.get("build_errors"):
        # Route back into full_stack_coder to analyze its error log and refactor
        return "full_stack_coder"
    # Proceed out of the loop if build passes successfully
    return "supervisor"