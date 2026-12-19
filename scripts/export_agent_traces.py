"""
Export agent-task evaluation samples into a JSONL trace file.

This script is intentionally lightweight and offline:
- runs a selected agent task with a fixed dummy LM
- uses lm_eval.simple_evaluate(..., log_samples=True)
- converts logged samples into TraceRecorder JSONL records

It does not modify harness evaluation logic.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from lm_eval import simple_evaluate
from lm_eval.api.model import LM
from lm_eval.memory.trace_recorder import TraceRecorder


class FixedAgentMathLM(LM):
    @classmethod
    def create_from_arg_string(cls, arg_string, additional_config=None):
        return cls()

    def loglikelihood(self, requests, disable_tqdm: bool = False):
        return [(-0.0, False) for _ in requests]

    def loglikelihood_rolling(self, requests, disable_tqdm: bool = False):
        return [-0.0 for _ in requests]

    def generate_until(self, requests, disable_tqdm: bool = False):
        outputs: list[str] = []
        for req in requests:
            prompt = req.arguments[0]
            if "17 * 23" in prompt:
                outputs.append("FINAL: 391")
            elif "144 / 12" in prompt:
                outputs.append("FINAL: 12")
            elif "5 notebooks" in prompt or "7 dollars" in prompt:
                outputs.append("FINAL: 35")
            elif "(25 + 17) * 2" in prompt:
                outputs.append("FINAL: 84")
            elif "100 and spend 38" in prompt:
                outputs.append("FINAL: 62")
            else:
                outputs.append("FINAL: 0")
        return outputs


class FixedAgentCodeFixLM(LM):
    @classmethod
    def create_from_arg_string(cls, arg_string, additional_config=None):
        return cls()

    def loglikelihood(self, requests, disable_tqdm: bool = False):
        return [(-0.0, False) for _ in requests]

    def loglikelihood_rolling(self, requests, disable_tqdm: bool = False):
        return [-0.0 for _ in requests]

    def generate_until(self, requests, disable_tqdm: bool = False):
        outputs: list[str] = []
        for req in requests:
            prompt = req.arguments[0]
            if "sum of 1 through 5" in prompt and "range(1, 5)" in prompt:
                outputs.append("FINAL:\n```python\ntotal = 0\nfor i in range(1, 6):\n    total += i\nprint(total)\n```")
            elif "factorial(5)" in prompt and "return 0" in prompt:
                outputs.append("FINAL:\n```python\ndef factorial(n):\n    if n == 0:\n        return 1\n    return n * factorial(n - 1)\n\nprint(factorial(5))\n```")
            elif "Hello, Ada" in prompt and "{nam}" in prompt:
                outputs.append('FINAL:\n```python\nname = "Ada"\nprint(f"Hello, {name}")\n```')
            elif "even numbers from 2 to 6" in prompt and "n % 2 == 1" in prompt:
                outputs.append("FINAL:\n```python\nfor n in range(2, 7):\n    if n % 2 == 0:\n        print(n)\n```")
            elif "length of the list" in prompt and "len(items) - 1" in prompt:
                outputs.append('FINAL:\n```python\nitems = ["a", "b", "c", "d"]\nprint(len(items))\n```')
            else:
                outputs.append("FINAL:\n```python\nprint('unknown')\n```")
        return outputs


class FixedAgentDocQALM(LM):
    @classmethod
    def create_from_arg_string(cls, arg_string, additional_config=None):
        return cls()

    def loglikelihood(self, requests, disable_tqdm: bool = False):
        return [(-0.0, False) for _ in requests]

    def loglikelihood_rolling(self, requests, disable_tqdm: bool = False):
        return [-0.0 for _ in requests]

    def generate_until(self, requests, disable_tqdm: bool = False):
        outputs: list[str] = []
        for req in requests:
            prompt = req.arguments[0]
            if "capital of France" in prompt:
                outputs.append("FINAL: Paris")
            elif "Red Planet" in prompt:
                outputs.append("FINAL: Mars")
            elif "Python programming language" in prompt:
                outputs.append("FINAL: Guido van Rossum")
            elif "chemical symbol for water" in prompt:
                outputs.append("FINAL: H2O")
            elif "highest mountain on Earth" in prompt:
                outputs.append("FINAL: Mount Everest")
            else:
                outputs.append("FINAL: unknown")
        return outputs


MODEL_FACTORIES = {
    "agent_math": FixedAgentMathLM,
    "agent_code_fix": FixedAgentCodeFixLM,
    "agent_doc_qa": FixedAgentDocQALM,
}


def _extract_model_output(sample: dict[str, Any]) -> str:
    filtered = sample.get("filtered_resps")
    if isinstance(filtered, list) and filtered:
        v = filtered[0]
        if isinstance(v, list) and v:
            return str(v[0])
        return str(v)
    resps = sample.get("resps")
    if isinstance(resps, list) and resps:
        v = resps[0]
        if isinstance(v, list) and v:
            return str(v[0])
        return str(v)
    return ""


def _extract_final_answer(model_output: str) -> str:
    text = (model_output or "").strip()
    marker = "FINAL:"
    if marker in text:
        return text.split(marker, 1)[1].strip()
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    return lines[-1] if lines else ""


def _extract_score(sample: dict[str, Any]) -> float | None:
    for key in ("exact_match", "acc"):
        if key in sample and isinstance(sample[key], (int, float)):
            return float(sample[key])
    return None


def build_trace_record(task_name: str, sample: dict[str, Any], run_id: str, model_name: str) -> dict[str, Any]:
    model_output = _extract_model_output(sample)
    final_answer = _extract_final_answer(model_output)
    prompt = ""
    args = sample.get("arguments")
    if isinstance(args, list) and args:
        first = args[0]
        if isinstance(first, (list, tuple)) and first:
            prompt = str(first[0])
        else:
            prompt = str(first)

    trace = [
        {
            "step": 0,
            "state": "pending",
            "thought": "Task request constructed by lm_eval.",
            "tool_call": None,
            "observation": None,
            "final": None,
        },
        {
            "step": 1,
            "state": "finished",
            "thought": "Model produced final answer.",
            "tool_call": None,
            "observation": None,
            "final": final_answer,
            "raw_output": model_output,
            "prompt": prompt,
        },
    ]

    return {
        "run_id": run_id,
        "task_id": f"{task_name}#{sample.get('doc_id')}",
        "trace": trace,
        "final_answer": final_answer,
        "score": _extract_score(sample),
        "model_name": model_name,
        "task_name": task_name,
        "extra": {
            "doc_id": sample.get("doc_id"),
            "target": sample.get("target"),
            "metrics": sample.get("metrics"),
            "filter": sample.get("filter"),
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Export agent task samples to JSONL traces (offline demo)")
    parser.add_argument("--task", choices=sorted(MODEL_FACTORIES.keys()), default="agent_math")
    parser.add_argument("--limit", type=int, default=3)
    parser.add_argument("--run-id", default="local-agent-demo")
    parser.add_argument("--output", default="outputs/agent_traces.jsonl")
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
    recorder = TraceRecorder(args.output, default_model_name=type(model).__name__, default_task_name=args.task)

    # overwrite file for deterministic demo runs
    out_path = Path(args.output)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("", encoding="utf-8")

    for sample in samples:
        rec = build_trace_record(args.task, sample, run_id=args.run_id, model_name=type(model).__name__)
        recorder.save_trace(**rec)

    print(json.dumps({
        "task": args.task,
        "run_id": args.run_id,
        "samples_exported": len(samples),
        "output": str(out_path),
        "metrics": (results.get("results") or {}).get(args.task, {}),
    }, ensure_ascii=False))


if __name__ == "__main__":
    main()
