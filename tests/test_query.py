"""Tests for sealog.query — QueryFilters and apply_filters."""

from datetime import datetime, timedelta, timezone

import pytest

from sealog.event import Actor, AuditEvent
from sealog.query import QueryFilters, apply_filters


def _make_event(**overrides):
    defaults = dict(
        actor=Actor(user_id="u-1"),
        action="chat.completion",
        model="gpt-4",
        model_version="0613",
        input_hash="sha256:abc",
        output={"text": "hello"},
        decision="allow",
        latency_ms=50.0,
        cost_usd=0.01,
    )
    defaults.update(overrides)
    return AuditEvent(**defaults)


# ---------------------------------------------------------------------------
# QueryFilters defaults
# ---------------------------------------------------------------------------


class TestQueryFilters:
    def test_all_fields_default_to_none(self):
        f = QueryFilters()
        assert f.agent_id is None
        assert f.user_id is None
        assert f.action is None
        assert f.model is None
        assert f.decision is None
        assert f.start_time is None
        assert f.end_time is None
        assert f.min_cost is None
        assert f.max_cost is None
        assert f.min_latency is None
        assert f.max_latency is None

    def test_setting_individual_fields(self):
        f = QueryFilters(action="chat", model="gpt-4")
        assert f.action == "chat"
        assert f.model == "gpt-4"
        assert f.user_id is None


# ---------------------------------------------------------------------------
# apply_filters — identity / empty
# ---------------------------------------------------------------------------


class TestApplyFiltersBasic:
    def test_no_filters_returns_all(self):
        events = [_make_event(action="a"), _make_event(action="b")]
        result = apply_filters(events, QueryFilters())
        assert len(result) == 2

    def test_empty_events_returns_empty(self):
        result = apply_filters([], QueryFilters(action="chat"))
        assert result == []


# ---------------------------------------------------------------------------
# apply_filters — string filters
# ---------------------------------------------------------------------------


class TestApplyFiltersStringFields:
    def test_filter_by_user_id(self):
        events = [
            _make_event(actor=Actor(user_id="alice")),
            _make_event(actor=Actor(user_id="bob")),
        ]
        result = apply_filters(events, QueryFilters(user_id="alice"))
        assert len(result) == 1
        assert result[0].actor.user_id == "alice"

    def test_filter_by_agent_id(self):
        events = [
            _make_event(actor=Actor(user_id="u-1", agent_id="agent-a")),
            _make_event(actor=Actor(user_id="u-1", agent_id="agent-b")),
        ]
        result = apply_filters(events, QueryFilters(agent_id="agent-a"))
        assert len(result) == 1
        assert result[0].actor.agent_id == "agent-a"

    def test_filter_by_action(self):
        events = [
            _make_event(action="chat"),
            _make_event(action="embed"),
            _make_event(action="chat"),
        ]
        result = apply_filters(events, QueryFilters(action="chat"))
        assert len(result) == 2

    def test_filter_by_model(self):
        events = [
            _make_event(model="gpt-4"),
            _make_event(model="gpt-3.5"),
        ]
        result = apply_filters(events, QueryFilters(model="gpt-3.5"))
        assert len(result) == 1
        assert result[0].model == "gpt-3.5"

    def test_filter_by_decision(self):
        events = [
            _make_event(decision="allow"),
            _make_event(decision="deny"),
            _make_event(decision="allow"),
        ]
        result = apply_filters(events, QueryFilters(decision="deny"))
        assert len(result) == 1
        assert result[0].decision == "deny"

    def test_no_match_returns_empty(self):
        events = [_make_event(action="chat")]
        result = apply_filters(events, QueryFilters(action="nonexistent"))
        assert result == []


# ---------------------------------------------------------------------------
# apply_filters — multiple string filters (AND logic)
# ---------------------------------------------------------------------------


class TestApplyFiltersMultipleFields:
    def test_action_and_model(self):
        events = [
            _make_event(action="chat", model="gpt-4"),
            _make_event(action="chat", model="gpt-3.5"),
            _make_event(action="embed", model="gpt-4"),
        ]
        result = apply_filters(events, QueryFilters(action="chat", model="gpt-4"))
        assert len(result) == 1
        assert result[0].action == "chat"
        assert result[0].model == "gpt-4"

    def test_user_id_and_decision(self):
        events = [
            _make_event(actor=Actor(user_id="alice"), decision="allow"),
            _make_event(actor=Actor(user_id="alice"), decision="deny"),
            _make_event(actor=Actor(user_id="bob"), decision="deny"),
        ]
        result = apply_filters(events, QueryFilters(user_id="alice", decision="deny"))
        assert len(result) == 1
        assert result[0].actor.user_id == "alice"
        assert result[0].decision == "deny"


# ---------------------------------------------------------------------------
# apply_filters — time range
# ---------------------------------------------------------------------------


