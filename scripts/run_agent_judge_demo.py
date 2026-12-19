"""Offline demo: judge agent traces with a mock or configured API judge.

This script is 14.1 scaffolding only: it does not change evaluator behavior.
It runs an offline dummy LM, builds Phase 2 style trace records, scores each
one, and writes Phase 3 style judged records to JSONL.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from lm_eval import simple_evaluate
from lm_eval.judge import JudgeRequest, MockJudge
from lm_eval.memory.trace_schema import normalize_trace_record

try:
    from scripts.export_agent_traces import (
        MODEL_FACTORIES,
        _extract_model_output,
        build_trace_record,
    )
except ImportError:  # pragma: no cover - direct script execution from scripts/
    from export_agent_traces import (  # type: ignore[no-redef]
        MODEL_FACTORIES,
        _extract_model_output,
        build_trace_record,
    )


def _extract_prompt(sample: dict[str, Any]) -> str:
    args = sample.get("arguments")
    if isinstance(args, list) and args:
        first = args[0]
        if isinstance(first, (list, tuple)) and first:
            return str(first[0])
        return str(first)
    return str(sample.get("target") or "")


def main() -> None:
    parser = argparse.ArgumentParser(description="Judge offline agent traces (Phase 3 demo)")
    parser.add_argument("--task", choices=sorted(MODEL_FACTORIES.keys()), default="agent_math")
    parser.add_argument("--limit", type=int, default=3)
    parser.add_argument("--run-id", default="local-judge-demo")
    parser.add_argument("--output", default="outputs/agent_judged_traces.jsonl")
    parser.add_argument("--score", type=float, default=0.8)
    parser.add_argument("--threshold", type=float, default=0.7)
    parser.add_argument("--comment", default="offline mock judge result")
    args = parser.parse_args()

    model = MODEL_FACTORIES[args.task]()
    results = simple_evaluate(
        model=model,
        tasks=[args.task],
        limit=args.limit,
        bootstrap_iters=0,
        log_samples=True,
    )
    if results is None:
        raise RuntimeError("simple_evaluate returned None")

    samples = ((results.get("samples") or {}).get(args.task)) or []
    judge = MockJudge(score=args.score, threshold=args.threshold, comment=args.comment)

    out_path = Path(args.output)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("", encoding="utf-8")

    scores: list[float] = []
    with out_path.open("a", encoding="utf-8") as f:
        for sample in samples:
            base = build_trace_record(args.task, sample, run_id=args.run_id, model_name=type(model).__name__)
            model_output = _extract_model_output(sample)
            result = judge.judge(
                JudgeRequest(
                    question=_extract_prompt(sample),
                    model_answer=model_output,
                    reference=str(sample.get("target") or ""),
                    trace=base["trace"],
                )
            )
            record = normalize_trace_record(base)
            record["judge"] = result.to_dict()
            f.write(json.dumps(record, ensure_ascii=False) + "\n")
            scores.append(result.score)

    mean_score = sum(scores) / len(scores) if scores else None
    print(
        json.dumps(
            {
                "task": args.task,
                "run_id": args.run_id,
                "samples_judged": len(samples),
                "judge_score_mean": mean_score,
                "output": str(out_path),
            },
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
