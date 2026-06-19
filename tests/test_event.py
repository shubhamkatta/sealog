"""Tests for sealog.event — Actor and AuditEvent models."""

import uuid
from datetime import datetime, timezone

import pytest

from sealog.event import Actor, AuditEvent


# ---------------------------------------------------------------------------
# Actor
# ---------------------------------------------------------------------------


class TestActor:
    def test_actor_requires_user_id(self):
        with pytest.raises(Exception):
            Actor()

    def test_actor_with_user_id_only(self):
        actor = Actor(user_id="u-123")
        assert actor.user_id == "u-123"
        assert actor.agent_id == ""
        assert actor.session_id == ""

    def test_actor_with_all_fields(self):
        actor = Actor(user_id="u-1", agent_id="agent-7", session_id="sess-9")
        assert actor.user_id == "u-1"
        assert actor.agent_id == "agent-7"
        assert actor.session_id == "sess-9"

    def test_actor_serialization_roundtrip(self):
        actor = Actor(user_id="u-1", agent_id="a-2", session_id="s-3")
        data = actor.model_dump()
        restored = Actor(**data)
        assert restored == actor

    def test_actor_json_roundtrip(self):
        actor = Actor(user_id="u-1")
        json_str = actor.model_dump_json()
        restored = Actor.model_validate_json(json_str)
        assert restored == actor


# ---------------------------------------------------------------------------
# AuditEvent
# ---------------------------------------------------------------------------


def _make_event(**overrides):
    """Helper to build a minimal valid AuditEvent."""
    defaults = dict(
        actor=Actor(user_id="u-1"),
        action="chat.completion",
        model="gpt-4",
        model_version="0613",
        input_hash="sha256:abc123",
        output={"text": "hello"},
        decision="allow",
        latency_ms=42.0,
    )
    defaults.update(overrides)
    return AuditEvent(**defaults)


class TestAuditEventAutoFields:
    def test_auto_timestamp_is_datetime(self):
        event = _make_event()
        assert event.timestamp is not None
        assert isinstance(event.timestamp, datetime)

    def test_auto_request_id_is_uuid(self):
        event = _make_event()
        parsed = uuid.UUID(event.request_id)
        assert str(parsed) == event.request_id

    def test_each_event_gets_unique_request_id(self):
        e1 = _make_event()
        e2 = _make_event()
        assert e1.request_id != e2.request_id


class TestAuditEventDecision:
    def test_decision_allow(self):
        event = _make_event(decision="allow")
        assert event.decision == "allow"

    def test_decision_deny(self):
        event = _make_event(decision="deny")
        assert event.decision == "deny"

    def test_decision_invalid_value_rejected(self):
        with pytest.raises(Exception):
            _make_event(decision="maybe")


class TestAuditEventDefaults:
    def test_decision_reason_defaults_to_empty(self):
        event = _make_event()
        assert event.decision_reason == ""

    def test_cost_usd_defaults_to_zero(self):
        event = _make_event()
        assert event.cost_usd == 0.0

    def test_metadata_defaults_to_empty_dict(self):
        event = _make_event()
        assert event.metadata == {}

    def test_prev_hash_defaults_to_empty(self):
        event = _make_event()
        assert event.prev_hash == ""

    def test_event_hash_defaults_to_empty(self):
        event = _make_event()
        assert event.event_hash == ""


class TestAuditEventExplicitFields:
    def test_explicit_decision_reason(self):
        event = _make_event(decision_reason="blocked by policy")
        assert event.decision_reason == "blocked by policy"

    def test_explicit_cost(self):
        event = _make_event(cost_usd=0.05)
        assert event.cost_usd == 0.05

    def test_explicit_metadata(self):
        event = _make_event(metadata={"env": "prod"})
        assert event.metadata == {"env": "prod"}

    def test_explicit_prev_hash(self):
        event = _make_event(prev_hash="sha256:prev")
        assert event.prev_hash == "sha256:prev"

    def test_explicit_event_hash(self):
        event = _make_event(event_hash="sha256:this")
        assert event.event_hash == "sha256:this"


class TestAuditEventOutput:
    def test_output_can_be_string(self):
        event = _make_event(output="plain text response")
        assert event.output == "plain text response"

    def test_output_can_be_dict(self):
        event = _make_event(output={"key": "value"})
        assert event.output == {"key": "value"}


class TestAuditEventSerialization:
    def test_model_dump_roundtrip(self):
        event = _make_event(cost_usd=0.12, metadata={"k": "v"})
        data = event.model_dump()
        restored = AuditEvent(**data)
        assert restored.action == event.action
        assert restored.actor.user_id == event.actor.user_id
        assert restored.cost_usd == event.cost_usd

    def test_json_roundtrip(self):
        event = _make_event()
        json_str = event.model_dump_json()
        restored = AuditEvent.model_validate_json(json_str)
        assert restored.request_id == event.request_id
        assert restored.action == event.action

    def test_output_dict_survives_roundtrip(self):
        event = _make_event(output={"result": "found", "count": 3})
        data = event.model_dump()
        restored = AuditEvent(**data)
        assert restored.output == {"result": "found", "count": 3}


class TestAuditEventRequired:
    def test_action_is_required(self):
        with pytest.raises(Exception):
            AuditEvent(
                actor=Actor(user_id="u-1"),
                model="gpt-4",
                model_version="0613",
                input_hash="sha256:abc",
                output="hi",
                decision="allow",
                latency_ms=10.0,
            )

    def test_model_is_required(self):
        with pytest.raises(Exception):
            AuditEvent(
                actor=Actor(user_id="u-1"),
                action="chat",
                model_version="0613",
                input_hash="sha256:abc",
                output="hi",
                decision="allow",
                latency_ms=10.0,
            )

    def test_actor_is_required(self):
        with pytest.raises(Exception):
            AuditEvent(
                action="chat",
                model="gpt-4",
                model_version="0613",
                input_hash="sha256:abc",
                output="hi",
                decision="allow",
                latency_ms=10.0,
            )

    def test_latency_ms_is_required(self):
        with pytest.raises(Exception):
            AuditEvent(
                actor=Actor(user_id="u-1"),
                action="chat",
                model="gpt-4",
                model_version="0613",
                input_hash="sha256:abc",
                output="hi",
                decision="allow",
            )
