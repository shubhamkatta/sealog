"""Tests for sealog.storage.file — FileStorage (JSONL append-only)."""

import json

import pytest

from sealog.event import Actor, AuditEvent
from sealog.query import QueryFilters
from sealog.storage.file import FileStorage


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
# Basic append operations
# ---------------------------------------------------------------------------


class TestFileStorageAppend:
    def test_append_creates_file(self, tmp_path):
        path = tmp_path / "audit.jsonl"
        storage = FileStorage(path=str(path))
        storage.append(_make_event())
        assert path.exists()

    def test_append_writes_valid_jsonl(self, tmp_path):
        path = tmp_path / "audit.jsonl"
        storage = FileStorage(path=str(path))
        storage.append(_make_event())
        lines = path.read_text().strip().split("\n")
        assert len(lines) == 1
        parsed = json.loads(lines[0])
        assert parsed["action"] == "chat.completion"

    def test_append_multiple_events(self, tmp_path):
        path = tmp_path / "audit.jsonl"
        storage = FileStorage(path=str(path))
        for i in range(5):
            storage.append(_make_event(action=f"action-{i}"))
        lines = path.read_text().strip().split("\n")
        assert len(lines) == 5

    def test_append_is_append_only(self, tmp_path):
        path = tmp_path / "audit.jsonl"
        storage = FileStorage(path=str(path))
        storage.append(_make_event(action="first"))
        storage.append(_make_event(action="second"))
        lines = path.read_text().strip().split("\n")
        assert json.loads(lines[0])["action"] == "first"
        assert json.loads(lines[1])["action"] == "second"


# ---------------------------------------------------------------------------
# Query
# ---------------------------------------------------------------------------


class TestFileStorageQuery:
    def test_query_no_filters_returns_all(self, tmp_path):
        path = tmp_path / "audit.jsonl"
        storage = FileStorage(path=str(path))
        storage.append(_make_event(action="a"))
        storage.append(_make_event(action="b"))
        results = storage.query(filters=None)
        assert len(results) == 2

    def test_query_empty_storage_returns_empty(self, tmp_path):
        path = tmp_path / "audit.jsonl"
        storage = FileStorage(path=str(path))
        results = storage.query(filters=None)
        assert results == []

    def test_query_by_action(self, tmp_path):
        path = tmp_path / "audit.jsonl"
        storage = FileStorage(path=str(path))
        storage.append(_make_event(action="chat"))
        storage.append(_make_event(action="embed"))
        storage.append(_make_event(action="chat"))
        filters = QueryFilters(action="chat")
        results = storage.query(filters=filters)
        assert len(results) == 2
        assert all(e.action == "chat" for e in results)

    def test_query_by_user_id(self, tmp_path):
        path = tmp_path / "audit.jsonl"
        storage = FileStorage(path=str(path))
        storage.append(_make_event(actor=Actor(user_id="u-1")))
        storage.append(_make_event(actor=Actor(user_id="u-2")))
        filters = QueryFilters(user_id="u-2")
        results = storage.query(filters=filters)
        assert len(results) == 1
        assert results[0].actor.user_id == "u-2"

    def test_query_by_model(self, tmp_path):
        path = tmp_path / "audit.jsonl"
        storage = FileStorage(path=str(path))
        storage.append(_make_event(model="gpt-4"))
        storage.append(_make_event(model="gpt-3.5"))
        filters = QueryFilters(model="gpt-4")
        results = storage.query(filters=filters)
        assert len(results) == 1
        assert results[0].model == "gpt-4"

    def test_query_by_decision(self, tmp_path):
        path = tmp_path / "audit.jsonl"
        storage = FileStorage(path=str(path))
        storage.append(_make_event(decision="allow"))
        storage.append(_make_event(decision="deny"))
        filters = QueryFilters(decision="deny")
        results = storage.query(filters=filters)
        assert len(results) == 1
        assert results[0].decision == "deny"

    def test_query_no_match_returns_empty(self, tmp_path):
        path = tmp_path / "audit.jsonl"
        storage = FileStorage(path=str(path))
        storage.append(_make_event(action="chat"))
        filters = QueryFilters(action="nonexistent")
        results = storage.query(filters=filters)
        assert results == []

    def test_query_returns_audit_event_instances(self, tmp_path):
        path = tmp_path / "audit.jsonl"
        storage = FileStorage(path=str(path))
        storage.append(_make_event())
        results = storage.query(filters=None)
        assert all(isinstance(e, AuditEvent) for e in results)


# ---------------------------------------------------------------------------
# Count
# ---------------------------------------------------------------------------


class TestFileStorageCount:
    def test_count_all(self, tmp_path):
        path = tmp_path / "audit.jsonl"
        storage = FileStorage(path=str(path))
        storage.append(_make_event())
        storage.append(_make_event())
        storage.append(_make_event())
        assert storage.count(filters=None) == 3

    def test_count_with_filter(self, tmp_path):
        path = tmp_path / "audit.jsonl"
        storage = FileStorage(path=str(path))
        storage.append(_make_event(action="chat"))
        storage.append(_make_event(action="embed"))
        storage.append(_make_event(action="chat"))
        filters = QueryFilters(action="embed")
        assert storage.count(filters=filters) == 1

    def test_count_empty_storage(self, tmp_path):
        path = tmp_path / "audit.jsonl"
        storage = FileStorage(path=str(path))
        assert storage.count(filters=None) == 0

    def test_count_no_match(self, tmp_path):
        path = tmp_path / "audit.jsonl"
        storage = FileStorage(path=str(path))
        storage.append(_make_event(action="chat"))
        filters = QueryFilters(action="nonexistent")
        assert storage.count(filters=filters) == 0

    def test_count_matches_query_length(self, tmp_path):
        path = tmp_path / "audit.jsonl"
        storage = FileStorage(path=str(path))
        storage.append(_make_event(decision="allow"))
        storage.append(_make_event(decision="deny"))
        storage.append(_make_event(decision="allow"))
        filters = QueryFilters(decision="allow")
        assert storage.count(filters=filters) == len(storage.query(filters=filters))
