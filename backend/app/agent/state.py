from typing import Annotated, TypedDict, List
from langgraph.graph.message import add_messages


class AgentState(TypedDict):
    """Shared state that flows through the LangGraph graph for one chat turn.

    `messages` holds the ReAct-style conversation (user msg, AI tool calls,
    tool results, final AI reply). `interaction_id` / `db_session_id` let the
    tools know which DB row (and which SQLAlchemy session) they should act on
    -- tools don't get a raw DB session injected via LangChain args, instead
    we bind a per-request context before invoking the graph (see graph.py).
    `tool_calls_made` is just bookkeeping so the API response can tell the
    frontend which of the 5 tools actually fired this turn.
    """

    messages: Annotated[list, add_messages]
    interaction_id: str
    tool_calls_made: List[str]
