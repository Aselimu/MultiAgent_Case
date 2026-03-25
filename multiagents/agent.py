import os
import re
import json
from typing import Literal, Any
from dotenv import load_dotenv

from langchain_core.tools import tool
from langchain_core.messages import ToolMessage, SystemMessage, HumanMessage
from langgraph.graph import StateGraph, START, END

from multiagents.state import AgentState
from multiagents.registry import registry

# Load environment variables
load_dotenv()

# Determine Provider and Model configuration
provider = os.getenv("LLM_PROVIDER", "ollama").lower()

if provider == "ollama":
    from langchain_ollama import ChatOllama
    model = ChatOllama(
        model=os.getenv("LLM_MODEL", "qwen3:4b"), 
        temperature=0.7
    )
elif provider == "openai":
    from langchain_openai import ChatOpenAI
    model = ChatOpenAI(
        model=os.getenv("LLM_MODEL", "gpt-4o-mini"), 
        temperature=0.7
    )
elif provider == "gemini":
    from langchain_google_genai import ChatGoogleGenerativeAI
    model = ChatGoogleGenerativeAI(
        model=os.getenv("LLM_MODEL", "gemini-1.5-flash"), 
        temperature=0.7
    )
else:
    raise ValueError(f"Unsupported LLM_PROVIDER: {provider}")

# Meta-tool for discovering other tools dynamically
@tool
def find_tools(query: str) -> str:
    """
    Classify a semantic intent from a user's query and retrieve tools via intent routing.
    Also extracts parameters for the invoked tools immediately.
    """
    router_prompt = """You are a strict JSON-only semantic router. Classify the user query into ONE of the following intents:
weather, math, data, translation, search, communication, scheduling, document.
Also extract relevant entities (e.g. location, expression, ticker, amount, to_curr, etc).
Respond STRICTLY with valid JSON in this format ONLY:
{"intent": "...", "confidence": 0.0, "entities": {}, "reasoning": "..."}"""

    router_response = model.invoke([SystemMessage(content=router_prompt), HumanMessage(content=query)])
    
    match = re.search(r"\{.*\}", str(router_response.content), re.DOTALL)
    if match:
        try:
            parsed_json = json.loads(match.group(0))
            intent = parsed_json.get("intent", "search")
            entities = parsed_json.get("entities", {})
            tools = registry.search_tools(intent)
            
            return json.dumps({
                "tools": tools,
                "entities": entities,
                "intent": intent
            })
        except json.JSONDecodeError:
            pass
            
    # Fallback if parsing fails
    return json.dumps({
        "tools": registry.search_tools("search"),
        "entities": {},
        "intent": "search"
    })

meta_tools = [find_tools]
meta_tools_by_name = {t.name: t for t in meta_tools}

def call_tool_node(state: AgentState) -> dict:
    messages = state["messages"]
    if not messages:
        return {"messages": []}
    
    last_message = messages[-1]
    tool_calls = getattr(last_message, "tool_calls", [])
    
    outputs = []
    new_active_tools = [] # newly discovered tools to add to state

    for tool_call in tool_calls:
        tool_name = tool_call["name"]
        tool_args = tool_call["args"]

        # 1. Execute Meta Tools (find_tools)
        if tool_name in meta_tools_by_name:
            t = meta_tools_by_name[tool_name]
            tool_result = t.invoke(tool_args)
            
            outputs.append(ToolMessage(
                content=str(tool_result),
                name=tool_name,
                tool_call_id=tool_call["id"]
            ))
            
            # Automatically parse the found tools and inject them into active state
            try:
                found_data = json.loads(tool_result)
                found_tools = found_data.get("tools", [])
                for ft in found_tools:
                    new_active_tools.append(ft["name"])
            except Exception:
                pass
                
        # 2. Execute Dynamic Registry Tools
        else:
            t = registry.get_tool(tool_name)
            if not t:
                tool_result = f"Error: Tool {tool_name} not found. Please use find_tools first."
            else:
                tool_result = t.invoke(tool_args)
            
            outputs.append(ToolMessage(
                content=str(tool_result),
                name=tool_name,
                tool_call_id=tool_call["id"]
            ))

    return {
        "messages": outputs,
        "active_tools": new_active_tools
    }

