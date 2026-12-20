"""Phase 6 Streamlit dashboard: model comparison, memory hit rate, trace replay.

Read-only data sources under ``outputs/``:
  - eval results JSON (``--output_path`` product)
  - trace JSONL (``--agent_trace_output`` product)
  - CI baseline compare JSON (``outputs/ci_baseline_compare.json``)
  - CI regression JSON (``outputs/ci_regression.json``)
  - score history JSONL (``outputs/ci_score_history.jsonl`` /
    ``outputs/memory/score_history.jsonl``)

Run:
    streamlit run streamlit_app.py
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

OUTPUTS_DIR = Path("outputs")


# ---------------------------------------------------------------------------
# Data loading layer (pure Python, importable without streamlit)
# ---------------------------------------------------------------------------

def _load_json(path: str | Path | None) -> dict[str, Any] | None:
    if not path:
        return None
    p = Path(path)
    if not p.exists() or not p.is_file():
        return None
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return None


def _load_jsonl(path: str | Path | None) -> list[dict[str, Any]]:
    if not path:
        return []
    p = Path(path)
    if not p.exists() or not p.is_file():
        return []
    rows: list[dict[str, Any]] = []
    for line in p.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            obj = json.loads(line)
            if isinstance(obj, dict):
                rows.append(obj)
        except Exception:
            continue
    return rows


def _as_float(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        f = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(f):
        return None
    return f


def discover_result_files() -> list[Path]:
    """Discover eval results JSON files under ``outputs/``."""
    if not OUTPUTS_DIR.exists():
        return []
    files: list[Path] = []
    for p in sorted(OUTPUTS_DIR.rglob("*")):
        if p.is_file() and p.suffix.lower() == ".json":
            name = p.name.lower()
            if any(k in name for k in ("result", "eval", "summary")):
                files.append(p)
    return files


def discover_trace_files() -> list[Path]:
    """Discover trace JSONL files under ``outputs/``."""
    if not OUTPUTS_DIR.exists():
        return []
    files: list[Path] = []
    for p in sorted(OUTPUTS_DIR.rglob("*")):
        if p.is_file() and p.suffix.lower() == ".jsonl":
            files.append(p)
    return files


def load_eval_results(path: str | Path) -> dict[str, Any] | None:
    """Load and normalize an lm-eval results JSON file."""
    data = _load_json(path)
    if data is None:
        return None
    results = data.get("results") or {}
    samples = data.get("samples") or {}
    return {
        "path": str(path),
        "results": results,
        "samples": samples,
        "config": data.get("config", {}),
    }


def extract_task_rows(results: dict[str, Any] | None) -> list[dict[str, Any]]:
    """Extract per-task metric rows from eval ``results`` dict."""
    rows: list[dict[str, Any]] = []
    for task_name, metrics in (results or {}).items():
        if not isinstance(metrics, dict):
            continue
        row: dict[str, Any] = {
            "task": str(task_name),
            "exact_match": _as_float(metrics.get("exact_match,none")),
            "judge_score": _as_float(metrics.get("judge_score,none")),
            "acc": _as_float(metrics.get("acc,none")),
            "accuracy": _as_float(metrics.get("accuracy,none")),
            "memory_hit_rate": _as_float(metrics.get("memory_hit_rate,none")),
            "memory_write_count": _as_float(metrics.get("memory_write_count,none")),
        }
        # Pick a primary score for charting/sorting.
        primary = (
            row["judge_score"]
            if row["judge_score"] is not None
            else row["exact_match"]
            if row["exact_match"] is not None
            else row["acc"]
            if row["acc"] is not None
            else row["accuracy"]
        )
        row["score"] = primary
        rows.append(row)
    return rows


def load_score_history() -> list[dict[str, Any]]:
    """Load score history from conventional files (first available wins)."""
    candidates = [
        OUTPUTS_DIR / "ci_score_history.jsonl",
        OUTPUTS_DIR / "memory" / "score_history.jsonl",
    ]
    for path in candidates:
        if path.exists():
            return _load_jsonl(path)
    return []


def load_baseline_compare() -> dict[str, Any] | None:
    return _load_json(OUTPUTS_DIR / "ci_baseline_compare.json")


def load_regression() -> dict[str, Any] | None:
    return _load_json(OUTPUTS_DIR / "ci_regression.json")


# ---------------------------------------------------------------------------
# Streamlit UI layer (optional hard dependency)
# ---------------------------------------------------------------------------

try:  # pragma: no cover - streamlit/pandas/plotly are optional extras
    import plotly.express as px  # type: ignore
    import pandas as pd  # type: ignore
    import streamlit as st  # type: ignore

    _HAS_STREAMLIT = True
except Exception:  # pragma: no cover - streamlit not installed
    _HAS_STREAMLIT = False
    st = None  # type: ignore[assignment]
    pd = None  # type: ignore[assignment]
    px = None  # type: ignore[assignment]


def _empty_state(message: str) -> None:
    if st is not None:
        st.info(message)


def page_model_comparison() -> None:
    """Page 1: Model comparison."""
    st.header("模型对比 / Model Comparison")
    st.caption(
        "Compare exact_match / judge_score / memory_hit_rate across tasks "
        "from a single eval results file."
    )

    result_files = discover_result_files()
    if not result_files:
        _empty_state(
            "No eval results JSON found under ``outputs/``. "
            "Run an evaluation first, e.g.:\n"
            "```\nlm_eval run --model dummy --tasks agent_math --limit 3 "
            "--output_path outputs/eval_out\n```"
        )
        return

    file_labels = [str(p) for p in result_files]
    selected = st.selectbox("Select results file", file_labels, index=0)
    data = load_eval_results(selected)
    if data is None:
        _empty_state(f"Failed to load results from {selected}")
        return

    rows = extract_task_rows(data["results"])
    if not rows:
        _empty_state("No task metrics found in the selected results file.")
        return

    df = pd.DataFrame(rows)

    # Filters
    col1, col2 = st.columns(2)
    with col1:
        tasks = st.multiselect(
            "Tasks",
            options=sorted(df["task"].unique().tolist()),
            default=sorted(df["task"].unique().tolist()),
        )
    with col2:
        metric = st.selectbox(
            "Primary metric",
            options=["score", "judge_score", "exact_match", "acc", "accuracy",
                     "memory_hit_rate", "memory_write_count"],
            index=0,
        )

    if tasks:
        df = df[df["task"].isin(tasks)]

    # Chart
    if metric in df.columns and df[metric].notna().any():
        chart_df = df.dropna(subset=[metric]).sort_values(metric, ascending=False)
        fig = px.bar(
            chart_df,
            x="task",
            y=metric,
            title=f"{metric} by task",
            color="task",
            text=metric,
        )
        fig.update_traces(texttemplate="%{text:.3f}", textposition="outside")
        fig.update_layout(showlegend=False, xaxis_tickangle=-45)
        st.plotly_chart(fig, use_container_width=True)

    # Table
    st.subheader("Task results table")
    show_cols = ["task", "score", "judge_score", "exact_match", "acc", "accuracy",
                 "memory_hit_rate", "memory_write_count"]
    show_cols = [c for c in show_cols if c in df.columns]
    st.dataframe(df[show_cols], use_container_width=True, hide_index=True)

    # CI regression summary (if available)
    st.divider()
    st.subheader("CI regression signals")
    baseline = load_baseline_compare()
    regression = load_regression()
    if baseline is None and regression is None:
        _empty_state("No CI baseline/regression data found.")
    else:
        bcol, rcol = st.columns(2)
        with bcol:
            st.markdown("**Baseline compare (main vs PR)**")
            if baseline:
                st.json(baseline)
            else:
                st.caption("Not available")
        with rcol:
            st.markdown("**Long-term regression detection**")
            if regression:
                st.json(regression)
            else:
                st.caption("Not available")


def page_memory_hit_rate() -> None:
    """Page 2: Memory hit rate."""
    st.header("记忆命中率 / Memory Hit Rate")
    st.caption(
        "memory_hit_rate / memory_write_count across runs and tasks. "
        "Enable memory_inject/memory_write when evaluating to populate."
    )

    result_files = discover_result_files()
    if not result_files:
        _empty_state(
            "No eval results JSON found under ``outputs/``. "
            "Run an evaluation with memory enabled first, e.g.:\n"
            "```\nlm_eval run --model dummy --tasks agent_math --limit 3 "
            "--memory_inject true --memory_write true --output_path outputs/mem_eval_out\n```"
        )
        return

    rows: list[dict[str, Any]] = []
    for f in result_files:
        data = load_eval_results(f)
        if data is None:
            continue
        config = data.get("config") or {}
        run_id = config.get("run_id")
        if not run_id:
            # 降级：config 中无 run_id 时，以文件名作为运行标识，并标记来源
            run_id = f"file:{Path(data['path']).name}"
        for task_name, metrics in (data.get("results") or {}).items():
            if not isinstance(metrics, dict):
                continue
            hit = _as_float(metrics.get("memory_hit_rate,none"))
            write = _as_float(metrics.get("memory_write_count,none"))
            if hit is None and write is None:
                continue
            rows.append({
                "run_id": str(run_id),
                "task": str(task_name),
                "file": str(f),
                "memory_hit_rate": hit,
                "memory_write_count": write,
            })

    if not rows:
        _empty_state(
            "No memory metrics found in any results file. "
            "Enable memory_inject/memory_write when evaluating."
        )
        return

    df = pd.DataFrame(rows)

    st.subheader("memory_hit_rate by run / task")
    hit_df = df.dropna(subset=["memory_hit_rate"])
    if not hit_df.empty:
        fig = px.bar(
            hit_df,
            x="run_id",
            y="memory_hit_rate",
            color="task",
            title="memory_hit_rate",
            barmode="group",
        )
        fig.update_layout(xaxis_tickangle=-45)
        st.plotly_chart(fig, use_container_width=True)

    st.subheader("memory_write_count by run / task")
    write_df = df.dropna(subset=["memory_write_count"])
    if not write_df.empty:
        fig2 = px.bar(
            write_df,
            x="run_id",
            y="memory_write_count",
            color="task",
            title="memory_write_count",
            barmode="group",
        )
        fig2.update_layout(xaxis_tickangle=-45)
        st.plotly_chart(fig2, use_container_width=True)

    st.subheader("Memory metrics table")
    st.dataframe(df, use_container_width=True, hide_index=True)

    # Score history trend (long-term)
    st.divider()
    st.subheader("Long-term score trend (from score history)")
    history = load_score_history()
    if not history:
        _empty_state(
            "No score history file found "
            "(outputs/ci_score_history.jsonl or outputs/memory/score_history.jsonl)."
        )
    else:
        hist_df = pd.DataFrame(history)
        score_col = None
        for c in ("score", "judge_score", "task_score", "exact_match"):
            if c in hist_df.columns:
                hist_df[c] = pd.to_numeric(hist_df[c], errors="coerce")
                score_col = c
                break
        if score_col and "task_name" in hist_df.columns:
            task_opts = sorted(hist_df["task_name"].dropna().unique().tolist())
            sel_task = st.selectbox("Task", options=["(all)"] + task_opts, index=0)
            plot_df = hist_df if sel_task == "(all)" else hist_df[
                hist_df["task_name"] == sel_task
            ]
            if "timestamp" in plot_df.columns:
                plot_df = plot_df.sort_values("timestamp")
            x_col = "timestamp" if "timestamp" in plot_df.columns else plot_df.index
            fig3 = px.line(
                plot_df,
                x=x_col,
                y=score_col,
                color="task_name" if sel_task == "(all)" else None,
                title="Score trend over time",
                markers=True,
            )
            st.plotly_chart(fig3, use_container_width=True)
        else:
            st.dataframe(hist_df, use_container_width=True, hide_index=True)


def page_trace_replay() -> None:
    """Page 3: Trace replay."""
    st.header("轨迹回放 / Trace Replay")
    st.caption(
        "Replay an agent trace JSONL record: thought → tool call → observation → "
        "final answer."
    )

    trace_files = discover_trace_files()
    if not trace_files:
        _empty_state(
            "No trace JSONL found under ``outputs/``. "
            "Run an evaluation with ``--agent_trace_output`` first, e.g.:\n"
            "```\nlm_eval run --model dummy --tasks agent_math --limit 2 "
            "--agent_trace_output outputs/trace.jsonl\n```"
        )
        return

    selected_file = st.selectbox(
        "Select trace file",
        options=[str(p) for p in trace_files],
        index=0,
    )
    records = _load_jsonl(selected_file)
    if not records:
        _empty_state(f"No trace records found in {selected_file}")
        return

    options: list[str] = []
    for rec in records:
        label = (
            f"{rec.get('task_name', '?')} | "
            f"doc={rec.get('doc_id', '?')} | "
            f"run={rec.get('run_id', '?')} | "
            f"model={rec.get('model_name', '?')}"
        )
        options.append(label)

    sel_idx = st.selectbox(
        "Select trace record",
        options=list(range(len(options))),
        format_func=lambda i: options[i],
    )
    rec = records[sel_idx]

    st.subheader("Record header")
    hcol1, hcol2, hcol3, hcol4 = st.columns(4)
    with hcol1:
        st.metric("Task", str(rec.get("task_name", "-")))
    with hcol2:
        st.metric("Doc ID", str(rec.get("doc_id", "-")))
    with hcol3:
        st.metric("Model", str(rec.get("model_name", "-")))
    with hcol4:
        st.metric("Score", str(rec.get("task_score", rec.get("score", "-"))))

    # Judge info
    judge = rec.get("judge")
    if isinstance(judge, dict) and judge:
        st.subheader("Judge")
        jcol1, jcol2 = st.columns(2)
        with jcol1:
            st.metric("Judge score", str(judge.get("score", "-")))
            st.metric("Passed", str(judge.get("passed", "-")))
        with jcol2:
            st.metric("Threshold", str(judge.get("threshold", "-")))
        if judge.get("comment"):
            st.caption(f"Comment: {judge.get('comment')}")

    # Final answer
    st.subheader("Final answer")
    st.write(rec.get("final_answer", "-"))

    # Trace steps
    st.subheader("Trace steps")
    trace = rec.get("trace")
    if isinstance(trace, list) and trace:
        for i, step in enumerate(trace):
            with st.expander(f"Step {i + 1}", expanded=(i == 0)):
                if isinstance(step, dict):
                    shown = {"thought", "thinking", "action", "tool", "tool_call",
                             "observation", "result", "content", "role"}
                    for key in ("thought", "thinking", "action", "tool", "tool_call",
                                "observation", "result", "content", "role"):
                        if key in step and step[key] is not None:
                            st.markdown(f"**{key}:**")
                            st.code(str(step[key]))
                    for k, v in step.items():
                        if k not in shown and v is not None:
                            st.markdown(f"**{k}:**")
                            st.code(str(v))
                else:
                    st.code(str(step))
    else:
        _empty_state("No trace steps found in this record.")

    # Extra
    extra = rec.get("extra")
    if isinstance(extra, dict) and extra:
        with st.expander("Extra metadata"):
            st.json(extra)


# ---------------------------------------------------------------------------
# App shell
# ---------------------------------------------------------------------------

def main() -> None:
    if not _HAS_STREAMLIT:
        raise SystemExit(
            "streamlit/pandas/plotly not installed. Install with:\n"
            "  pip install -e .[dashboard]"
        )

    st.set_page_config(
        page_title="Agent Eval Dashboard",
        page_icon="📊",
        layout="wide",
    )

    st.title("📊 Agent Evaluation Dashboard")
    st.caption(
        "Read-only dashboard over Phase 1-5 outputs: eval results, traces, "
        "memory metrics, CI baseline comparison and regression detection."
    )

    page = st.sidebar.radio(
        "Navigate",
        options=["Model comparison", "Memory hit rate", "Trace replay"],
        index=0,
    )

    if page == "Model comparison":
        page_model_comparison()
    elif page == "Memory hit rate":
        page_memory_hit_rate()
    elif page == "Trace replay":
        page_trace_replay()

    st.divider()
    st.caption(
        "Data sources: ``outputs/`` (eval JSON, trace JSONL, CI report JSON). "
        "No data is written by this dashboard."
    )


if __name__ == "__main__":
    main()
