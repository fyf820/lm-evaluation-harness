"""Lightweight schema helpers for Phase 3 trace compatibility.

These helpers are additive only. Phase 2 ``TraceRecorder`` behavior is left
untouched here; schema integration into the recorder belongs to 14.2.
"""

from __future__ import annotations

from typing import Any

TRACE_SCHEMA_VERSION = 2

TRACE_RECORD_FIELDS = (
    "schema_version",
    "timestamp",
    "run_id",
    "task_name",
    "task_id",
    "doc_id",
    "model_name",
    "trace",
    "final_answer",
    "task_score",
    "judge",
    "extra",
)

TRACE_STEP_FIELDS = (
    "step",
    "state",
    "thought",
    "tool_call",
    "observation",
    "final",
    "raw_output",
)


def normalize_trace_record(record: dict[str, Any]) -> dict[str, Any]:
    """Return a shallow copy with Phase 3 canonical fields added.

    Phase 2 wrote ``score``. Phase 3 uses ``task_score`` as canonical and keeps
    ``score`` as a legacy alias so old readers still work.
    """

    normalized = dict(record)
    normalized.setdefault("schema_version", TRACE_SCHEMA_VERSION)
    if "task_score" not in normalized and "score" in normalized:
        normalized["task_score"] = normalized["score"]
    if "task_score" in normalized:
        normalized.setdefault("score", normalized["task_score"])
    return normalized


def validate_trace_step(step: dict[str, Any]) -> None:
    if not isinstance(step, dict):
        raise ValueError("trace step must be a dict")
    if not isinstance(step.get("step"), int) or isinstance(step.get("step"), bool):
        raise ValueError("trace step 'step' must be an int")
    if not isinstance(step.get("state"), str) or not step["state"]:
        raise ValueError("trace step 'state' must be a non-empty string")


def validate_trace_record(record: dict[str, Any]) -> None:
    if not isinstance(record, dict):
        raise ValueError("trace record must be a dict")
    for key in ("run_id", "task_id", "trace"):
        if key not in record:
            raise ValueError(f"trace record is missing '{key}'")
    if not isinstance(record["trace"], list):
        raise ValueError("trace record 'trace' must be a list")
    for step in record["trace"]:
        validate_trace_step(step)
