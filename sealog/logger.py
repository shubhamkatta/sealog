from .event import Actor, AuditEvent
from .hasher import hash_event, hash_input
from .policy import PolicyEngine
from .query import QueryFilters
from .storage.base import StorageBackend


class AuditLogger:
    def __init__(self, storage: StorageBackend, policy: PolicyEngine | None = None):
        self._storage = storage
        self._policy = policy
        self._prev_hash = ""

    def log(
        self,
        *,
        action: str,
        actor: Actor,
        model: str,
        model_version: str,
        input_data: str | dict,
        output: str | dict,
        latency_ms: float,
        cost_usd: float = 0.0,
        metadata: dict | None = None,
    ) -> AuditEvent:
        metadata = metadata or {}
        input_hash = hash_input(input_data)

        decision = "allow"
        decision_reason = ""
        if self._policy:
            request = {"action": action, "actor": actor.model_dump(), "model": model, **metadata}
            result = self._policy.evaluate(request)
            decision = "allow" if result.allowed else "deny"
            decision_reason = result.reason

        event = AuditEvent(
            actor=actor,
            action=action,
            model=model,
            model_version=model_version,
            input_hash=input_hash,
            output=output,
            decision=decision,
            decision_reason=decision_reason,
            latency_ms=latency_ms,
            cost_usd=cost_usd,
            metadata=metadata,
            prev_hash=self._prev_hash,
        )

        event_dict = event.model_dump()
        event.event_hash = hash_event(event_dict)
        self._prev_hash = event.event_hash

        self._storage.append(event)
        return event

    def query(self, filters: QueryFilters | None = None) -> list[AuditEvent]:
        return self._storage.query(filters)

    def count(self, filters: QueryFilters | None = None) -> int:
        return self._storage.count(filters)
