"""Tests for sealog.logger — AuditLogger."""

import pytest

from sealog.event import Actor, AuditEvent
from sealog.logger import AuditLogger
from sealog.policy import PolicyEngine, PolicyRule
from sealog.query import QueryFilters
from sealog.storage.sqlite import SQLiteStorage


def _make_storage():
    return SQLiteStorage(path=":memory:")


def _make_actor(**overrides):
    defaults = dict(user_id="u-1")
    defaults.update(overrides)
    return Actor(**defaults)


# ---------------------------------------------------------------------------
# Basic logging
# ---------------------------------------------------------------------------


class TestAuditLoggerBasic:
    def test_log_returns_audit_event(self):
        logger = AuditLogger(storage=_make_storage())
        event = logger.log(
            action="chat.completion",
            actor=_make_actor(),
            model="gpt-4",
            model_version="0613",
            input_data="Hello, how are you?",
            output={"text": "I'm fine."},
            latency_ms=42.0,
        )
        assert isinstance(event, AuditEvent)

    def test_log_populates_action(self):
        logger = AuditLogger(storage=_make_storage())
        event = logger.log(
            action="chat.completion",
            actor=_make_actor(),
            model="gpt-4",
            model_version="0613",
            input_data="hi",
            output="hello",
            latency_ms=10.0,
        )
        assert event.action == "chat.completion"

    def test_log_populates_model_fields(self):
        logger = AuditLogger(storage=_make_storage())
        event = logger.log(
            action="chat",
            actor=_make_actor(),
            model="claude-3",
            model_version="sonnet",
            input_data="hi",
            output="hello",
            latency_ms=10.0,
        )
        assert event.model == "claude-3"
        assert event.model_version == "sonnet"

    def test_log_auto_hashes_string_input(self):
        logger = AuditLogger(storage=_make_storage())
        event = logger.log(
            action="chat",
            actor=_make_actor(),
            model="gpt-4",
            model_version="0613",
            input_data="Hello!",
            output="Hi!",
            latency_ms=10.0,
        )
        assert event.input_hash.startswith("sha256:")
        assert len(event.input_hash.split(":")[1]) == 64

    def test_log_auto_hashes_dict_input(self):
        logger = AuditLogger(storage=_make_storage())
        event = logger.log(
            action="chat",
            actor=_make_actor(),
            model="gpt-4",
            model_version="0613",
            input_data={"messages": [{"role": "user", "content": "hi"}]},
            output="hello",
            latency_ms=10.0,
        )
        assert event.input_hash.startswith("sha256:")

    def test_log_input_not_stored_raw(self):
        logger = AuditLogger(storage=_make_storage())
        event = logger.log(
            action="chat",
            actor=_make_actor(),
            model="gpt-4",
            model_version="0613",
            input_data="secret prompt",
            output="response",
            latency_ms=10.0,
        )
        assert "secret prompt" not in event.input_hash

    def test_log_stores_event_in_storage(self):
        storage = _make_storage()
        logger = AuditLogger(storage=storage)
        logger.log(
            action="chat",
            actor=_make_actor(),
            model="gpt-4",
            model_version="0613",
            input_data="hi",
            output="hello",
            latency_ms=10.0,
        )
        assert storage.count(filters=None) == 1

    def test_log_default_decision_is_allow(self):
        logger = AuditLogger(storage=_make_storage())
        event = logger.log(
            action="chat",
            actor=_make_actor(),
            model="gpt-4",
            model_version="0613",
            input_data="hi",
            output="hello",
            latency_ms=10.0,
        )
        assert event.decision == "allow"

    def test_log_with_cost(self):
        logger = AuditLogger(storage=_make_storage())
        event = logger.log(
            action="chat",
            actor=_make_actor(),
            model="gpt-4",
            model_version="0613",
            input_data="hi",
            output="hello",
            latency_ms=10.0,
            cost_usd=0.05,
        )
        assert event.cost_usd == 0.05

    def test_log_with_metadata(self):
        logger = AuditLogger(storage=_make_storage())
        event = logger.log(
            action="chat",
            actor=_make_actor(),
            model="gpt-4",
            model_version="0613",
            input_data="hi",
            output="hello",
            latency_ms=10.0,
            metadata={"env": "prod", "version": "1.2"},
        )
        assert event.metadata == {"env": "prod", "version": "1.2"}


# ---------------------------------------------------------------------------
# Hash chaining
# ---------------------------------------------------------------------------


