"""Long-term regression detection for Phase 5 CI.

Compares a current score against historical scores using Z-score and
continuous-downward-trend checks. Designed for offline/CI use.

History sources (first available wins):
  1. --history-file (JSONL or JSON list) - recommended for CI/offline.
  2. --memory-backend mem0 (optional; requires mem0 deps + config) - best effort.
  3. No history => cold start (is_regression=false).

Exit code:
  0 - no regression (or cold start / skipped)
  1 - regression detected
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(float(value))


def _mean(values: list[float]) -> float:
    return sum(values) / len(values)


def _std(values: list[float]) -> float:
    if len(values) < 2:
        return 0.0
    mu = _mean(values)
    var = sum((v - mu) ** 2 for v in values) / (len(values) - 1)
    return math.sqrt(var)


def _load_history_file(path: str | Path) -> list[dict[str, Any]]:
    p = Path(path)
    if not p.exists():
        return []
    text = p.read_text(encoding="utf-8").strip()
    if not text:
        return []
    # JSON list
    if text.startswith("["):
        data = json.loads(text)
        if isinstance(data, list):
            return [x for x in data if isinstance(x, dict)]
        raise ValueError(f"Expected JSON list in {p}")
    # JSONL
    rows: list[dict[str, Any]] = []
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        obj = json.loads(line)
        if isinstance(obj, dict):
            rows.append(obj)
    return rows


def _extract_score(record: dict[str, Any]) -> float | None:
    for key in ("score", "judge_score", "task_score", "exact_match"):
        v = record.get(key)
        if _is_number(v):
            return float(v)
    # nested metrics dict
    metrics = record.get("metrics")
    if isinstance(metrics, dict):
        for key in ("judge_score", "task_score", "exact_match", "acc", "accuracy"):
            v = metrics.get(key)
            if _is_number(v):
                return float(v)
    return None


def _matches(record: dict[str, Any], *, task: str, task_version: str, model_version: str | None) -> bool:
    # Accept common field names.
    rec_task = record.get("task_name") or record.get("task")
    if rec_task is not None and str(rec_task) != str(task):
        return False
    rec_tv = record.get("task_version")
    if rec_tv is not None and str(rec_tv) != str(task_version):
        return False
    if model_version is not None:
        rec_mv = record.get("model_version") or record.get("model_name")
        if rec_mv is not None and str(rec_mv) != str(model_version):
            return False
    return True


def load_history_scores(
    *,
    task: str,
    task_version: str,
    model_version: str | None,
    history_n: int,
    history_file: str | None = None,
    memory_backend: str = "none",
) -> tuple[list[float], str]:
    """Load historical scores. Returns (scores_oldest_to_newest, source)."""
    # 1) Local file (preferred for CI/offline)
    candidates: list[Path] = []
    if history_file:
        candidates.append(Path(history_file))
    else:
        # Conventional defaults (only used if they exist)
        candidates.extend(
            [
                Path("outputs/ci_score_history.jsonl"),
                Path("outputs/memory/score_history.jsonl"),
            ]
        )

    for path in candidates:
        if path.exists():
            records = _load_history_file(path)
            scores: list[float] = []
            for rec in records:
                if not _matches(rec, task=task, task_version=task_version, model_version=model_version):
                    continue
                score = _extract_score(rec)
                if score is not None:
                    scores.append(score)
            # keep most recent N (assume file is chronological; if not, still deterministic)
            return scores[-max(history_n, 0):], f"file:{path.as_posix()}"

    # 2) Optional Mem0 backend (best effort)
    if memory_backend == "mem0":
        try:
            # Lazy imports: keep script runnable without mem0 deps.
            from lm_eval.memory.mem0_store import Mem0LongTermMemory  # type: ignore

            store = Mem0LongTermMemory()
            # Use a broad query; rely on metadata filters where supported.
            filters: dict[str, Any] = {"task_name": task, "task_version": task_version}
            if model_version is not None:
                filters["model_name"] = model_version
            hits = store.search(task, top_k=max(history_n, 0), filters=filters)
            scores = []
            for hit in hits:
                if not isinstance(hit, dict):
                    continue
                md = hit.get("metadata") or {}
                if not isinstance(md, dict):
                    md = {}
                # merge for matching convenience
                rec = {"task_name": task, **md, **{k: v for k, v in hit.items() if k != "metadata"}}
                if not _matches(rec, task=task, task_version=task_version, model_version=model_version):
                    continue
                score = _extract_score(rec)
                if score is None:
                    score = _extract_score(md)
                if score is not None:
                    scores.append(score)
            # Mem0 returns relevance-ordered hits; reverse to oldest->newest-ish best effort.
            scores = list(reversed(scores))[-max(history_n, 0):]
            return scores, "mem0"
        except Exception as e:
            # Fail open for history retrieval (do not block CI because memory backend missing).
            return [], f"mem0_unavailable:{type(e).__name__}"

    return [], "none"


def detect_regression(
    *,
    task: str,
    score: float,
    task_version: str = "v1",
    model_version: str | None = None,
    history: list[float] | None = None,
    history_n: int = 5,
    z_threshold: float = -2.0,
    min_history: int = 2,
    history_source: str = "none",
) -> dict[str, Any]:
    if not _is_number(score):
        raise ValueError(f"score must be a finite number, got {score!r}")
    score = float(score)
    hist = [float(v) for v in (history or []) if _is_number(v)]
    hist = hist[-max(history_n, 0):]

    out: dict[str, Any] = {
        "task": task,
        "score": score,
        "task_version": task_version,
        "model_version": model_version,
        "is_regression": False,
        "z_score": None,
        "trend": "insufficient_history",
        "reason": "cold_start",
        "history": hist,
        "history_source": history_source,
        "history_n": history_n,
        "z_threshold": z_threshold,
        "min_history": min_history,
    }

    if len(hist) < min_history:
        out["reason"] = "cold_start"
        out["trend"] = "insufficient_history"
        return out

    mu = _mean(hist)
    sigma = _std(hist)
    out["history_mean"] = mu
    out["history_std"] = sigma

    # Trend (last 3 including current when possible)
    recent = (hist + [score])[-3:]
    if len(recent) == 3:
        if recent[0] > recent[1] > recent[2]:
            out["trend"] = "continuous_downward"
        elif recent[0] < recent[1] < recent[2]:
            out["trend"] = "continuous_upward"
        else:
            out["trend"] = "mixed"
    else:
        out["trend"] = "insufficient_history"

    zero_var = sigma <= 1e-12 or math.isclose(sigma, 0.0, abs_tol=1e-12)
    if zero_var:
        z = 0.0 if math.isclose(score, mu, rel_tol=0.0, abs_tol=1e-12) else (-math.inf if score < mu else math.inf)
    else:
        z = (score - mu) / sigma
    out["z_score"] = z

    if score < mu and zero_var:
        out["is_regression"] = True
        out["reason"] = "zero_variance_drop"
        return out

    if not zero_var and z < z_threshold:
        out["is_regression"] = True
        out["reason"] = "z_score_regression"
        return out

    if out["trend"] == "continuous_downward":
        out["is_regression"] = True
        out["reason"] = "continuous_downward_trend"
        return out

    out["reason"] = "ok"
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Check long-term agent eval regression (Z-score / trend).")
    parser.add_argument("--task", required=True, help="Task name, e.g. agent_math")
    parser.add_argument("--score", required=True, type=float, help="Current score (0-1)")
    parser.add_argument("--task-version", default="v1", help="Task version (default: v1)")
    parser.add_argument("--model-version", default=None, help="Model version/name (optional)")
    parser.add_argument("--history-n", type=int, default=5, help="Number of historical scores to use (default: 5)")
    parser.add_argument("--z-threshold", type=float, default=-2.0, help="Z-score threshold (default: -2.0)")
    parser.add_argument("--min-history", type=int, default=2, help="Minimum history samples before detection (default: 2)")
    parser.add_argument("--output", default=None, help="Path to write JSON result")
    # Optional extensions (backward-compatible; not required by plan command)
    parser.add_argument("--history-file", default=None, help="Optional JSON/JSONL history file path")
    parser.add_argument(
        "--memory-backend",
        default="none",
        choices=["none", "mem0"],
        help="Optional history backend (default: none)",
    )
    args = parser.parse_args(argv)

    if not 0.0 <= args.score <= 1.0:
        # keep strict but explicit; scores in this project are 0-1
        print(f"ERROR: --score must be between 0 and 1, got {args.score}", file=sys.stderr)
        return 2
    if args.history_n < 0:
        print("ERROR: --history-n must be >= 0", file=sys.stderr)
        return 2
    if args.min_history < 0:
        print("ERROR: --min-history must be >= 0", file=sys.stderr)
        return 2

    history, source = load_history_scores(
        task=args.task,
        task_version=args.task_version,
        model_version=args.model_version,
        history_n=args.history_n,
        history_file=args.history_file,
        memory_backend=args.memory_backend,
    )

    result = detect_regression(
        task=args.task,
        score=args.score,
        task_version=args.task_version,
        model_version=args.model_version,
        history=history,
        history_n=args.history_n,
        z_threshold=args.z_threshold,
        min_history=args.min_history,
        history_source=source,
    )

    payload = json.dumps(result, ensure_ascii=False, indent=2)
    print(payload)

    if args.output:
        out = Path(args.output)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(payload + "\n", encoding="utf-8")

    return 1 if result.get("is_regression") is True else 0


if __name__ == "__main__":
    raise SystemExit(main())