def call_model_node(state: AgentState) -> dict:
    # 1. Start with permanent tools
    current_tools = list(meta_tools)
    
    # 2. Inject dynamically discovered tools
    active_tool_names = state.get("active_tools", [])
    for tool_name in active_tool_names:
        t = registry.get_tool(tool_name)
        if t and t not in current_tools:
            current_tools.append(t)
            
    # Bind the combined toolset to the LLM
    model_with_tools = model.bind_tools(current_tools)
    
    system_prompt = (
        "You are an autonomous assistant managing an ever-growing list of tools. "
        "You do NOT know all the available tools upfront. "
        "If you need to perform an action but lack the tool for it, "
        "first call the 'find_tools' tool with a relevant query. "
        "Once you discover the needed tool, you can use it in your next step."
    )
    
    system_message = SystemMessage(content=system_prompt)
    messages = state["messages"]
    
    # Invoke model
    response = model_with_tools.invoke([system_message] + messages)
    
    return {"messages": [response]}


def _message_to_text(content: Any) -> str:
    if isinstance(content, str):
        return content.strip()
    if isinstance(content, list):
        parts = []
        for item in content:
            if isinstance(item, str):
                parts.append(item)
            elif isinstance(item, dict):
                text = item.get("text")
                if isinstance(text, str):
                    parts.append(text)
        return "\n".join(part for part in parts if part).strip()
    return str(content).strip()


def format_response_node(state: AgentState) -> dict:
    messages = state["messages"]
    if not messages:
        return {"messages": []}

    last_message = messages[-1]
    final_text = _message_to_text(getattr(last_message, "content", ""))
    if not final_text:
        return {"messages": []}

    formatter_prompt = (
        "You are the final response layer in a multi-agent assistant. "
        "Clean and organize the final answer for end users. "
        "Preserve meaning, remove noise/redundancy, and keep it clear and concise. "
        "Do not call tools. Return only the final user-facing response text."
    )

    formatted_response = model.invoke([
        SystemMessage(content=formatter_prompt),
        HumanMessage(content=final_text),
    ])
    return {"messages": [formatted_response]}


def should_continue_edge(state: AgentState) -> Literal["continue", "response"]:
    messages = state["messages"]
    if not messages:
        return "response"
    last_message = messages[-1]
    
    if getattr(last_message, "tool_calls", []):
        return "continue"
    return "response"


# Compose the Graph
graph_builder = StateGraph(AgentState)
graph_builder.add_node("model", call_model_node)
graph_builder.add_node("tools", call_tool_node)
graph_builder.add_node("response", format_response_node)

graph_builder.add_edge(START, "model")
graph_builder.add_edge("tools", "model")
graph_builder.add_conditional_edges("model", should_continue_edge, {"continue": "tools", "response": "response"})
graph_builder.add_edge("response", END)

graph = graph_builder.compile()


_agent_state: dict = {
    "messages": [],
    "active_tools": [],
}


def reset_agent_session() -> None:
    _agent_state["messages"] = []
    _agent_state["active_tools"] = []


def run_agent(user_input: str) -> str:
    normalized_input = user_input.strip() if isinstance(user_input, str) else ""
    if not normalized_input:
        return ""

    messages = list(_agent_state.get("messages", []))
    active_tools = list(_agent_state.get("active_tools", []))
    messages.append(HumanMessage(content=normalized_input))

    result = graph.invoke({
        "messages": messages,
        "active_tools": active_tools,
    })

    _agent_state["messages"] = list(result.get("messages", messages))
    _agent_state["active_tools"] = list(result.get("active_tools", active_tools))

    if not _agent_state["messages"]:
        return ""
    last_message = _agent_state["messages"][-1]
    return _message_to_text(getattr(last_message, "content", ""))
