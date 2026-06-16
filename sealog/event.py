from datetime import datetime, timezone
from typing import Literal
from uuid import uuid4

from pydantic import BaseModel, Field


class Actor(BaseModel):
    user_id: str
    agent_id: str = ""
    session_id: str = ""


class AuditEvent(BaseModel):
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    request_id: str = Field(default_factory=lambda: str(uuid4()))
    actor: Actor
    action: str
    model: str
    model_version: str
    input_hash: str
    output: dict | str
    decision: Literal["allow", "deny"]
    decision_reason: str = ""
    latency_ms: float
    cost_usd: float = 0.0
    metadata: dict = Field(default_factory=dict)
    prev_hash: str = ""
    event_hash: str = ""
