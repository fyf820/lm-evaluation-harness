import json

import pytest

from lm_eval.utils.baseline_compare import BaselineComparator, extract_task_score


def test_compare_no_baseline_cold_start():
    bc = BaselineComparator()
    out = bc.compare(baseline_score=None, current_score=0.7, task_name="agent_math", model_name="dummy")
    assert out["is_regression"] is False
    assert out["reason"] == "cold_start"
    assert out["delta"] is None


def test_compare_absolute_drop_triggers_regression():
    bc = BaselineComparator(drop_threshold=0.1)
    out = bc.compare(baseline_score=0.85, current_score=0.70, task_name="agent_math", model_name="dummy")
    assert out["is_regression"] is True
    assert out["reason"] == "absolute_drop"
    assert out["delta"] == pytest.approx(-0.15)


def test_compare_within_threshold():
    bc = BaselineComparator(drop_threshold=0.2)
    out = bc.compare(baseline_score=0.85, current_score=0.70, task_name="agent_math", model_name="dummy")
    assert out["is_regression"] is False
    assert out["reason"] == "within_threshold"


def test_compare_z_score_regression():
    bc = BaselineComparator(z_threshold=-2.0, min_history=2)
    out = bc.compare(
        baseline_score=None,
        current_score=0.1,
        task_name="agent_math",
        model_name="dummy",
        history=[0.9, 0.88, 0.92, 0.91, 0.89],
    )
    assert out["is_regression"] is True
    assert out["reason"] in {"z_score_regression", "zero_variance_drop"}
    assert out["z_score"] is not None


def test_compare_zero_variance_drop():
    bc = BaselineComparator(min_history=2)
    out = bc.compare(
        baseline_score=None,
        current_score=0.5,
        task_name="agent_math",
        model_name="dummy",
        history=[0.8, 0.8, 0.8],
    )
    assert out["is_regression"] is True
    assert out["reason"] == "zero_variance_drop"


def test_compare_continuous_downward_trend():
    bc = BaselineComparator(z_threshold=-99.0, min_history=2, drop_threshold=1.0)
    out = bc.compare(
        baseline_score=None,
        current_score=0.6,
        task_name="agent_math",
        model_name="dummy",
        history=[0.8, 0.7],
    )
    assert out["is_regression"] is True
    assert out["reason"] == "continuous_downward_trend"


def test_compare_results_aligns_tasks_and_reports_regression():
    baseline = {
        "model_name": "dummy",
        "results": {
            "agent_math": {"exact_match,none": 1.0},
            "agent_code_fix": {"exact_match,none": 1.0},
        },
    }
    current = {
        "model_name": "dummy",
        "results": {
            "agent_math": {"exact_match,none": 0.0},
            "agent_code_fix": {"exact_match,none": 1.0},
            "agent_doc_qa": {"exact_match,none": 1.0},
        },
    }
    bc = BaselineComparator(drop_threshold=0.1)
    out = bc.compare_results(baseline=baseline, current=current)
    assert out["is_regression"] is True
    assert out["reason"] == "regression_detected"
    by_task = {c["task_name"]: c for c in out["comparisons"]}
    assert by_task["agent_math"]["is_regression"] is True
    assert by_task["agent_math"]["reason"] == "absolute_drop"
    assert by_task["agent_code_fix"]["is_regression"] is False
    # no baseline for new task -> cold start / no_baseline
    assert by_task["agent_doc_qa"]["is_regression"] is False
    assert by_task["agent_doc_qa"]["reason"] in {"cold_start", "no_baseline"}


def test_compare_results_cold_start_when_no_baseline_file():
    current = {
        "model_name": "dummy",
        "results": {"agent_math": {"exact_match,none": 0.0}},
    }
    bc = BaselineComparator()
    out = bc.compare_results(baseline=None, current=current)
    assert out["is_regression"] is False
    assert out["comparisons"][0]["reason"] in {"cold_start", "no_baseline"}


def test_extract_task_score_prefers_judge_then_exact_match():
    metric, score = extract_task_score({"exact_match,none": 1.0, "judge_score,none": 0.8})
    assert metric == "judge_score,none"
    assert score == 0.8


def test_model_mismatch_is_not_treated_as_baseline_regression():
    baseline = {"model_name": "m1", "results": {"agent_math": {"exact_match,none": 1.0}}}
    current = {"model_name": "m2", "results": {"agent_math": {"exact_match,none": 0.0}}}
    out = BaselineComparator().compare_results(baseline=baseline, current=current)
    comp = out["comparisons"][0]
    assert out["is_regression"] is False
    assert comp["reason"] == "model_mismatch"
    assert comp["baseline_score"] is None
    assert comp["delta"] is None
