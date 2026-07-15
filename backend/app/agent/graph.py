import json

from langchain_core.messages import SystemMessage, HumanMessage, AIMessage, ToolMessage
from langgraph.graph import StateGraph, END
from langgraph.prebuilt import ToolNode
from sqlalchemy.orm import Session

from app import models
from app.agent.llm import get_llm
from app.agent.state import AgentState
from app.agent.tools import ALL_TOOLS, request_ctx

SYSTEM_PROMPT = """You are the AI assistant embedded in a pharma field rep's CRM,
next to a "Log HCP Interaction" form. The rep talks to you in plain English and
you must drive the form using your tools -- you never ask the rep to fill the
form manually.

Guidelines:
- If the rep is describing a NEW interaction for the first time, call log_interaction.
- If the rep is correcting/amending an interaction already on the form
  (e.g. "sorry, actually..."), call edit_interaction so only the mentioned
  fields change.
- If the rep names an HCP you should verify/enrich, you may call search_hcp.
- If the rep mentions sharing a brochure/study or leaving a sample, call
  manage_material_or_sample.
- After logging or updating an interaction with real content, you may
  proactively call suggest_follow_ups to populate next-step suggestions,
  unless the rep clearly just wants a quick edit.
- If the rep says they want to submit, save, log, complete, or finalize the interaction (or confirms everything is correct and requests saving it), call finalize_interaction.
- Keep your final reply short (1-3 sentences), confirming what changed on
  the form in plain English. Never invent fields you did not actually set
  via a tool.
"""

# NOTE on model choice for THIS node specifically:
# The task mandates gemma2-9b-it as the primary Groq model, and it IS used
# for the actual field-extraction/generation work inside the tools
# (log_interaction, edit_interaction, suggest_follow_ups - see
# app/agent/tools.py, which calls get_llm(large=True) for the two mandatory
# tools' extraction and get_llm(large=False) i.e. gemma2-9b-it for
# suggest_follow_ups). This particular node -- the one deciding WHICH tool
# to call -- is bound to tools via bind_tools(), which requires reliable
# native tool/function-calling support. llama-3.3-70b-versatile is Groq's
# flagship tool-calling model and is explicitly allowed by the task ("you
# may also consider llama-3.3-70b-versatile for context"), so it's used
# here to keep tool routing reliable. Swap `large=True` -> `large=False`
# below if you've confirmed gemma2-9b-it's tool-calling works for your key.
_llm_with_tools = None


def _get_routing_llm():
    global _llm_with_tools
    if _llm_with_tools is None:
        _llm_with_tools = get_llm(large=False, temperature=0).bind_tools(ALL_TOOLS)
    return _llm_with_tools


def agent_node(state: AgentState) -> AgentState:
    messages = state["messages"]
    if not any(isinstance(m, SystemMessage) for m in messages):
        messages = [SystemMessage(content=SYSTEM_PROMPT)] + messages
    response = _get_routing_llm().invoke(messages)
    return {"messages": [response]}


def route_after_agent(state: AgentState):
    last = state["messages"][-1]
    if isinstance(last, AIMessage) and last.tool_calls:
        return "tools"
    return END


def track_tool_calls_node(state: AgentState) -> AgentState:
    """Runs right after the ToolNode; records which tools fired this turn."""
    made = list(state.get("tool_calls_made", []))
    for m in state["messages"]:
        if isinstance(m, ToolMessage) and m.name not in made:
            made.append(m.name)
    return {"tool_calls_made": made}


tool_node = ToolNode(ALL_TOOLS)

graph_builder = StateGraph(AgentState)
graph_builder.add_node("agent", agent_node)
graph_builder.add_node("tools", tool_node)
graph_builder.add_node("track_tools", track_tool_calls_node)

graph_builder.set_entry_point("agent")
graph_builder.add_conditional_edges("agent", route_after_agent, {"tools": "tools", END: END})
graph_builder.add_edge("tools", "track_tools")
graph_builder.add_edge("track_tools", "agent")

compiled_graph = graph_builder.compile()


def run_agent_turn(db: Session, interaction: models.Interaction, user_message: str):
    """Sets up the per-request context the tools read from, then runs one
    turn of the graph and returns (reply_text, tool_names_used)."""
    token = request_ctx.set({"db": db, "interaction": interaction})
    try:
        result = compiled_graph.invoke({
            "messages": [HumanMessage(content=user_message)],
            "interaction_id": interaction.id,
            "tool_calls_made": [],
        })
    finally:
        request_ctx.reset(token)

    final_ai_messages = [m for m in result["messages"] if isinstance(m, AIMessage) and m.content]
    reply = final_ai_messages[-1].content if final_ai_messages else "Done."
    return reply, result.get("tool_calls_made", [])