class TestApplyFiltersTimeRange:
    def test_start_time_filter(self):
        now = datetime.now(timezone.utc)
        e1 = _make_event()
        # Manually set timestamps for testing
        e1.timestamp = now - timedelta(hours=2)
        e2 = _make_event()
        e2.timestamp = now - timedelta(minutes=30)
        e3 = _make_event()
        e3.timestamp = now

        filters = QueryFilters(start_time=now - timedelta(hours=1))
        result = apply_filters([e1, e2, e3], filters)
        assert len(result) == 2

    def test_end_time_filter(self):
        now = datetime.now(timezone.utc)
        e1 = _make_event()
        e1.timestamp = now - timedelta(hours=2)
        e2 = _make_event()
        e2.timestamp = now - timedelta(minutes=30)
        e3 = _make_event()
        e3.timestamp = now

        filters = QueryFilters(end_time=now - timedelta(hours=1))
        result = apply_filters([e1, e2, e3], filters)
        assert len(result) == 1

    def test_start_and_end_time_range(self):
        now = datetime.now(timezone.utc)
        e1 = _make_event()
        e1.timestamp = now - timedelta(hours=3)
        e2 = _make_event()
        e2.timestamp = now - timedelta(hours=1)
        e3 = _make_event()
        e3.timestamp = now

        filters = QueryFilters(
            start_time=now - timedelta(hours=2),
            end_time=now - timedelta(minutes=30),
        )
        result = apply_filters([e1, e2, e3], filters)
        assert len(result) == 1

    def test_time_range_no_match(self):
        now = datetime.now(timezone.utc)
        e1 = _make_event()
        e1.timestamp = now - timedelta(hours=5)

        filters = QueryFilters(start_time=now - timedelta(hours=1))
        result = apply_filters([e1], filters)
        assert result == []


# ---------------------------------------------------------------------------
# apply_filters — cost range
# ---------------------------------------------------------------------------


class TestApplyFiltersCostRange:
    def test_min_cost(self):
        events = [
            _make_event(cost_usd=0.001),
            _make_event(cost_usd=0.05),
            _make_event(cost_usd=0.10),
        ]
        result = apply_filters(events, QueryFilters(min_cost=0.05))
        assert len(result) == 2
        assert all(e.cost_usd >= 0.05 for e in result)

    def test_max_cost(self):
        events = [
            _make_event(cost_usd=0.001),
            _make_event(cost_usd=0.05),
            _make_event(cost_usd=0.10),
        ]
        result = apply_filters(events, QueryFilters(max_cost=0.05))
        assert len(result) == 2
        assert all(e.cost_usd <= 0.05 for e in result)

    def test_min_and_max_cost(self):
        events = [
            _make_event(cost_usd=0.001),
            _make_event(cost_usd=0.05),
            _make_event(cost_usd=0.10),
            _make_event(cost_usd=1.0),
        ]
        result = apply_filters(events, QueryFilters(min_cost=0.01, max_cost=0.10))
        assert len(result) == 2
        assert all(0.01 <= e.cost_usd <= 0.10 for e in result)

    def test_cost_filter_no_match(self):
        events = [_make_event(cost_usd=0.001)]
        result = apply_filters(events, QueryFilters(min_cost=1.0))
        assert result == []


# ---------------------------------------------------------------------------
# apply_filters — latency range
# ---------------------------------------------------------------------------


class TestApplyFiltersLatencyRange:
    def test_min_latency(self):
        events = [
            _make_event(latency_ms=10.0),
            _make_event(latency_ms=50.0),
            _make_event(latency_ms=200.0),
        ]
        result = apply_filters(events, QueryFilters(min_latency=50.0))
        assert len(result) == 2
        assert all(e.latency_ms >= 50.0 for e in result)

    def test_max_latency(self):
        events = [
            _make_event(latency_ms=10.0),
            _make_event(latency_ms=50.0),
            _make_event(latency_ms=200.0),
        ]
        result = apply_filters(events, QueryFilters(max_latency=50.0))
        assert len(result) == 2
        assert all(e.latency_ms <= 50.0 for e in result)

    def test_min_and_max_latency(self):
        events = [
            _make_event(latency_ms=10.0),
            _make_event(latency_ms=50.0),
            _make_event(latency_ms=200.0),
            _make_event(latency_ms=500.0),
        ]
        result = apply_filters(events, QueryFilters(min_latency=20.0, max_latency=300.0))
        assert len(result) == 2
        assert all(20.0 <= e.latency_ms <= 300.0 for e in result)

    def test_latency_filter_no_match(self):
        events = [_make_event(latency_ms=10.0)]
        result = apply_filters(events, QueryFilters(min_latency=100.0))
        assert result == []


# ---------------------------------------------------------------------------
# apply_filters — combined filters
# ---------------------------------------------------------------------------


class TestApplyFiltersCombined:
    def test_string_and_cost_and_latency(self):
        events = [
            _make_event(action="chat", cost_usd=0.10, latency_ms=100.0),
            _make_event(action="chat", cost_usd=0.50, latency_ms=200.0),
            _make_event(action="embed", cost_usd=0.10, latency_ms=100.0),
            _make_event(action="chat", cost_usd=0.01, latency_ms=10.0),
        ]
        filters = QueryFilters(
            action="chat",
            min_cost=0.05,
            max_latency=150.0,
        )
        result = apply_filters(events, filters)
        assert len(result) == 1
        assert result[0].action == "chat"
        assert result[0].cost_usd == 0.10
        assert result[0].latency_ms == 100.0

    def test_all_filters_at_once(self):
        now = datetime.now(timezone.utc)
        event = _make_event(
            actor=Actor(user_id="alice", agent_id="bot-1"),
            action="chat",
            model="gpt-4",
            decision="allow",
            cost_usd=0.05,
            latency_ms=100.0,
        )
        event.timestamp = now

        filters = QueryFilters(
            user_id="alice",
            agent_id="bot-1",
            action="chat",
            model="gpt-4",
            decision="allow",
            start_time=now - timedelta(minutes=1),
            end_time=now + timedelta(minutes=1),
            min_cost=0.01,
            max_cost=0.10,
            min_latency=50.0,
            max_latency=200.0,
        )
        result = apply_filters([event], filters)
        assert len(result) == 1
