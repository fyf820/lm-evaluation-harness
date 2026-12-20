"""Unit tests for the Phase 6 Streamlit dashboard data-loading layer.

These tests exercise the pure-Python data loading functions in
``streamlit_app.py`` and do **not** require streamlit/pandas/plotly to be
installed. If streamlit is available, the UI layer can be smoke-tested
separately via ``streamlit run streamlit_app.py``.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

# Import the data-loading layer directly (no streamlit import at module top
# that would fail when streamlit is absent).  streamlit_app.py guards the
# streamlit/pandas/plotly imports behind try/except, so importing the module
# itself is safe.
from streamlit_app import (  # type: ignore[no-redef]
    _as_float,
    discover_result_files,
    discover_trace_files,
    extract_task_rows,
    load_baseline_compare,
    load_eval_results,
    load_regression,
    load_score_history,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _write_json(tmp_path: Path, name: str, data: dict) -> Path:
    p = tmp_path / name
    p.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return p


def _write_jsonl(tmp_path: Path, name: str, rows: list[dict]) -> Path:
    p = tmp_path / name
    lines = [json.dumps(r, ensure_ascii=False) for r in rows]
    p.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return p


# ---------------------------------------------------------------------------
# _as_float
# ---------------------------------------------------------------------------

def test_as_float_numbers():
    assert _as_float(0.85) == 0.85
    assert _as_float(1) == 1.0
    assert _as_float("0.7") == 0.7


def test_as_float_none_and_bool():
    assert _as_float(None) is None
    assert _as_float(True) is None
    assert _as_float(False) is None


def test_as_float_non_numeric():
    assert _as_float("n/a") is None
    assert _as_float([1, 2]) is None


# ---------------------------------------------------------------------------
# discover_result_files / discover_trace_files
# ---------------------------------------------------------------------------

def test_discover_result_files_empty_when_no_outputs_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    import streamlit_app as sa
    monkeypatch.setattr(sa, "OUTPUTS_DIR", tmp_path / "does_not_exist")
    assert discover_result_files() == []


def test_discover_result_files_picks_json(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    import streamlit_app as sa
    monkeypatch.setattr(sa, "OUTPUTS_DIR", tmp_path)
    _write_json(tmp_path, "eval_out.json", {"results": {}})   # contains "out"
    _write_json(tmp_path, "summary.json", {"foo": 1})        # contains "summary"
    _write_json(tmp_path, "readme.json", {"note": "x"})      # no keyword -> skipped
    files = discover_result_files()
    names = [p.name for p in files]
    assert "eval_out.json" in names
    assert "summary.json" in names
    assert "readme.json" not in names


def test_discover_trace_files_picks_jsonl(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    import streamlit_app as sa
    monkeypatch.setattr(sa, "OUTPUTS_DIR", tmp_path)
    _write_jsonl(tmp_path, "trace.jsonl", [{"task_name": "agent_math"}])
    _write_jsonl(tmp_path, "notes.txt".replace(".txt", ".jsonl"), [{"a": 1}])
    files = discover_trace_files()
    names = [p.name for p in files]
    assert "trace.jsonl" in names


# ---------------------------------------------------------------------------
# load_eval_results
# ---------------------------------------------------------------------------

def test_load_eval_results_missing_file_returns_none(tmp_path: Path):
    assert load_eval_results(tmp_path / "missing.json") is None


def test_load_eval_results_invalid_json_returns_none(tmp_path: Path):
    p = tmp_path / "bad.json"
    p.write_text("not json {", encoding="utf-8")
    assert load_eval_results(p) is None


def test_load_eval_results_normalizes(tmp_path: Path):
    data = {
        "results": {
            "agent_math": {
                "exact_match,none": 0.8,
                "judge_score,none": 0.7,
                "memory_hit_rate,none": 0.5,
                "memory_write_count,none": 1.0,
            }
        },
        "samples": {"agent_math": []},
        "config": {"run_id": "run-1"},
    }
    p = _write_json(tmp_path, "res.json", data)
    loaded = load_eval_results(p)
    assert loaded is not None
    assert loaded["path"] == str(p)
    assert loaded["results"]["agent_math"]["exact_match,none"] == 0.8
    assert loaded["config"]["run_id"] == "run-1"


# ---------------------------------------------------------------------------
# extract_task_rows
# ---------------------------------------------------------------------------

def test_extract_task_rows_picks_primary_score():
    results = {
        "agent_math": {"exact_match,none": 0.8, "judge_score,none": 0.7},
        "agent_code_fix": {"exact_match,none": 0.6},  # no judge_score
        "agent_doc_qa": {"acc,none": 0.9},  # only acc
    }
    rows = extract_task_rows(results)
    by_task = {r["task"]: r for r in rows}
    assert by_task["agent_math"]["score"] == 0.7  # judge_score preferred
    assert by_task["agent_code_fix"]["score"] == 0.6  # falls back to exact_match
    assert by_task["agent_doc_qa"]["score"] == 0.9  # falls back to acc


def test_extract_task_rows_skips_non_dict():
    results = {"agent_math": "not_a_dict", "agent_code_fix": {"exact_match,none": 0.5}}
    rows = extract_task_rows(results)
    assert len(rows) == 1
    assert rows[0]["task"] == "agent_code_fix"


def test_extract_task_rows_empty():
    assert extract_task_rows(None) == []
    assert extract_task_rows({}) == []


# ---------------------------------------------------------------------------
# load_score_history / load_baseline_compare / load_regression
# ---------------------------------------------------------------------------

def test_load_score_history_empty_when_no_files(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    import streamlit_app as sa
    monkeypatch.setattr(sa, "OUTPUTS_DIR", tmp_path)
    assert load_score_history() == []


def test_load_score_history_reads_jsonl(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    import streamlit_app as sa
    monkeypatch.setattr(sa, "OUTPUTS_DIR", tmp_path)
    rows = [
        {"task_name": "agent_math", "score": 0.8, "task_version": "v1"},
        {"task_name": "agent_math", "score": 0.6, "task_version": "v1"},
    ]
    _write_jsonl(tmp_path, "ci_score_history.jsonl", rows)
    out = load_score_history()
    assert len(out) == 2
    assert out[0]["score"] == 0.8


def test_load_score_history_memory_subdir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    import streamlit_app as sa
    monkeypatch.setattr(sa, "OUTPUTS_DIR", tmp_path)
    mem_dir = tmp_path / "memory"
    mem_dir.mkdir()
    rows = [{"task_name": "agent_math", "score": 0.5, "task_version": "v1"}]
    _write_jsonl(mem_dir, "score_history.jsonl", rows)
    out = load_score_history()
    assert len(out) == 1


def test_load_baseline_compare_missing_returns_none(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    import streamlit_app as sa
    monkeypatch.setattr(sa, "OUTPUTS_DIR", tmp_path)
    assert load_baseline_compare() is None


def test_load_baseline_compare_reads(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    import streamlit_app as sa
    monkeypatch.setattr(sa, "OUTPUTS_DIR", tmp_path)
    data = {"task_name": "agent_math", "is_regression": True, "delta": -0.15}
    _write_json(tmp_path, "ci_baseline_compare.json", data)
    out = load_baseline_compare()
    assert out is not None
    assert out["is_regression"] is True


def test_load_regression_missing_returns_none(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    import streamlit_app as sa
    monkeypatch.setattr(sa, "OUTPUTS_DIR", tmp_path)
    assert load_regression() is None


def test_load_regression_reads(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    import streamlit_app as sa
    monkeypatch.setattr(sa, "OUTPUTS_DIR", tmp_path)
    data = {"task": "agent_math", "is_regression": False, "z_score": -0.5, "trend": "mixed"}
    _write_json(tmp_path, "ci_regression.json", data)
    out = load_regression()
    assert out is not None
    assert out["is_regression"] is False
