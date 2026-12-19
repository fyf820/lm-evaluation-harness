from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

# Allow running as `python scripts/demo_agent_multistep_trace.py` from repo root.
REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from lm_eval.memory.trace_recorder import TraceRecorder
from lm_eval.tasks.agent_math.utils import AgentMathTask
from lm_eval.tools.calculator import CalculatorTool


DEFAULT_CONFIG = {
    "task": "agent_math",
    "dataset_path": "json",
    "dataset_kwargs": {"data_files": {"validation": "lm_eval/tasks/agent_math/data/validation.jsonl"}},
    "test_split": "validation",
    "output_type": "generate_until",
    "doc_to_text": "{{question}}",
    "doc_to_target": "{{answer}}",
    "target_delimiter": " ",
    "generation_kwargs": {"until": ["\n\n"], "max_gen_toks": 64, "temperature": 0.0, "do_sample": False},
    "num_fewshot": 0,
    "metric_list": [{"metric": "exact_match", "aggregation": "mean", "higher_is_better": True}],
    "metadata": {"version": 0.0, "max_steps": 3, "tool_names": ["calculator"]},
}


def _extract_math_expression(question: str) -> str:
    """Heuristic extractor for the demo dataset (offline, deterministic)."""
    q = (question or "").strip()
    m = re.search(r"What is\s+(.+?)\?\s*Reply", q, flags=re.IGNORECASE)
    if m:
        return m.group(1).strip()
    m = re.search(r"Compute\s+(.+?)\.\s*Reply", q, flags=re.IGNORECASE)
    if m:
        return m.group(1).strip()
    # Fallback: grab first arithmetic-looking chunk.
    m = re.search(r"([0-9\(\)\s\+\-\*\/\^\.]+)", q)
    if m:
        return m.group(1).strip()
    return q


def _fake_model_tool_call(question: str) -> str:
    expr = _extract_math_expression(question)
    # Use '^' in one case to show the tool/model interface can carry the raw expression;
    # CalculatorTool itself expects Python syntax, so we normalize before execution below.
    payload = {"thought": "I should calculate this expression.", "tool_call": {"name": "calculator", "input": expr}}
    return json.dumps(payload, ensure_ascii=False)


def _normalize_calc_input(expr: str) -> str:
    # Demo normalization for common math notation.
    return expr.replace("^", "**")


def _fake_model_final(observation: str | None) -> str:
    if not observation:
        return "FINAL: "
    try:
        obs = json.loads(observation)
    except Exception:
        return f"FINAL: {observation}"
    if obs.get("ok") and "output" in obs:
        return f"FINAL: {obs['output']}"
    return f"FINAL: ERROR {obs.get('error', 'unknown error')}"


def run_demo(*, limit: int, run_id: str, output: str) -> dict[str, Any]:
    task = AgentMathTask(config=DEFAULT_CONFIG)
    task.download(task.config.dataset_kwargs)
    docs = list(task.validation_docs())[:limit]

    recorder = TraceRecorder(output, default_model_name="FakeRuleModel", default_task_name="agent_math")
    out_path = Path(output)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("", encoding="utf-8")  # deterministic demo output

    tools = {"calculator": CalculatorTool()}
    exported = 0
    scores: list[float] = []

    for i, doc in enumerate(docs):
        trace = task.init_trace(doc)
        question = task.doc_to_text(doc)
        target = task.doc_to_target(doc)

        # Step 1: model decides to call calculator.
        model_out_1 = _fake_model_tool_call(question)
        # Normalize tool input before execution (simulates an agent/tooling layer handling syntax).
        parsed = task.parse_model_output(model_out_1)
        if isinstance(parsed.get("tool_call"), dict):
            parsed["tool_call"]["input"] = _normalize_calc_input(str(parsed["tool_call"].get("input", "")))
            model_out_1 = json.dumps(parsed, ensure_ascii=False)
        trace = task.step_once(doc, trace, model_out_1, tools=tools)

        # Step 2: model reads observation and returns FINAL.
        observation = trace[-1].get("observation")
        model_out_2 = _fake_model_final(observation)
        trace = task.step_once(doc, trace, model_out_2, tools=tools)

        final_answer = trace[-1].get("final", "")
        score = float(task.score_prediction(final_answer, target, doc))
        scores.append(score)

        recorder.save_trace(
            run_id=run_id,
            task_id=f"agent_math#{i}",
            trace=trace,
            final_answer=final_answer,
            score=score,
            model_name="FakeRuleModel",
            task_name="agent_math",
            extra={
                "doc_id": i,
                "question": question,
                "target": str(target),
                "trace_mode": "offline_multistep_tool_demo",
                "tool_names": task.get_tool_names(),
            },
        )
        exported += 1

    return {
        "task": "agent_math",
        "run_id": run_id,
        "samples_exported": exported,
        "output": str(out_path),
        "mean_exact_match": (sum(scores) / len(scores)) if scores else 0.0,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Offline multi-step agent trace demo (tool_call -> tool -> FINAL)")
    parser.add_argument("--limit", type=int, default=3, help="Number of validation examples to run")
    parser.add_argument("--run-id", default="demo-multistep-math", help="Run identifier stored in trace records")
    parser.add_argument("--output", default="outputs/agent_math_multistep_traces.jsonl", help="Output JSONL path")
    args = parser.parse_args()

    result = run_demo(limit=args.limit, run_id=args.run_id, output=args.output)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
