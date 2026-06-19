"""Tests for sealog.storage.sqlite — SQLiteStorage."""

import pytest

from sealog.event import Actor, AuditEvent
from sealog.query import QueryFilters
from sealog.storage.sqlite import SQLiteStorage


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
    )
    defaults.update(overrides)
    return AuditEvent(**defaults)


# ---------------------------------------------------------------------------
# Basic operations
# ---------------------------------------------------------------------------


class TestSQLiteStorageBasic:
    def test_append_and_count(self):
        storage = SQLiteStorage(path=":memory:")
        storage.append(_make_event())
        assert storage.count(filters=None) == 1

    def test_append_multiple(self):
        storage = SQLiteStorage(path=":memory:")
        for _ in range(10):
            storage.append(_make_event())
        assert storage.count(filters=None) == 10

    def test_empty_storage_count(self):
        storage = SQLiteStorage(path=":memory:")
        assert storage.count(filters=None) == 0

    def test_empty_storage_query(self):
        storage = SQLiteStorage(path=":memory:")
        results = storage.query(filters=None)
        assert results == []

    def test_query_returns_audit_event_instances(self):
        storage = SQLiteStorage(path=":memory:")
        storage.append(_make_event())
        results = storage.query(filters=None)
        assert all(isinstance(e, AuditEvent) for e in results)


# ---------------------------------------------------------------------------
# Query with various filters
# ---------------------------------------------------------------------------


class TestSQLiteStorageQuery:
    def test_query_no_filters_returns_all(self):
        storage = SQLiteStorage(path=":memory:")
        storage.append(_make_event(action="a"))
        storage.append(_make_event(action="b"))
        results = storage.query(filters=None)
        assert len(results) == 2

    def test_query_by_action(self):
        storage = SQLiteStorage(path=":memory:")
        storage.append(_make_event(action="chat"))
        storage.append(_make_event(action="embed"))
        storage.append(_make_event(action="chat"))
        filters = QueryFilters(action="chat")
        results = storage.query(filters=filters)
        assert len(results) == 2
        assert all(e.action == "chat" for e in results)

    def test_query_by_user_id(self):
        storage = SQLiteStorage(path=":memory:")
        storage.append(_make_event(actor=Actor(user_id="alice")))
        storage.append(_make_event(actor=Actor(user_id="bob")))
        storage.append(_make_event(actor=Actor(user_id="alice")))
        filters = QueryFilters(user_id="alice")
        results = storage.query(filters=filters)
        assert len(results) == 2
        assert all(e.actor.user_id == "alice" for e in results)

    def test_query_by_agent_id(self):
        storage = SQLiteStorage(path=":memory:")
        storage.append(_make_event(actor=Actor(user_id="u-1", agent_id="agent-a")))
        storage.append(_make_event(actor=Actor(user_id="u-1", agent_id="agent-b")))
        filters = QueryFilters(agent_id="agent-a")
        results = storage.query(filters=filters)
        assert len(results) == 1
        assert results[0].actor.agent_id == "agent-a"

    def test_query_by_model(self):
        storage = SQLiteStorage(path=":memory:")
        storage.append(_make_event(model="gpt-4"))
        storage.append(_make_event(model="gpt-3.5"))
        storage.append(_make_event(model="claude-3"))
        filters = QueryFilters(model="claude-3")
        results = storage.query(filters=filters)
        assert len(results) == 1
        assert results[0].model == "claude-3"

    def test_query_by_decision(self):
        storage = SQLiteStorage(path=":memory:")
        storage.append(_make_event(decision="allow"))
        storage.append(_make_event(decision="deny"))
        storage.append(_make_event(decision="allow"))
        filters = QueryFilters(decision="deny")
        results = storage.query(filters=filters)
        assert len(results) == 1
        assert results[0].decision == "deny"

    def test_query_no_match(self):
        storage = SQLiteStorage(path=":memory:")
        storage.append(_make_event(action="chat"))
        filters = QueryFilters(action="nonexistent")
        results = storage.query(filters=filters)
        assert results == []

    def test_query_multiple_filters_combined(self):
        storage = SQLiteStorage(path=":memory:")
        storage.append(_make_event(action="chat", model="gpt-4", decision="allow"))
        storage.append(_make_event(action="chat", model="gpt-4", decision="deny"))
        storage.append(_make_event(action="embed", model="gpt-4", decision="allow"))
        filters = QueryFilters(action="chat", decision="allow")
        results = storage.query(filters=filters)
        assert len(results) == 1
        assert results[0].action == "chat"
        assert results[0].decision == "allow"

    def test_dict_output_preserved(self):
        storage = SQLiteStorage(path=":memory:")
        storage.append(_make_event(output={"result": "found", "count": 3}))
        results = storage.query(filters=None)
        assert results[0].output == {"result": "found", "count": 3}

    def test_string_output_preserved(self):
        storage = SQLiteStorage(path=":memory:")
        storage.append(_make_event(output="plain text"))
        results = storage.query(filters=None)
        assert results[0].output == "plain text"


# ---------------------------------------------------------------------------
# Count with filters
# ---------------------------------------------------------------------------


class TestSQLiteStorageCount:
    def test_count_all(self):
        storage = SQLiteStorage(path=":memory:")
        storage.append(_make_event())
        storage.append(_make_event())
        storage.append(_make_event())
        assert storage.count(filters=None) == 3

    def test_count_with_action_filter(self):
        storage = SQLiteStorage(path=":memory:")
        storage.append(_make_event(action="chat"))
        storage.append(_make_event(action="embed"))
        storage.append(_make_event(action="chat"))
        filters = QueryFilters(action="chat")
        assert storage.count(filters=filters) == 2

    def test_count_no_match(self):
        storage = SQLiteStorage(path=":memory:")
        storage.append(_make_event(action="chat"))
        filters = QueryFilters(action="nonexistent")
        assert storage.count(filters=filters) == 0

    def test_count_matches_query_length(self):
        storage = SQLiteStorage(path=":memory:")
        storage.append(_make_event(decision="allow"))
        storage.append(_make_event(decision="deny"))
        storage.append(_make_event(decision="allow"))
        filters = QueryFilters(decision="allow")
        assert storage.count(filters=filters) == len(storage.query(filters=filters))


# ---------------------------------------------------------------------------
# Persistence with file path
# ---------------------------------------------------------------------------


class TestSQLiteStoragePersistence:
    def test_persistence_across_instances(self, tmp_path):
        db_path = str(tmp_path / "audit.db")
        storage1 = SQLiteStorage(path=db_path)
        storage1.append(_make_event(action="persisted"))

        storage2 = SQLiteStorage(path=db_path)
        results = storage2.query(filters=None)
        assert len(results) == 1
        assert results[0].action == "persisted"

    def test_multiple_appends_across_instances(self, tmp_path):
        db_path = str(tmp_path / "audit.db")
        storage1 = SQLiteStorage(path=db_path)
        storage1.append(_make_event(action="first"))

        storage2 = SQLiteStorage(path=db_path)
        storage2.append(_make_event(action="second"))

        storage3 = SQLiteStorage(path=db_path)
        assert storage3.count(filters=None) == 2
