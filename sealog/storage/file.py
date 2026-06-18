import json
from pathlib import Path

from ..event import AuditEvent
from ..query import QueryFilters, apply_filters
from .base import StorageBackend


class FileStorage(StorageBackend):
    def __init__(self, path: str | Path):
        self._path = Path(path)
        self._path.parent.mkdir(parents=True, exist_ok=True)

    def append(self, event: AuditEvent) -> None:
        with open(self._path, "a") as f:
            f.write(event.model_dump_json() + "\n")
            f.flush()

    def query(self, filters: QueryFilters | None = None) -> list[AuditEvent]:
        if not self._path.exists():
            return []
        events = []
        with open(self._path) as f:
            for line in f:
                line = line.strip()
                if line:
                    events.append(AuditEvent.model_validate_json(line))
        if filters:
            events = apply_filters(events, filters)
        return events

    def count(self, filters: QueryFilters | None = None) -> int:
        return len(self.query(filters))
