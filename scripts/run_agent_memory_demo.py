"""Offline demo: Phase 4 memory inject + write-back without Docker.

This script runs an offline dummy LM against the ``agent_math`` task with
``memory_inject`` and ``memory_write`` enabled, backed by the in-memory
``InMemoryLongTermMemory`` mock store (no Docker, no real Mem0 service, no
``[memory]`` extra required).

It demonstrates:
  1. Pre-populate long-term memory with a few "memories".
  2. Run ``simple_evaluate`` with memory injection -- retrieved memories are
     prepended to agent prompts (Few-shot style).
  3. After each sample, write the key trajectory back to long-term memory
     (best-effort policy by default).
  4. Print the ``memory_hit_rate`` and ``memory_write_count`` metrics from the
     evaluation result.

Run:
    python scripts/run_agent_memory_demo.py --limit 3 --run-id phase4-demo
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

# Allow running as `python scripts/run_agent_memory_demo.py` from repo root.
REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from lm_eval import simple_evaluate
from lm_eval.memory.mock_store import InMemoryLongTermMemory

try:
    from scripts.export_agent_traces import FixedAgentMathLM
except ImportError:  # pragma: no cover - direct script execution from scripts/
    from export_agent_traces import FixedAgentMathLM  # type: ignore[no-redef]


def pre_populate_memory(store: InMemoryLongTermMemory, task_name: str) -> None:
    """Seed the mock store with a few example memories for the given task."""
    memories = [
        (
            "Always double-check the final arithmetic before answering.",
            {"task_name": task_name, "run_id": "seed"},
        ),
        (
            "When the question asks for a sum, add all terms and output FINAL: <total>.",
            {"task_name": task_name, "run_id": "seed"},
        ),
        (
            "For word problems, extract the numbers first, then compute.",
            {"task_name": task_name, "run_id": "seed"},
        ),
    ]
    for content, metadata in memories:
        store.add([{"role": "user", "content": content}], metadata=metadata)


def run_demo(
    *,
    limit: int,
    run_id: str,
    output: str,
    task: str = "agent_math",
) -> dict[str, Any]:
    """Run the Phase 4 memory demo end-to-end using a mock store."""
    store = InMemoryLongTermMemory()
    pre_populate_memory(store, task)

    model = FixedAgentMathLM()
    results = simple_evaluate(
        model=model,
        tasks=[task],
        limit=limit,
        bootstrap_iters=0,
        log_samples=True,
        memory_store=store,
        memory_inject=True,
        memory_write=True,
        memory_top_k=3,
        memory_max_chars=2000,
        memory_write_failure_policy="best_effort",
    )
    if results is None:
        raise RuntimeError("simple_evaluate returned None")

    metrics = results.get("results", {}).get(task, {})
    hit_rate = metrics.get("memory_hit_rate,none")
    write_count = metrics.get("memory_write_count,none")
    exact_match = metrics.get("exact_match,none")

    out_path = Path(output)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("", encoding="utf-8")

    samples = ((results.get("samples") or {}).get(task)) or []
    written = 0
    with out_path.open("a", encoding="utf-8") as f:
        for sample in samples:
            record = {
                "run_id": run_id,
                "task_name": task,
                "doc_id": sample.get("doc_id"),
                "target": sample.get("target"),
                "metrics": {
                    k: v
                    for k, v in sample.items()
                    if k in ("exact_match", "memory_hit_rate", "memory_write_count")
                    and isinstance(v, (int, float, bool))
                },
            }
            f.write(json.dumps(record, ensure_ascii=False) + "\n")
            if record["metrics"]:
                written += 1

    items = store.all_items()
    return {
        "task": task,
        "run_id": run_id,
        "samples": len(samples),
        "exact_match": exact_match,
        "memory_hit_rate": hit_rate,
        "memory_write_count": write_count,
        "memories_in_store": len(items),
        "samples_written": written,
        "output": str(out_path),
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Offline Phase 4 memory demo: inject + write-back (mock store, no Docker)"
    )
    parser.add_argument(
        "--task",
        default="agent_math",
        help="Agent task to run (default: agent_math)",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=3,
        help="Number of validation examples to run",
    )
    parser.add_argument(
        "--run-id",
        default="phase4-memory-demo",
        help="Run identifier stored in memory metadata",
    )
    parser.add_argument(
        "--output",
        default="outputs/phase4_memory_demo.jsonl",
        help="Output JSONL path",
    )
    args = parser.parse_args()

    result = run_demo(
        limit=args.limit,
        run_id=args.run_id,
        output=args.output,
        task=args.task,
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