class TestAuditLoggerHashChaining:
    def test_first_event_has_empty_prev_hash(self):
        logger = AuditLogger(storage=_make_storage())
        event = logger.log(
            action="chat",
            actor=_make_actor(),
            model="gpt-4",
            model_version="0613",
            input_data="hi",
            output="hello",
            latency_ms=10.0,
        )
        assert event.prev_hash == ""

    def test_second_event_prev_hash_equals_first_event_hash(self):
        logger = AuditLogger(storage=_make_storage())
        e1 = logger.log(
            action="chat",
            actor=_make_actor(),
            model="gpt-4",
            model_version="0613",
            input_data="first",
            output="response1",
            latency_ms=10.0,
        )
        e2 = logger.log(
            action="chat",
            actor=_make_actor(),
            model="gpt-4",
            model_version="0613",
            input_data="second",
            output="response2",
            latency_ms=10.0,
        )
        assert e2.prev_hash == e1.event_hash
        assert e2.prev_hash != ""

    def test_event_hash_is_non_empty_and_prefixed(self):
        logger = AuditLogger(storage=_make_storage())
        event = logger.log(
            action="chat",
            actor=_make_actor(),
            model="gpt-4",
            model_version="0613",
            input_data="hi",
            output="hello",
            latency_ms=10.0,
        )
        assert event.event_hash != ""
        assert event.event_hash.startswith("sha256:")

    def test_chain_of_three_events(self):
        logger = AuditLogger(storage=_make_storage())
        events = []
        for i in range(3):
            e = logger.log(
                action="chat",
                actor=_make_actor(),
                model="gpt-4",
                model_version="0613",
                input_data=f"msg-{i}",
                output=f"resp-{i}",
                latency_ms=10.0,
            )
            events.append(e)

        assert events[0].prev_hash == ""
        assert events[1].prev_hash == events[0].event_hash
        assert events[2].prev_hash == events[1].event_hash

    def test_each_event_hash_is_unique(self):
        logger = AuditLogger(storage=_make_storage())
        hashes = set()
        for i in range(5):
            e = logger.log(
                action="chat",
                actor=_make_actor(),
                model="gpt-4",
                model_version="0613",
                input_data=f"msg-{i}",
                output=f"resp-{i}",
                latency_ms=10.0,
            )
            hashes.add(e.event_hash)
        assert len(hashes) == 5


# ---------------------------------------------------------------------------
# Policy integration
# ---------------------------------------------------------------------------


