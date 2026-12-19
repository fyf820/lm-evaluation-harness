"""In-memory long-term memory backend for offline tests and demos."""

from __future__ import annotations

import itertools
import re
from dataclasses import dataclass, field
from typing import Any

from .long_term import LongTermMemory


def _tokenize(text: str) -> set[str]:
    return set(re.findall(r"[0-9a-z]+", text.lower()))


@dataclass
class InMemoryLongTermMemory(LongTermMemory):
    """Deterministic keyword-overlap memory; no network or external services."""

    _items: list[dict[str, Any]] = field(default_factory=list)
    _counter: itertools.count = field(default_factory=lambda: itertools.count(1), init=False, repr=False)

    @staticmethod
    def _content(messages: list[dict[str, Any]]) -> str:
        parts: list[str] = []
        for message in messages:
            if not isinstance(message, dict):
                continue
            content = message.get("content")
            if content is None:
                continue
            parts.append(str(content))
        return "\n".join(parts)

    def add(
        self,
        messages: list[dict[str, Any]],
        *,
        metadata: dict[str, Any] | None = None,
    ) -> list[str]:
        content = self._content(messages)
        memory_id = f"mock-{next(self._counter)}"
        self._items.append(
            {
                "id": memory_id,
                "memory": content,
                "metadata": dict(metadata or {}),
            }
        )
        return [memory_id]

    def search(
        self,
        query: str,
        *,
        top_k: int = 3,
        filters: dict[str, Any] | None = None,
    ) -> list[dict[str, Any]]:
        if top_k <= 0:
            return []
        query_tokens = _tokenize(query)
        results: list[tuple[float, dict[str, Any]]] = []
        for item in self._items:
            metadata = item.get("metadata") or {}
            if not isinstance(metadata, dict):
                continue
            if filters and any(metadata.get(k) != v for k, v in filters.items()):
                continue
            score = len(query_tokens & _tokenize(str(item.get("memory", ""))))
            results.append((float(score), item))
        results.sort(key=lambda pair: (-pair[0], str(pair[1].get("id", ""))))
        return [dict(item) for _, item in results[:top_k]]

    def delete(self, memory_id: str) -> bool:
        before = len(self._items)
        self._items = [item for item in self._items if item.get("id") != memory_id]
        return len(self._items) != before

    def clear(self) -> None:
        self._items.clear()

    def all_items(self) -> list[dict[str, Any]]:
        """Return a shallow copy of stored items for assertions and demos."""
        return [dict(item) for item in self._items]
