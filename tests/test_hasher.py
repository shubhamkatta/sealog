"""Tests for sealog.hasher — hash_input and hash_event."""

import hashlib
import json

import pytest

from sealog.hasher import hash_event, hash_input


# ---------------------------------------------------------------------------
# hash_input — strings
# ---------------------------------------------------------------------------


class TestHashInputString:
    def test_returns_prefixed_hex(self):
        result = hash_input("hello")
        assert result.startswith("sha256:")
        hex_part = result.split(":", 1)[1]
        assert len(hex_part) == 64

    def test_deterministic_for_same_string(self):
        assert hash_input("hello") == hash_input("hello")

    def test_different_strings_produce_different_hashes(self):
        assert hash_input("hello") != hash_input("world")

    def test_matches_manual_sha256(self):
        expected = "sha256:" + hashlib.sha256("hello".encode()).hexdigest()
        assert hash_input("hello") == expected

    def test_empty_string(self):
        result = hash_input("")
        assert result.startswith("sha256:")
        expected = "sha256:" + hashlib.sha256(b"").hexdigest()
        assert result == expected

    def test_unicode_string(self):
        result = hash_input("café")
        assert result.startswith("sha256:")

    def test_custom_algorithm_md5(self):
        result = hash_input("hello", algorithm="md5")
        assert result.startswith("md5:")
        hex_part = result.split(":", 1)[1]
        assert len(hex_part) == 32

    def test_custom_algorithm_sha512(self):
        result = hash_input("hello", algorithm="sha512")
        assert result.startswith("sha512:")
        hex_part = result.split(":", 1)[1]
        assert len(hex_part) == 128

    def test_long_string(self):
        long_str = "a" * 100_000
        result = hash_input(long_str)
        assert result.startswith("sha256:")


# ---------------------------------------------------------------------------
# hash_input — dicts
# ---------------------------------------------------------------------------


class TestHashInputDict:
    def test_dict_produces_prefixed_hex(self):
        result = hash_input({"key": "value"})
        assert result.startswith("sha256:")

    def test_dict_deterministic(self):
        d = {"a": 1, "b": 2}
        assert hash_input(d) == hash_input(d)

    def test_dict_key_order_does_not_matter(self):
        d1 = {"b": 2, "a": 1}
        d2 = {"a": 1, "b": 2}
        assert hash_input(d1) == hash_input(d2)

    def test_dict_matches_sorted_json_hash(self):
        d = {"b": 2, "a": 1}
        serialized = json.dumps(d, sort_keys=True)
        expected = "sha256:" + hashlib.sha256(serialized.encode()).hexdigest()
        assert hash_input(d) == expected

    def test_nested_dict(self):
        d = {"outer": {"inner": "value"}}
        result = hash_input(d)
        assert result.startswith("sha256:")

    def test_empty_dict(self):
        result = hash_input({})
        assert result.startswith("sha256:")

    def test_dict_with_custom_algorithm(self):
        result = hash_input({"k": "v"}, algorithm="md5")
        assert result.startswith("md5:")

    def test_dict_different_values_produce_different_hashes(self):
        h1 = hash_input({"key": "value1"})
        h2 = hash_input({"key": "value2"})
        assert h1 != h2

    def test_dict_with_list_values(self):
        d = {"items": [1, 2, 3]}
        result = hash_input(d)
        assert result.startswith("sha256:")


# ---------------------------------------------------------------------------
# hash_event
# ---------------------------------------------------------------------------


class TestHashEvent:
    def test_returns_hex_string(self):
        event_dict = {"action": "chat", "model": "gpt-4", "event_hash": ""}
        result = hash_event(event_dict)
        assert len(result) == 64
        int(result, 16)

    def test_excludes_event_hash_field(self):
        base = {"action": "chat", "model": "gpt-4"}
        with_hash = {**base, "event_hash": "sha256:something"}
        without_hash = {**base, "event_hash": "sha256:other"}
        assert hash_event(with_hash) == hash_event(without_hash)

    def test_different_content_produces_different_hash(self):
        e1 = {"action": "chat", "model": "gpt-4", "event_hash": ""}
        e2 = {"action": "embed", "model": "gpt-4", "event_hash": ""}
        assert hash_event(e1) != hash_event(e2)

    def test_deterministic(self):
        event_dict = {"action": "chat", "model": "gpt-4", "event_hash": ""}
        assert hash_event(event_dict) == hash_event(event_dict)

    def test_event_without_event_hash_key(self):
        event_dict = {"action": "chat", "model": "gpt-4"}
        result = hash_event(event_dict)
        assert len(result) == 64

    def test_hash_event_includes_all_other_fields(self):
        e1 = {"action": "chat", "model": "gpt-4", "extra": "a", "event_hash": ""}
        e2 = {"action": "chat", "model": "gpt-4", "extra": "b", "event_hash": ""}
        assert hash_event(e1) != hash_event(e2)

    def test_hash_event_returns_valid_hex(self):
        event_dict = {"action": "chat", "model": "gpt-4"}
        result = hash_event(event_dict)
        int(result, 16)  # Should not raise if valid hex
