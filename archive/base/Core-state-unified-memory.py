from typing import Annotated, List, Dict, Any, Optional
from typing_extensions import TypedDict
from langchain_core.messages import BaseMessage
from langgraph.graph.message import add_messages

class ProjectState(TypedDict):
    # Short-term thread history
    messages: Annotated[List[BaseMessage], add_messages]

    # Metadata context
    user_id: str
    project_id: str

    # Brain & Analytics Layer
    extracted_insights: List[str]
    system_metrics: Dict[str, Any]

    # Coding Layer
    current_codebase: Dict[str, str]  # Filename -> File Contents
    build_errors: Optional[str]
    test_results: Dict[str, Any]

    # Design Layer
    wireframe_spec: Optional[str]      # Layout structure (JSON/Tailwind structural mappings)
    generated_assets: List[Dict[str, str]] # Asset Name -> Storage URL/Base64

    # Routing controls
    next_destination: str