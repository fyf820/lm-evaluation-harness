from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .trace_schema import normalize_trace_record


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass
class TraceRecorder:
    """Append-only JSONL trace recorder for agent evaluation runs."""

    output_path: str | Path
    default_model_name: str | None = None
    default_task_name: str | None = None
    _path: Path = field(init=False, repr=False)

    def __post_init__(self) -> None:
        self._path = Path(self.output_path)
        self._path.parent.mkdir(parents=True, exist_ok=True)

    @property
    def path(self) -> Path:
        return self._path

    def build_record(
        self,
        *,
        run_id: str,
        task_id: str,
        trace: list[dict[str, Any]],
        final_answer: Any = None,
        score: float | int | None = None,
        task_score: float | int | None = None,
        model_name: str | None = None,
        task_name: str | None = None,
        doc_id: int | str | None = None,
        judge: dict[str, Any] | None = None,
        extra: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        if task_score is None and score is not None:
            task_score = score
        if score is None and task_score is not None:
            score = task_score

        record: dict[str, Any] = {
            "schema_version": 2,
            "timestamp": _utc_now_iso(),
            "run_id": run_id,
            "task_name": task_name or self.default_task_name,
            "task_id": task_id,
            "doc_id": doc_id,
            "model_name": model_name or self.default_model_name,
            "trace": trace,
            "final_answer": final_answer,
            "task_score": task_score,
            "score": score,  # legacy alias (Phase 2 compat)
            "judge": judge,
        }
        if extra:
            record["extra"] = extra
        return normalize_trace_record(record)

    def save_trace(
        self,
        *,
        run_id: str,
        task_id: str,
        trace: list[dict[str, Any]],
        final_answer: Any = None,
        score: float | int | None = None,
        task_score: float | int | None = None,
        model_name: str | None = None,
        task_name: str | None = None,
        doc_id: int | str | None = None,
        judge: dict[str, Any] | None = None,
        extra: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        record = self.build_record(
            run_id=run_id,
            task_id=task_id,
            trace=trace,
            final_answer=final_answer,
            score=score,
            task_score=task_score,
            model_name=model_name,
            task_name=task_name,
            doc_id=doc_id,
            judge=judge,
            extra=extra,
        )
        with self._path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")
        return record

    def load_traces(self) -> list[dict[str, Any]]:
        if not self._path.exists():
            return []
        records: list[dict[str, Any]] = []
        with self._path.open("r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                records.append(normalize_trace_record(json.loads(line)))
        return records
