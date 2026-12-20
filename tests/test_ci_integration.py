import json
import subprocess
import sys
from pathlib import Path

import yaml

from importlib.util import module_from_spec, spec_from_file_location


def _load_report_module():
    script = Path(__file__).resolve().parents[1] / "scripts" / "gen_eval_report.py"
    spec = spec_from_file_location("gen_eval_report", script)
    mod = module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(mod)
    return mod


def _load_compare_module():
    # BaselineComparator lives in package; import directly.
    from lm_eval.utils.baseline_compare import BaselineComparator

    return BaselineComparator


def test_workflow_yaml_parses_and_has_expected_triggers_and_steps():
    wf = yaml.safe_load(Path(".github/workflows/agent-eval.yml").read_text(encoding="utf-8"))
    assert wf["name"] == "Agent Eval"
    # PyYAML may parse top-level 'on' as boolean True (YAML 1.1).
    on = wf.get("on")
    if on is None:
        on = wf.get(True)
    assert isinstance(on, dict)
    assert "pull_request" in on
    assert "workflow_dispatch" in on

    job = wf["jobs"]["agent-eval"]
    assert job["runs-on"] == "ubuntu-latest"
    steps = job["steps"]
    names = [s.get("name") for s in steps]
    # key steps present
    assert "Checkout PR code" in names
    assert "Run agent evaluation (dummy)" in names
    assert "Compare baseline (main vs PR)" in names
    assert "Long-term regression detection (optional)" in names
    assert "Generate PR report" in names
    assert "Comment on PR" in names
    assert "Upload eval artifacts" in names
    assert "Regression gate" in names

    # run eval step uses dummy + agent tasks + trace output
    run_step = next(s for s in steps if s.get("name") == "Run agent evaluation (dummy)")
    run_script = run_step["run"]
    assert "--model dummy" in run_script
    assert "agent_math,agent_code_fix,agent_doc_qa" in run_script
    assert "--agent_trace_output outputs/ci_agent_trace.jsonl" in run_script
    assert "--log_samples" in run_script
    assert "--output_path outputs/ci_eval_out" in run_script

    # regression gate fails closed on is_regression true
    gate = next(s for s in steps if s.get("name") == "Regression gate")
    assert "SystemExit(1)" in gate["run"]
    assert "is_regression" in gate["run"]


def test_action_yaml_inputs_and_composite_steps():
    action = yaml.safe_load(Path(".github/actions/agent-eval/action.yml").read_text(encoding="utf-8"))
    assert action["name"] == "Agent Eval"
    assert action["runs"]["using"] == "composite"
    inputs = action["inputs"]
    for key in ["tasks", "limit", "model", "output_path", "baseline_ref"]:
        assert key in inputs
    assert inputs["model"]["default"] == "dummy"
    assert inputs["limit"]["default"] == "2"

    steps = action["runs"]["steps"]
    names = [s.get("name") for s in steps]
    assert "Run agent evaluation" in names
    assert "Compare baseline (main vs PR)" in names
    assert "Long-term regression detection (optional)" in names
    assert "Generate PR report" in names
    assert "Regression gate" in names


def test_report_contains_expected_fields(tmp_path):
    mod = _load_report_module()
    results = {
        "results": {
            "agent_math": {
                "exact_match,none": 1.0,
                "judge_score,none": 0.9,
                "memory_hit_rate,none": 0.5,
                "memory_write_count,none": 1.0,
            }
        }
    }
    compare = {
        "is_regression": False,
        "reason": "ok",
        "comparisons": [
            {
                "task_name": "agent_math",
                "delta": 0.0,
                "is_regression": False,
                "current_score": 1.0,
                "baseline_score": 1.0,
            }
        ],
    }
    regression = {"is_regression": False, "reason": "cold_start", "z_score": None, "trend": "insufficient_history"}

    md = mod.render_report(
        results=results,
        results_path="outputs/ci_eval_out/x/results.json",
        compare=compare,
        regression=regression,
        trace_path="outputs/ci_agent_trace.jsonl",
        workflow="Agent Eval",
        commit_sha="abcdef1234567890",
        model="dummy",
        tasks="agent_math,agent_code_fix,agent_doc_qa",
        limit="2",
    )

    # required fields/content
    assert "## Agent Eval Report" in md
    assert "| task | score | judge_score | memory_hit_rate | memory_write_count | baseline_delta | regression |" in md
    assert "| agent_math |" in md
    assert "judge_score" in md
    assert "memory_hit_rate" in md
    assert "outputs/ci_agent_trace.jsonl" in md
    assert "Baseline compare (main vs PR)" in md
    assert "Long-term regression detection" in md
    assert "is_regression" in md
    assert "z_score" in md


