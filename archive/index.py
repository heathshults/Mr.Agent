import os
import subprocess
from google import genai
from google.genai import types

# 1. Define the actual tools the agent can use
def read_file(path: str) -> str:
    """Reads the contents of a local file."""
    with open(path, "r") as f:
        return f.read()

def write_file(path: str, content: str) -> str:
    """Writes or overwrites content to a local file."""
    with open(path, "w") as f:
        f.write(content)
    return f"Successfully wrote to {path}"

def execute_bash(command: str) -> str:
    """Executes a terminal or shell command safely."""
    try:
        res = subprocess.run(command, shell=True, capture_output=True, text=True, timeout=15)
        return f"STDOUT:\n{res.stdout}\nSTDERR:\n{res.stderr}"
    except Exception as e:
        return f"Execution failed: {str(e)}"

# Map string names to the executable Python functions
tools_map = {
    "read_file": read_file,
    "write_file": write_file,
    "execute_bash": execute_bash
}

# 2. Initialize the model and session memory
client = genai.Client()
model_id = "gemini-2.0-flash" 

# Provide system instructions enforcing how the agent should think
system_instruction = (
    "You are an autonomous AI coding agent. Use tools to view files, write code, "
    "and run bash commands (e.g., pytest, python) to verify your work. "
    "Always run tests to ensure your code works before declaring victory."
)

chat = client.chats.create(
    model=model_id,
    config=types.GenerateContentConfig(
        system_instruction=system_instruction,
        tools=[read_file, write_file, execute_bash] # Register tools with LLM
    )
)

# 3. The Agent Loop (Observe -> Think -> Act)
def run_agent(user_goal: str, max_steps: int = 10):
    print(f"🚀 Starting agent with goal: {user_goal}\n")
    
    # Send initial goal to start the process
    response = chat.send_message(user_goal)
    
    for step in range(max_steps):
        # Check if the LLM wants to call a tool
        if not response.function_calls:
            print("🏁 Agent finished the task!")
            print(response.text)
            break
            
        # If the LLM requested tool executions, handle them
        tool_responses = []
        for call in response.function_calls:
            print(f"🛠️ [Step {step+1}] Agent is calling tool '{call.name}' with args: {call.args}")
            
            tool_func = tools_map[call.name]
            # Execute the local python function using arguments provided by the LLM
            result = tool_func(**call.args) 
            
            # Package result back up for the model
            tool_responses.append(
                types.Part.from_function_response(name=call.name, response={"result": result})
            )
            
        # Send the tool output back into the conversation history
        response = chat.send_message(tool_responses)

# 4. Run your coding agent
run_agent("Create a python file called math_utils.py with a fibonacci function, then write a test file and run it.")
