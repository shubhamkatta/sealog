from abc import ABC, abstractmethod

from ..event import AuditEvent
from ..query import QueryFilters


class StorageBackend(ABC):
    @abstractmethod
    def append(self, event: AuditEvent) -> None: ...

    @abstractmethod
    def query(self, filters: QueryFilters | None = None) -> list[AuditEvent]: ...

    @abstractmethod
    def count(self, filters: QueryFilters | None = None) -> int: ...