class TestAuditLoggerPolicy:
    def test_denied_event_has_deny_decision(self):
        engine = PolicyEngine()
        engine.add_rule(
            PolicyRule(name="deny-all", action="deny", condition=lambda r: True)
        )
        logger = AuditLogger(storage=_make_storage(), policy=engine)
        event = logger.log(
            action="chat",
            actor=_make_actor(),
            model="gpt-4",
            model_version="0613",
            input_data="hi",
            output="hello",
            latency_ms=10.0,
        )
        assert event.decision == "deny"

    def test_denied_event_is_still_logged(self):
        engine = PolicyEngine()
        engine.add_rule(
            PolicyRule(name="deny-all", action="deny", condition=lambda r: True)
        )
        storage = _make_storage()
        logger = AuditLogger(storage=storage, policy=engine)
        logger.log(
            action="chat",
            actor=_make_actor(),
            model="gpt-4",
            model_version="0613",
            input_data="hi",
            output="hello",
            latency_ms=10.0,
        )
        assert storage.count(filters=None) == 1

    def test_denied_event_does_not_raise(self):
        engine = PolicyEngine()
        engine.add_rule(
            PolicyRule(name="deny-all", action="deny", condition=lambda r: True)
        )
        logger = AuditLogger(storage=_make_storage(), policy=engine)
        event = logger.log(
            action="chat",
            actor=_make_actor(),
            model="gpt-4",
            model_version="0613",
            input_data="hi",
            output="hello",
            latency_ms=10.0,
        )
        assert event is not None

    def test_allowed_by_policy_rule(self):
        engine = PolicyEngine()
        engine.add_rule(
            PolicyRule(
                name="allow-chat",
                action="allow",
                condition=lambda r: r.get("action") == "chat",
            )
        )
        logger = AuditLogger(storage=_make_storage(), policy=engine)
        event = logger.log(
            action="chat",
            actor=_make_actor(),
            model="gpt-4",
            model_version="0613",
            input_data="hi",
            output="hello",
            latency_ms=10.0,
        )
        assert event.decision == "allow"

    def test_no_policy_defaults_to_allow(self):
        logger = AuditLogger(storage=_make_storage(), policy=None)
        event = logger.log(
            action="chat",
            actor=_make_actor(),
            model="gpt-4",
            model_version="0613",
            input_data="hi",
            output="hello",
            latency_ms=10.0,
        )
        assert event.decision == "allow"

    def test_mixed_allow_deny_in_sequence(self):
        engine = PolicyEngine()
        engine.add_rule(
            PolicyRule(
                name="deny-gpt4",
                action="deny",
                condition=lambda r: r.get("model") == "gpt-4",
            )
        )
        logger = AuditLogger(storage=_make_storage(), policy=engine)

        e1 = logger.log(
            action="chat",
            actor=_make_actor(),
            model="gpt-4",
            model_version="0613",
            input_data="hi",
            output="hello",
            latency_ms=10.0,
        )
        e2 = logger.log(
            action="chat",
            actor=_make_actor(),
            model="gpt-3.5",
            model_version="turbo",
            input_data="hi",
            output="hello",
            latency_ms=10.0,
        )
        assert e1.decision == "deny"
        assert e2.decision == "allow"

    def test_hash_chaining_works_with_policy_deny(self):
        engine = PolicyEngine()
        engine.add_rule(
            PolicyRule(name="deny-all", action="deny", condition=lambda r: True)
        )
        logger = AuditLogger(storage=_make_storage(), policy=engine)

        e1 = logger.log(
            action="chat",
            actor=_make_actor(),
            model="gpt-4",
            model_version="0613",
            input_data="first",
            output="resp1",
            latency_ms=10.0,
        )
        e2 = logger.log(
            action="chat",
            actor=_make_actor(),
            model="gpt-4",
            model_version="0613",
            input_data="second",
            output="resp2",
            latency_ms=10.0,
        )
        assert e2.prev_hash == e1.event_hash


# ---------------------------------------------------------------------------
# Query and count through logger
# ---------------------------------------------------------------------------


class TestAuditLoggerQueryCount:
    def test_query_returns_all_logged_events(self):
        logger = AuditLogger(storage=_make_storage())
        for i in range(3):
            logger.log(
                action=f"action-{i}",
                actor=_make_actor(),
                model="gpt-4",
                model_version="0613",
                input_data=f"input-{i}",
                output=f"output-{i}",
                latency_ms=10.0,
            )
        results = logger.query()
        assert len(results) == 3

    def test_query_with_filters(self):
        logger = AuditLogger(storage=_make_storage())
        logger.log(
            action="chat",
            actor=_make_actor(),
            model="gpt-4",
            model_version="0613",
            input_data="hi",
            output="hello",
            latency_ms=10.0,
        )
        logger.log(
            action="embed",
            actor=_make_actor(),
            model="gpt-4",
            model_version="0613",
            input_data="text",
            output="[0.1, 0.2]",
            latency_ms=5.0,
        )
        filters = QueryFilters(action="chat")
        results = logger.query(filters=filters)
        assert len(results) == 1
        assert results[0].action == "chat"

    def test_count_returns_total(self):
        logger = AuditLogger(storage=_make_storage())
        for i in range(4):
            logger.log(
                action="chat",
                actor=_make_actor(),
                model="gpt-4",
                model_version="0613",
                input_data=f"msg-{i}",
                output=f"resp-{i}",
                latency_ms=10.0,
            )
        assert logger.count() == 4

    def test_count_with_filters(self):
        logger = AuditLogger(storage=_make_storage())
        logger.log(
            action="chat",
            actor=_make_actor(),
            model="gpt-4",
            model_version="0613",
            input_data="hi",
            output="hello",
            latency_ms=10.0,
        )
        logger.log(
            action="embed",
            actor=_make_actor(),
            model="gpt-4",
            model_version="0613",
            input_data="text",
            output="vec",
            latency_ms=5.0,
        )
        filters = QueryFilters(action="embed")
        assert logger.count(filters=filters) == 1

    def test_query_empty_logger(self):
        logger = AuditLogger(storage=_make_storage())
        assert logger.query() == []

    def test_count_empty_logger(self):
        logger = AuditLogger(storage=_make_storage())
        assert logger.count() == 0
