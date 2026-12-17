from __future__ import annotations

import re
from typing import Any

from .base import Tool, ToolResult


class WebSearchTool(Tool):
    """Offline-friendly web search stub.

    Phase 2 scaffold: accepts a query and returns no network results unless a
    local corpus/index is wired by the caller. This keeps CI/local runs deterministic.
    """

    name = "web_search"
    description = "Search the web (stub/offline placeholder)."

    def __init__(self, corpus: list[dict[str, str]] | None = None):
        self.corpus = corpus or []

    def run(self, input_data: Any) -> ToolResult:
        query = input_data["query"] if isinstance(input_data, dict) else str(input_data)
        query = (query or "").strip()
        if not query:
            return ToolResult(ok=False, error="query is empty")

        q = query.lower()
        q_tokens = [t for t in re.findall(r"\w+", q) if len(t) > 2]
        scored: list[tuple[int, dict[str, str]]] = []
        for item in self.corpus:
            hay = f"{item.get('title','')} {item.get('snippet','')} {item.get('url','')}".lower()
            if q and q in hay:
                score = 100
            else:
                score = sum(1 for t in q_tokens if t in hay)
            if score > 0:
                scored.append((score, item))
        scored.sort(key=lambda x: x[0], reverse=True)
        matches = [item for _, item in scored[:5]]
        return ToolResult(
            ok=True,
            output={"query": query, "results": matches, "backend": "offline_stub"},
            meta={"corpus_size": len(self.corpus)},
        )
