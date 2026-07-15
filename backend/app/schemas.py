from typing import List, Optional
from pydantic import BaseModel


class InteractionState(BaseModel):
    id: Optional[str] = None
    hcp_name: str = ""
    interaction_type: str = "Meeting"
    date: str = ""
    time: str = ""
    attendees: List[str] = []
    topics_discussed: str = ""
    materials_shared: List[str] = []
    samples_distributed: List[str] = []
    sentiment: str = "Neutral"
    outcomes: str = ""
    follow_up_actions: List[str] = []
    suggested_follow_ups: List[str] = []
    status: str = "draft"

    class Config:
        from_attributes = True


class ChatRequest(BaseModel):
    message: str
    interaction_id: Optional[str] = None


class ChatResponse(BaseModel):
    reply: str
    interaction: InteractionState
    tool_calls: List[str] = []


class HCPOut(BaseModel):
    id: str
    name: str
    specialty: Optional[str] = None
    hospital: Optional[str] = None
    tier: Optional[str] = None

    class Config:
        from_attributes = True
