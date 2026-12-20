"""Generate a Markdown PR comment report for Phase 5 agent eval CI.

Reads lm-eval results JSON plus optional baseline-compare / long-term regression
JSON outputs and writes a Markdown report. Designed to be robust when inputs are
missing (cold start / skipped checks).
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any


PREFERRED_METRICS = (
    "judge_score,none",
    "exact_match,none",
    "acc,none",
    "accuracy,none",
    "memory_hit_rate,none",
    "memory_write_count,none",
)


def _load_json(path: str | Path | None) -> dict[str, Any] | None:
    if not path:
        return None
    p = Path(path)
    if not p.exists() or not p.is_file():
        return None
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return None
    return data if isinstance(data, dict) else None


def _resolve_results_path(path: str | Path | None) -> Path | None:
    if not path:
        return None
    p = Path(path)
    if p.is_file():
        return p
    if p.is_dir():
        files = sorted(p.rglob("*results*.json"))
        return files[-1] if files else None
    # maybe glob-like explicit file missing
    return None


def _load_results(path: str | Path | None) -> tuple[dict[str, Any] | None, str | None]:
    rp = _resolve_results_path(path)
    if rp is None:
        return None, None
    data = _load_json(rp)
    return data, rp.as_posix()


def _fmt(value: Any) -> str:
    if value is None:
        return "-"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, float):
        # keep compact but stable
        return f"{value:.6g}"
    return str(value)


def _pick_metric(metrics: dict[str, Any], *keys: str) -> Any:
    for key in keys:
        if key in metrics:
            return metrics[key]
    return None


def _task_rows(results: dict[str, Any] | None, compare: dict[str, Any] | None) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    result_map = (results or {}).get("results") or {}
    compare_map = {}
    for item in (compare or {}).get("comparisons") or []:
        if isinstance(item, dict) and item.get("task_name"):
            compare_map[str(item["task_name"])] = item

    for task_name, metrics in result_map.items():
        if not isinstance(metrics, dict):
            continue
        comp = compare_map.get(task_name, {})
        score = _pick_metric(metrics, "judge_score,none", "exact_match,none", "acc,none", "accuracy,none")
        row = {
            "task": str(task_name),
            "score": _fmt(score),
            "judge_score": _fmt(_pick_metric(metrics, "judge_score,none")),
            "memory_hit_rate": _fmt(_pick_metric(metrics, "memory_hit_rate,none")),
            "memory_write_count": _fmt(_pick_metric(metrics, "memory_write_count,none")),
            "baseline_delta": _fmt(comp.get("delta")),
            "regression": _fmt(comp.get("is_regression")),
        }
        rows.append(row)

    # Include compare-only tasks (unlikely) so regressions are visible.
    for task_name, comp in compare_map.items():
        if any(r["task"] == task_name for r in rows):
            continue
        rows.append(
            {
                "task": task_name,
                "score": _fmt(comp.get("current_score")),
                "judge_score": "-",
                "memory_hit_rate": "-",
                "memory_write_count": "-",
                "baseline_delta": _fmt(comp.get("delta")),
                "regression": _fmt(comp.get("is_regression")),
            }
        )
    return rows


def render_report(
    *,
    results: dict[str, Any] | None,
    results_path: str | None,
    compare: dict[str, Any] | None,
    regression: dict[str, Any] | None,
    trace_path: str | None = None,
    workflow: str | None = None,
    commit_sha: str | None = None,
    model: str | None = None,
    tasks: str | None = None,
    limit: str | None = None,
) -> str:
    lines: list[str] = []
    lines.append("## Agent Eval Report")
    lines.append("")
    lines.append(f"- Workflow: `{workflow or 'Agent Eval'}`")
    if commit_sha:
        lines.append(f"- Commit: `{commit_sha[:12]}`")
    if model:
        lines.append(f"- Model: `{model}`")
    if tasks:
        lines.append(f"- Tasks: `{tasks}`")
    if limit:
        lines.append(f"- Limit: `{limit}`")
    if results_path:
        lines.append(f"- Results: `{results_path}`")
    if trace_path:
        lines.append(f"- Trace: `{trace_path}`")

    lines += [
        "",
        "### Task results",
        "| task | score | judge_score | memory_hit_rate | memory_write_count | baseline_delta | regression |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    rows = _task_rows(results, compare)
    if rows:
        for row in rows:
            lines.append(
                f"| {row['task']} | {row['score']} | {row['judge_score']} | {row['memory_hit_rate']} | {row['memory_write_count']} | {row['baseline_delta']} | {row['regression']} |"
            )
    else:
        lines.append("| (none) | - | - | - | - | - | - |")

    compare = compare or {}
    regression = regression or {}
    lines += [
        "",
        "### Baseline compare (main vs PR)",
        f"- is_regression: `{_fmt(compare.get('is_regression', False))}`",
        f"- reason: `{_fmt(compare.get('reason', 'not_available'))}`",
    ]
    if compare.get("delta") is not None:
        lines.append(f"- delta: `{_fmt(compare.get('delta'))}`")
    if compare.get("baseline_score") is not None:
        lines.append(f"- baseline_score: `{_fmt(compare.get('baseline_score'))}`")
    if compare.get("current_score") is not None:
        lines.append(f"- current_score: `{_fmt(compare.get('current_score'))}`")

    lines += [
        "",
        "### Long-term regression detection",
        f"- is_regression: `{_fmt(regression.get('is_regression', False))}`",
        f"- reason: `{_fmt(regression.get('reason', 'not_available'))}`",
        f"- z_score: `{_fmt(regression.get('z_score'))}`",
        f"- trend: `{_fmt(regression.get('trend'))}`",
    ]

    lines += [
        "",
        "_Artifacts: eval results JSON, `outputs/ci_agent_trace.jsonl`, `outputs/ci_baseline_compare.json`, `outputs/ci_regression.json`._",
        "",
    ]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Generate Phase 5 CI PR markdown report.")
    parser.add_argument("--results", default=None, help="Path to lm-eval results JSON or output dir")
    parser.add_argument("--baseline-compare", default="outputs/ci_baseline_compare.json", help="Baseline compare JSON path")
    parser.add_argument("--regression", default="outputs/ci_regression.json", help="Long-term regression JSON path")
    parser.add_argument("--trace", default="outputs/ci_agent_trace.jsonl", help="Trace artifact path/link")
    parser.add_argument("--output", default="outputs/ci_pr_report.md", help="Markdown output path")
    parser.add_argument("--workflow", default=None)
    parser.add_argument("--commit-sha", default=None)
    parser.add_argument("--model", default=None)
    parser.add_argument("--tasks", default=None)
    parser.add_argument("--limit", default=None)
    args = parser.parse_args(argv)

    results, results_path = _load_results(args.results)
    compare = _load_json(args.baseline_compare)
    regression = _load_json(args.regression)

    report = render_report(
        results=results,
        results_path=results_path,
        compare=compare,
        regression=regression,
        trace_path=args.trace,
        workflow=args.workflow,
        commit_sha=args.commit_sha,
        model=args.model,
        tasks=args.tasks,
        limit=args.limit,
    )

    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(report, encoding="utf-8")
    print(str(out))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
