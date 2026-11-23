# This layer converts functional requirements into UI structure and triggers generative assets.
import json

def wireframe_node(state: ProjectState):
    llm = ChatOpenAI(model="gpt-4o", temperature=0.1)

    prompt = (
        "Generate a structured UI framework layout matching the project requirements. "
        "Output standard CSS Flexbox/Grid layouts mapped structurally as JSON layout objects."
    )

    response = llm.invoke([SystemMessage(content=prompt)] + state["messages"])

    # Save the structured schematic representation to state
    return {"wireframe_spec": response.content}

def asset_generator_node(state: ProjectState):
    # In practice, initialize an API client like OpenAI, Stability AI, or Imagen
    # client = OpenAI()

    last_msg = state["messages"][-1].content
    generated_images = []

    if "create logo" in last_msg.lower() or "generate product image" in last_msg.lower():
        # response = client.images.generate(model="dall-e-3", prompt=last_msg, n=1, size="1024x1024")
        # generated_images.append({"logo": response.data[0].url})
        generated_images.append({"logo_placeholder.png": "https://images.api.internal/mock-asset-url.png"})

    return {"generated_assets": generated_images}