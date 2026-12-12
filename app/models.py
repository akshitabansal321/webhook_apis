from datetime import datetime
from sqlalchemy import Column, String, Integer, DateTime, JSON, UniqueConstraint
from app.database import Base

# Priority map used both here (for reference) and in business logic
STATUS_PRIORITY = {
    "initiated": 1,
    "ringing": 2,
    "in-progress": 3,
    "completed": 4,
    "failed": 4,
}


class CallEvent(Base):
    """Immutable log of every accepted (non-duplicate) webhook event."""
    __tablename__ = "call_events"

    id = Column(Integer, primary_key=True)
    event_id = Column(String, nullable=False, unique=True)  # dedup key
    call_id = Column(String, nullable=False, index=True)
    status = Column(String, nullable=False)
    timestamp = Column(DateTime(timezone=True), nullable=False)
    metadata_ = Column("metadata", JSON, default={})
    received_at = Column(DateTime, default=datetime.utcnow)


class CallState(Base):
    """Current (highest-priority) state for each call."""
    __tablename__ = "call_states"

    call_id = Column(String, primary_key=True)
    status = Column(String, nullable=False)
    status_priority = Column(Integer, nullable=False)
    last_event_id = Column(String, nullable=False)
    last_event_timestamp = Column(DateTime(timezone=True), nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
