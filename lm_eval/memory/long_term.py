"""Long-term memory interface shared by Mem0 and offline test backends."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any


class LongTermMemory(ABC):
    """Minimal long-term memory contract used by the evaluation harness.

    Only ``add`` and ``search`` are required. ``delete`` and ``clear`` are
    optional maintenance helpers with safe defaults, so simple test backends
    do not have to implement them.
    """

    @abstractmethod
    def add(
        self,
        messages: list[dict[str, Any]],
        *,
        metadata: dict[str, Any] | None = None,
    ) -> list[str]:
        """Store messages and return the created memory ids."""

    @abstractmethod
    def search(
        self,
        query: str,
        *,
        top_k: int = 3,
        filters: dict[str, Any] | None = None,
    ) -> list[dict[str, Any]]:
        """Return memories relevant to ``query``, most relevant first."""

    def delete(self, memory_id: str) -> bool:
        """Delete one memory. Returns False when unsupported or not found."""
        return False

    def clear(self) -> None:
        """Remove all memories. Optional; unsupported backends raise."""
        raise NotImplementedError(f"{type(self).__name__} does not support clear()")