def test_report_cli_writes_file(tmp_path):
    results = tmp_path / "results.json"
    results.write_text(
        json.dumps(
            {
                "results": {
                    "agent_math": {"exact_match,none": 0.0, "memory_hit_rate,none": 0.0},
                }
            }
        ),
        encoding="utf-8",
    )
    compare = tmp_path / "compare.json"
    compare.write_text(json.dumps({"is_regression": False, "reason": "cold_start", "comparisons": []}), encoding="utf-8")
    regression = tmp_path / "regression.json"
    regression.write_text(json.dumps({"is_regression": False, "reason": "cold_start", "z_score": None, "trend": "insufficient_history"}), encoding="utf-8")
    out = tmp_path / "report.md"

    cmd = [
        sys.executable,
        "scripts/gen_eval_report.py",
        "--results",
        str(results),
        "--baseline-compare",
        str(compare),
        "--regression",
        str(regression),
        "--output",
        str(out),
        "--model",
        "dummy",
        "--tasks",
        "agent_math",
        "--limit",
        "2",
    ]
    proc = subprocess.run(cmd, cwd=Path(__file__).resolve().parents[1], capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr + proc.stdout
    assert out.exists()
    md = out.read_text(encoding="utf-8")
    assert "agent_math" in md
    assert "Baseline compare" in md
    assert "Long-term regression detection" in md


def test_pr_comment_upsert_simulation_no_github_api():
    """Simulate the workflow's marker-based comment upsert logic (no network)."""

    marker = "<!-- agent-eval-report -->"

    def upsert(comments, new_body):
        # mirrors the github-script logic in workflow
        existing = None
        for c in comments:
            body = c.get("body") or ""
            if marker in body:
                existing = c
                break
        if existing is not None:
            existing["body"] = new_body
            return {"action": "update", "id": existing["id"], "comments": comments}
        created = {"id": len(comments) + 1, "body": new_body}
        comments.append(created)
        return {"action": "create", "id": created["id"], "comments": comments}

    comments = [{"id": 10, "body": "hello"}, {"id": 11, "body": "other"}]
    body1 = marker + "\n## Agent Eval Report\nfirst"
    r1 = upsert(comments, body1)
    assert r1["action"] == "create"
    assert len(comments) == 3
    assert comments[-1]["body"].startswith(marker)

    body2 = marker + "\n## Agent Eval Report\nsecond"
    r2 = upsert(comments, body2)
    assert r2["action"] == "update"
    assert r2["id"] == r1["id"]
    assert len(comments) == 3  # no duplicate
    assert "second" in comments[-1]["body"]


def test_baseline_compare_and_report_integration_smoke():
    BaselineComparator = _load_compare_module()
    mod = _load_report_module()

    baseline = {"model_name": "dummy", "results": {"agent_math": {"exact_match,none": 1.0}}}
    current = {"model_name": "dummy", "results": {"agent_math": {"exact_match,none": 0.0}}}
    compare = BaselineComparator(drop_threshold=0.1).compare_results(baseline=baseline, current=current)
    assert compare["is_regression"] is True

    md = mod.render_report(
        results=current,
        results_path="outputs/ci_eval_out/results.json",
        compare=compare,
        regression={"is_regression": False, "reason": "cold_start", "z_score": None, "trend": "insufficient_history"},
        trace_path="outputs/ci_agent_trace.jsonl",
        model="dummy",
        tasks="agent_math",
        limit="2",
    )
    assert "agent_math" in md
    assert "`true`" in md.lower() or "true" in md
    assert "regression_detected" in md or "absolute_drop" in md or "baseline" in md.lower()


# ---- TODO 3: Baseline data source from main branch ----


def test_workflow_has_push_trigger_for_main():
    wf = yaml.safe_load(Path(".github/workflows/agent-eval.yml").read_text(encoding="utf-8"))
    on = wf.get("on") or wf.get(True)
    assert "push" in on
    assert on["push"]["branches"] == ["main"]


def test_workflow_has_contents_write_permission():
    wf = yaml.safe_load(Path(".github/workflows/agent-eval.yml").read_text(encoding="utf-8"))
    assert wf["permissions"]["contents"] == "write"


def test_workflow_has_skip_ci_guard():
    wf = yaml.safe_load(Path(".github/workflows/agent-eval.yml").read_text(encoding="utf-8"))
    job = wf["jobs"]["agent-eval"]
    assert "skip ci" in job["if"]


def test_workflow_has_store_baseline_step():
    wf = yaml.safe_load(Path(".github/workflows/agent-eval.yml").read_text(encoding="utf-8"))
    names = [s.get("name") for s in wf["jobs"]["agent-eval"]["steps"]]
    assert "Store baseline results on main" in names


def test_workflow_baseline_fetch_uses_baselines_path():
    wf = yaml.safe_load(Path(".github/workflows/agent-eval.yml").read_text(encoding="utf-8"))
    fetch_step = next(s for s in wf["jobs"]["agent-eval"]["steps"] if s.get("name") == "Fetch main baseline (optional)")
    script = fetch_step["run"]
    assert "baselines/main/latest.json" in script
    assert "outputs/ci_eval_out" not in script.split("BASELINE_PATH")[1].splitlines()[0] if "BASELINE_PATH" in script else True


def test_action_baseline_fetch_uses_baselines_path():
    action = yaml.safe_load(Path(".github/actions/agent-eval/action.yml").read_text(encoding="utf-8"))
    fetch_step = next(s for s in action["runs"]["steps"] if s.get("name") == "Fetch baseline (optional)")
    script = fetch_step["run"]
    assert "baselines/main/latest.json" in script
    assert "outputs/ci_eval_out" not in script


def test_baseline_storage_script_logic(tmp_path):
    """Simulate the baseline storage shell script logic (no GitHub needed)."""
    # Create fake eval outputs
    eval_dir = tmp_path / "outputs" / "ci_eval_out"
    model_dir = eval_dir / "qdpv68r5"
    model_dir.mkdir(parents=True)
    (model_dir / "results_2026-01-01T00-00-00.json").write_text(
        json.dumps({"model_name": "dummy", "results": {"agent_math": {"exact_match,none": 1.0}}}),
        encoding="utf-8",
    )

    # Simulate: LATEST=$(ls -t outputs/ci_eval_out/**/results*.json | head -1)
    import glob
    latest = sorted(
        glob.glob(str(eval_dir / "**" / "results*.json"), recursive=True),
        key=lambda p: __import__("os").path.getmtime(p),
        reverse=True,
    )
    assert len(latest) == 1

    # Simulate: cp "$LATEST" baselines/main/latest.json
    baseline_dir = tmp_path / "baselines" / "main"
    baseline_dir.mkdir(parents=True)
    import shutil
    shutil.copy(latest[0], baseline_dir / "latest.json")

    # Verify stored content is valid lm-eval results JSON
    stored = json.loads((baseline_dir / "latest.json").read_text(encoding="utf-8"))
    assert "results" in stored
    assert "agent_math" in stored["results"]
    assert stored["results"]["agent_math"]["exact_match,none"] == 1.0


# ---- TODO 6: CLI and config ----


def test_cli_has_phase34_flags_no_new_phase5_flags_needed():
    """Verify lm_eval/_cli/run.py has all flags used by Phase 5 workflow;
    no new Phase 5-specific CLI flags are required."""
    from pathlib import Path
    cli = Path("lm_eval/_cli/run.py").read_text(encoding="utf-8")
    # Flags used by the Phase 5 workflow eval step
    required_flags = [
        "--model",
        "--tasks",
        "--limit",
        "--batch_size",
        "--agent_trace_output",
        "--log_samples",
        "--output_path",
    ]
    for flag in required_flags:
        assert flag in cli, f"CLI flag {flag} not found in lm_eval/_cli/run.py"


def test_config_has_phase34_fields_no_new_phase5_fields_needed():
    """Verify lm_eval/config/evaluate_config.py has all Phase 3/4 fields;
    no new Phase 5-specific config fields are required."""
    from pathlib import Path
    cfg = Path("lm_eval/config/evaluate_config.py").read_text(encoding="utf-8")
    required_fields = [
        "agent_trace_output",
        "judge_model",
        "judge_threshold",
        "memory_backend",
        "memory_inject",
        "memory_write",
        "memory_top_k",
        "memory_max_chars",
        "memory_scope",
        "memory_write_failure_policy",
        "memory_qdrant_url",
        "memory_llm_model",
        "memory_embedder_model",
    ]
    for field in required_fields:
        assert field in cfg, f"Config field {field} not found in lm_eval/config/evaluate_config.py"


def test_workflow_secrets_not_hardcoded():
    """Verify workflow references secrets via ${{ secrets.* }} pattern, not hardcoded."""
    wf_text = Path(".github/workflows/agent-eval.yml").read_text(encoding="utf-8")
    # Secrets should be referenced via ${{ secrets.X }} not as literal values
    secret_refs = [
        "${{ secrets.GITHUB_TOKEN }}",
        "${{ secrets.MEMORY_DB_URL }}",
        "${{ secrets.MEM0_LLM_API_KEY }}",
        "${{ secrets.MEM0_EMBEDDER_API_KEY }}",
    ]
    for ref in secret_refs:
        assert ref in wf_text, f"Secret reference {ref} not found in workflow"
    # No hardcoded secret-like strings (basic check)
    assert "sk-live-" not in wf_text
    assert "sk-test-" not in wf_text
    assert "ghp_" not in wf_text


def test_workflow_secret_masking_comment():
    """Verify workflow documents secret masking/handling (TODO 6)."""
    wf_text = Path(".github/workflows/agent-eval.yml").read_text(encoding="utf-8")
    assert "Secret handling" in wf_text
    assert "secrets.*" in wf_text or "${{ secrets." in wf_text
    assert "GITHUB_TOKEN" in wf_text
    assert "MEMORY_DB_URL" in wf_text
