import operator
from typing import TypedDict, Annotated, List
from langchain_core.messages import BaseMessage
from langgraph.graph.message import add_messages

def merge_tools(existing: List[str], new: List[str]) -> List[str]:
    """Custom reducer for active_tools to keep only unique tool names over time."""
    if existing is None:
        existing = []
    if new is None:
        new = []
    return list(set(existing + new))

class AgentState(TypedDict):
    messages: Annotated[list[BaseMessage], add_messages]
    active_tools: Annotated[list[str], merge_tools]
