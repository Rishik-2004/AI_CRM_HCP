import uuid
from datetime import datetime

from sqlalchemy import Column, String, Text, DateTime, JSON, ForeignKey
from sqlalchemy.orm import relationship

from app.database import Base


def gen_uuid():
    return str(uuid.uuid4())


class HCP(Base):
    """Mock HCP master data - used by the search_hcp tool."""
    __tablename__ = "hcps"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    name = Column(String(255), nullable=False)
    specialty = Column(String(255))
    hospital = Column(String(255))
    tier = Column(String(50))  # e.g. KOL, High Prescriber, Standard


class Material(Base):
    __tablename__ = "materials"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    name = Column(String(255), nullable=False)
    category = Column(String(100))  # brochure, clinical_study, leave_behind


class Sample(Base):
    __tablename__ = "samples"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    name = Column(String(255), nullable=False)
    product_line = Column(String(255))


class Interaction(Base):
    __tablename__ = "interactions"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    hcp_name = Column(String(255), default="")
    interaction_type = Column(String(50), default="Meeting")  # Meeting/Call/Email/Conference
    date = Column(String(20), default="")
    time = Column(String(20), default="")
    attendees = Column(JSON, default=list)
    topics_discussed = Column(Text, default="")
    materials_shared = Column(JSON, default=list)
    samples_distributed = Column(JSON, default=list)
    sentiment = Column(String(20), default="Neutral")  # Positive/Neutral/Negative
    outcomes = Column(Text, default="")
    follow_up_actions = Column(JSON, default=list)
    suggested_follow_ups = Column(JSON, default=list)
    status = Column(String(20), default="draft")  # draft/logged
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    messages = relationship("ChatMessage", back_populates="interaction", cascade="all, delete-orphan")


class ChatMessage(Base):
    __tablename__ = "chat_messages"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    interaction_id = Column(String(36), ForeignKey("interactions.id"))
    role = Column(String(20))  # user / assistant / tool
    content = Column(Text)
    created_at = Column(DateTime, default=datetime.utcnow)

    interaction = relationship("Interaction", back_populates="messages")
