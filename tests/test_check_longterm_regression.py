import json
import subprocess
import sys
from pathlib import Path

import pytest

# Import functions directly for unit tests
from importlib.util import module_from_spec, spec_from_file_location


def _load_script_module():
    script = Path(__file__).resolve().parents[1] / "scripts" / "check_longterm_regression.py"
    spec = spec_from_file_location("check_longterm_regression", script)
    mod = module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(mod)
    return mod


mod = _load_script_module()


def test_cold_start_skip_when_no_history():
    out = mod.detect_regression(task="agent_math", score=0.6, history=[], min_history=2)
    assert out["is_regression"] is False
    assert out["reason"] == "cold_start"
    assert out["trend"] == "insufficient_history"
    assert out["z_score"] is None


def test_cold_start_skip_when_history_less_than_min():
    out = mod.detect_regression(task="agent_math", score=0.6, history=[0.9], min_history=2)
    assert out["is_regression"] is False
    assert out["reason"] == "cold_start"


def test_z_score_regression_detected():
    out = mod.detect_regression(
        task="agent_math",
        score=0.1,
        history=[0.9, 0.88, 0.92, 0.91, 0.89],
        history_n=5,
        z_threshold=-2.0,
        min_history=2,
    )
    assert out["is_regression"] is True
    assert out["reason"] == "z_score_regression"
    assert out["z_score"] is not None
    assert out["z_score"] < -2.0


def test_zero_variance_any_drop_is_regression():
    out = mod.detect_regression(
        task="agent_math",
        score=0.5,
        history=[0.8, 0.8, 0.8],
        min_history=2,
    )
    assert out["is_regression"] is True
    assert out["reason"] == "zero_variance_drop"
    assert out["z_score"] == float("-inf")


def test_continuous_downward_trend_detected():
    # Choose values where z-score is not below threshold but trend is down.
    out = mod.detect_regression(
        task="agent_math",
        score=0.6,
        history=[0.8, 0.7],
        history_n=5,
        z_threshold=-99.0,
        min_history=2,
    )
    assert out["is_regression"] is True
    assert out["reason"] == "continuous_downward_trend"
    assert out["trend"] == "continuous_downward"


def test_no_regression_when_stable():
    out = mod.detect_regression(
        task="agent_math",
        score=0.85,
        history=[0.8, 0.82, 0.84, 0.83, 0.81],
        z_threshold=-2.0,
        min_history=2,
    )
    assert out["is_regression"] is False
    assert out["reason"] == "ok"


def test_output_json_structure(tmp_path):
    out = mod.detect_regression(
        task="agent_math",
        score=0.6,
        task_version="v1",
        model_version="dummy",
        history=[0.9, 0.8, 0.7],
    )
    for key in ["task", "score", "task_version", "model_version", "is_regression", "z_score", "trend", "reason", "history"]:
        assert key in out
    # JSON serializable
    json.dumps(out)


def test_cli_exit_code_regression_and_writes_output(tmp_path):
    history_file = tmp_path / "history.jsonl"
    # 5 stable high scores
    lines = [
        json.dumps({"task_name": "agent_math", "task_version": "v1", "model_version": "dummy", "score": s})
        for s in [0.9, 0.9, 0.9, 0.9, 0.9]
    ]
    history_file.write_text("\n".join(lines) + "\n", encoding="utf-8")
    out_path = tmp_path / "out.json"

    cmd = [
        sys.executable,
        "scripts/check_longterm_regression.py",
        "--task", "agent_math",
        "--score", "0.1",
        "--task-version", "v1",
        "--model-version", "dummy",
        "--history-n", "5",
        "--z-threshold", "-2.0",
        "--min-history", "2",
        "--history-file", str(history_file),
        "--output", str(out_path),
    ]
    proc = subprocess.run(cmd, cwd=Path(__file__).resolve().parents[1], capture_output=True, text=True)
    assert proc.returncode == 1
    payload = json.loads(out_path.read_text(encoding="utf-8"))
    assert payload["is_regression"] is True
    assert payload["reason"] in {"z_score_regression", "zero_variance_drop"}
    assert payload["history_source"].startswith("file:")


def test_cli_exit_code_cold_start(tmp_path):
    out_path = tmp_path / "out.json"
    cmd = [
        sys.executable,
        "scripts/check_longterm_regression.py",
        "--task", "agent_math",
        "--score", "0.1",
        "--task-version", "v1",
        "--min-history", "2",
        "--output", str(out_path),
    ]
    proc = subprocess.run(cmd, cwd=Path(__file__).resolve().parents[1], capture_output=True, text=True)
    assert proc.returncode == 0
    payload = json.loads(out_path.read_text(encoding="utf-8"))
    assert payload["is_regression"] is False
    assert payload["reason"] == "cold_start"
