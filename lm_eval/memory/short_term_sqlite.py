"""Persistent short-term agent memory backed by ``sqlitedict``."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from sqlitedict import SqliteDict

DEFAULT_SHORT_TERM_DB = "outputs/memory/short_term.sqlite3"


def make_short_term_key(
    run_id: str,
    task_id: str,
    doc_id: int | str,
) -> str:
    """Build a collision-safe key from an id tuple.

    A JSON tuple is used instead of ``::`` joining because ids may contain the
    separator character.
    """
    return json.dumps([str(run_id), str(task_id), str(doc_id)], ensure_ascii=False)


class SqliteShortTermMemory:
    """Store per-doc trace steps in SQLite.

    The evaluator builds a trace once after model output, so ``add_step`` is
    called for each step of that completed trace; this is persistence, not a
    real-time step engine.
    """

    def __init__(
        self,
        db_path: str | Path = DEFAULT_SHORT_TERM_DB,
        namespace: str = "agent_trace",
    ) -> None:
        path = Path(db_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        self.db_path = path
        self.namespace = namespace
        self._db = SqliteDict(str(path), tablename=namespace, autocommit=True)

    def add_step(self, key: str, step: dict[str, Any]) -> None:
        steps = list(self._db.get(key, []))
        steps.append(dict(step))
        self._db[key] = steps

    def append_trace(
        self,
        run_id: str,
        task_id: str,
        doc_id: int | str,
        trace: list[dict[str, Any]],
    ) -> str:
        """Append a completed per-doc trace; return the storage key.

        The evaluator builds a trace once after model output, so this is the
        natural entry point for Phase 4 write-back.
        """
        key = make_short_term_key(run_id, task_id, doc_id)
        existing = list(self._db.get(key, []))
        existing.extend(dict(step) for step in trace)
        self._db[key] = existing
        return key

    def get_trace(
        self,
        run_id: str,
        task_id: str,
        doc_id: int | str,
    ) -> list[dict[str, Any]]:
        return self.get_steps(make_short_term_key(run_id, task_id, doc_id))

    def get_steps(self, key: str) -> list[dict[str, Any]]:
        return list(self._db.get(key, []))

    def clear(self, key: str) -> None:
        if key in self._db:
            del self._db[key]

    def all_keys(self) -> list[str]:
        return list(self._db.keys())

    def close(self) -> None:
        self._db.close()
