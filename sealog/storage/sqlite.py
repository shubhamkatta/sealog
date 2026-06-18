import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from ..event import Actor, AuditEvent
from ..query import QueryFilters
from .base import StorageBackend


class SQLiteStorage(StorageBackend):
    def __init__(self, path: str | Path = ":memory:"):
        self._path = str(path)
        self._conn = sqlite3.connect(self._path)
        self._conn.row_factory = sqlite3.Row
        self._create_table()

    def _create_table(self) -> None:
        self._conn.execute("""
            CREATE TABLE IF NOT EXISTS audit_events (
                timestamp TEXT NOT NULL,
                request_id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                agent_id TEXT DEFAULT '',
                session_id TEXT DEFAULT '',
                action TEXT NOT NULL,
                model TEXT NOT NULL,
                model_version TEXT NOT NULL,
                input_hash TEXT NOT NULL,
                output TEXT NOT NULL,
                decision TEXT NOT NULL,
                decision_reason TEXT DEFAULT '',
                latency_ms REAL NOT NULL,
                cost_usd REAL DEFAULT 0.0,
                metadata TEXT DEFAULT '{}',
                prev_hash TEXT DEFAULT '',
                event_hash TEXT DEFAULT ''
            )
        """)
        self._conn.commit()

    def append(self, event: AuditEvent) -> None:
        self._conn.execute(
            """INSERT INTO audit_events VALUES (
                ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?
            )""",
            (
                event.timestamp.isoformat(),
                event.request_id,
                event.actor.user_id,
                event.actor.agent_id,
                event.actor.session_id,
                event.action,
                event.model,
                event.model_version,
                event.input_hash,
                json.dumps(event.output) if isinstance(event.output, dict) else event.output,
                event.decision,
                event.decision_reason,
                event.latency_ms,
                event.cost_usd,
                json.dumps(event.metadata),
                event.prev_hash,
                event.event_hash,
            ),
        )
        self._conn.commit()

    def _row_to_event(self, row: sqlite3.Row) -> AuditEvent:
        output = row["output"]
        try:
            parsed = json.loads(output)
            if isinstance(parsed, dict):
                output = parsed
        except (json.JSONDecodeError, TypeError):
            pass
        return AuditEvent(
            timestamp=datetime.fromisoformat(row["timestamp"]),
            request_id=row["request_id"],
            actor=Actor(
                user_id=row["user_id"],
                agent_id=row["agent_id"],
                session_id=row["session_id"],
            ),
            action=row["action"],
            model=row["model"],
            model_version=row["model_version"],
            input_hash=row["input_hash"],
            output=output,
            decision=row["decision"],
            decision_reason=row["decision_reason"],
            latency_ms=row["latency_ms"],
            cost_usd=row["cost_usd"],
            metadata=json.loads(row["metadata"]),
            prev_hash=row["prev_hash"],
            event_hash=row["event_hash"],
        )

    def _build_query(self, filters: QueryFilters | None) -> tuple[str, list]:
        clauses = []
        params: list = []
        if not filters:
            return "", params
        if filters.agent_id is not None:
            clauses.append("agent_id = ?")
            params.append(filters.agent_id)
        if filters.user_id is not None:
            clauses.append("user_id = ?")
            params.append(filters.user_id)
        if filters.action is not None:
            clauses.append("action = ?")
            params.append(filters.action)
        if filters.model is not None:
            clauses.append("model = ?")
            params.append(filters.model)
        if filters.decision is not None:
            clauses.append("decision = ?")
            params.append(filters.decision)
        if filters.start_time is not None:
            clauses.append("timestamp >= ?")
            params.append(filters.start_time.isoformat())
        if filters.end_time is not None:
            clauses.append("timestamp <= ?")
            params.append(filters.end_time.isoformat())
        if filters.min_cost is not None:
            clauses.append("cost_usd >= ?")
            params.append(filters.min_cost)
        if filters.max_cost is not None:
            clauses.append("cost_usd <= ?")
            params.append(filters.max_cost)
        if filters.min_latency is not None:
            clauses.append("latency_ms >= ?")
            params.append(filters.min_latency)
        if filters.max_latency is not None:
            clauses.append("latency_ms <= ?")
            params.append(filters.max_latency)
        where = " WHERE " + " AND ".join(clauses) if clauses else ""
        return where, params

    def query(self, filters: QueryFilters | None = None) -> list[AuditEvent]:
        where, params = self._build_query(filters)
        rows = self._conn.execute(
            f"SELECT * FROM audit_events{where} ORDER BY timestamp", params
        ).fetchall()
        return [self._row_to_event(row) for row in rows]

    def count(self, filters: QueryFilters | None = None) -> int:
        where, params = self._build_query(filters)
        row = self._conn.execute(
            f"SELECT COUNT(*) FROM audit_events{where}", params
        ).fetchone()
        return row[0]
