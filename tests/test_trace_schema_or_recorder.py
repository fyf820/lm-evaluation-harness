import pytest

from lm_eval.memory.trace_schema import (
    TRACE_SCHEMA_VERSION,
    normalize_trace_record,
    validate_trace_record,
    validate_trace_step,
)


def test_normalize_trace_record_adds_schema_and_task_score_alias():
    record = {"run_id": "r", "task_id": "t", "trace": [], "score": 0.5}

    normalized = normalize_trace_record(record)

    assert normalized["schema_version"] == TRACE_SCHEMA_VERSION
    assert normalized["task_score"] == 0.5
    assert normalized["score"] == 0.5
    assert "schema_version" not in record  # helper does not mutate input


def test_validate_trace_record_accepts_phase2_style_steps():
    record = {
        "run_id": "run-1",
        "task_id": "agent_math#0",
        "trace": [{"step": 0, "state": "pending"}, {"step": 1, "state": "finished"}],
    }
    validate_trace_record(record)


def test_validate_trace_step_rejects_bad_fields():
    with pytest.raises(ValueError, match="'step'"):
        validate_trace_step({"step": "0", "state": "pending"})
    with pytest.raises(ValueError, match="'state'"):
        validate_trace_step({"step": 0, "state": ""})
