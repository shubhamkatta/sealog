from datetime import datetime
from typing import Literal

from pydantic import BaseModel

from .event import AuditEvent


class QueryFilters(BaseModel):
    agent_id: str | None = None
    user_id: str | None = None
    action: str | None = None
    model: str | None = None
    decision: Literal["allow", "deny"] | None = None
    start_time: datetime | None = None
    end_time: datetime | None = None
    min_cost: float | None = None
    max_cost: float | None = None
    min_latency: float | None = None
    max_latency: float | None = None


def apply_filters(events: list[AuditEvent], filters: QueryFilters) -> list[AuditEvent]:
    result = events
    if filters.agent_id is not None:
        result = [e for e in result if e.actor.agent_id == filters.agent_id]
    if filters.user_id is not None:
        result = [e for e in result if e.actor.user_id == filters.user_id]
    if filters.action is not None:
        result = [e for e in result if e.action == filters.action]
    if filters.model is not None:
        result = [e for e in result if e.model == filters.model]
    if filters.decision is not None:
        result = [e for e in result if e.decision == filters.decision]
    if filters.start_time is not None:
        result = [e for e in result if e.timestamp >= filters.start_time]
    if filters.end_time is not None:
        result = [e for e in result if e.timestamp <= filters.end_time]
    if filters.min_cost is not None:
        result = [e for e in result if e.cost_usd >= filters.min_cost]
    if filters.max_cost is not None:
        result = [e for e in result if e.cost_usd <= filters.max_cost]
    if filters.min_latency is not None:
        result = [e for e in result if e.latency_ms >= filters.min_latency]
    if filters.max_latency is not None:
        result = [e for e in result if e.latency_ms <= filters.max_latency]
    return result
