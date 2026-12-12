from datetime import datetime
from typing import Any
from pydantic import BaseModel


class WebhookEvent(BaseModel):
    event_id: str
    call_id: str
    status: str
    timestamp: datetime
    metadata: dict[str, Any] = {}


class CallStateResponse(BaseModel):
    call_id: str
    status: str
    last_event_id: str
    last_event_timestamp: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}
