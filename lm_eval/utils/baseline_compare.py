"""Baseline comparison utilities for Phase 5 CI regression gating.

Compares main-branch baseline eval results against current PR results.
No external dependencies; safe to import in CI.
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any


DEFAULT_METRIC_PRIORITY = (
    "judge_score,none",
    "judge_score",
    "exact_match,none",
    "acc,none",
    "accuracy,none",
)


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


_NON_SCORE_KEYS = {"alias", "name", "sample_len", "n_samples", "num_fewshot"}


def extract_task_score(
    metrics: dict[str, Any],
    metric_priority: tuple[str, ...] = DEFAULT_METRIC_PRIORITY,
) -> tuple[str | None, float | None]:
    """Pick a representative numeric score from a task metrics dict."""
    for key in metric_priority:
        if key in metrics and _is_number(metrics[key]):
            return key, float(metrics[key])
    # Fallback: first numeric non-stderr metric-like value.
    for key, value in metrics.items():
        if key.endswith("_stderr") or key in _NON_SCORE_KEYS:
            continue
        if not _is_number(value):
            continue
        # Prefer metric keys emitted by lm-eval ("metric,filter") or obvious score names.
        if "," in key or key in {"acc", "accuracy", "exact_match", "judge_score"}:
            return key, float(value)
    return None, None


def load_results(path: str | Path) -> dict[str, Any]:
    """Load an lm-eval results JSON file."""
    p = Path(path)
    data = json.loads(p.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"Expected JSON object in {p}")
    return data


class BaselineComparator:
    """Compare baseline vs current evaluation results for CI gating."""

    def __init__(
        self,
        *,
        drop_threshold: float = 0.1,
        z_threshold: float = -2.0,
        min_history: int = 2,
        metric_priority: tuple[str, ...] = DEFAULT_METRIC_PRIORITY,
    ) -> None:
        self.drop_threshold = float(drop_threshold)
        self.z_threshold = float(z_threshold)
        self.min_history = int(min_history)
        self.metric_priority = tuple(metric_priority)

    def compare(
        self,
        *,
        baseline_score: float | None = None,
        current_score: float,
        task_name: str,
        model_name: str = "unknown",
        task_version: str = "v1",
        history: list[float] | None = None,
        metric: str | None = None,
    ) -> dict[str, Any]:
        """Compare one task score against a baseline and/or history.

        Returns a dict with is_regression decision and audit fields.
        """
        if not _is_number(current_score):
            raise ValueError(f"current_score must be a finite number, got {current_score!r}")
        current_score = float(current_score)

        hist = [float(v) for v in (history or []) if _is_number(v)]
        has_baseline = baseline_score is not None and _is_number(baseline_score)
        baseline = float(baseline_score) if has_baseline else None

        result: dict[str, Any] = {
            "task_name": task_name,
            "model_name": model_name,
            "task_version": task_version,
            "metric": metric,
            "baseline_score": baseline,
            "current_score": current_score,
            "delta": None,
            "is_regression": False,
            "reason": "no_baseline",
            "history": hist,
            "z_score": None,
        }

        if not has_baseline and len(hist) < self.min_history:
            result["reason"] = "cold_start"
            return result

        # Absolute delta vs baseline (main vs PR)
        if has_baseline:
            delta = current_score - baseline
            result["delta"] = delta
            result["reason"] = "within_threshold"
            if (baseline - current_score) > self.drop_threshold:
                result["is_regression"] = True
                result["reason"] = "absolute_drop"
                return result

        # Z-score / trend against history (long-term signal)
        if len(hist) >= self.min_history:
            mu = _mean(hist)
            sigma = _std(hist)
            # Treat near-zero variance as zero to avoid float-noise false z-scores.
            zero_var = sigma <= 1e-12 or math.isclose(sigma, 0.0, abs_tol=1e-12)
            if zero_var:
                z = 0.0 if math.isclose(current_score, mu, rel_tol=0.0, abs_tol=1e-12) else (-math.inf if current_score < mu else math.inf)
            else:
                z = (current_score - mu) / sigma
            result["z_score"] = z
            result["history_mean"] = mu
            result["history_std"] = sigma

            if current_score < mu and zero_var:
                result["is_regression"] = True
                result["reason"] = "zero_variance_drop"
                return result
            if not zero_var and z < self.z_threshold:
                result["is_regression"] = True
                result["reason"] = "z_score_regression"
                return result

            # Continuous downward trend: last 3 strictly decreasing including current
            recent = (hist + [current_score])[-3:]
            if len(recent) == 3 and recent[0] > recent[1] > recent[2]:
                result["is_regression"] = True
                result["reason"] = "continuous_downward_trend"
                return result

            if not has_baseline:
                result["reason"] = "history_ok"

        return result

    def compare_results(
        self,
        *,
        baseline: dict[str, Any] | None,
        current: dict[str, Any],
        task_version: str = "v1",
    ) -> dict[str, Any]:
        """Compare two lm-eval results JSON objects.

        Aligns by (task_name, model_name, task_version). Returns per-task
        decisions and an aggregate is_regression.
        """
        current_results = (current or {}).get("results") or {}
        baseline_results = ((baseline or {}).get("results") or {}) if isinstance(baseline, dict) else {}
        model_name = str(
            (current or {}).get("model_name")
            or (current or {}).get("config", {}).get("model")
            or "unknown"
        )
        baseline_model = str(
            ((baseline or {}).get("model_name") or ((baseline or {}).get("config", {}) or {}).get("model") or "unknown")
            if isinstance(baseline, dict)
            else "unknown"
        )

        comparisons: list[dict[str, Any]] = []
        for task_name, metrics in current_results.items():
            if not isinstance(metrics, dict):
                continue
            metric_key, current_score = extract_task_score(metrics, self.metric_priority)
            if current_score is None:
                comparisons.append(
                    {
                        "task_name": task_name,
                        "model_name": model_name,
                        "task_version": task_version,
                        "metric": None,
                        "baseline_score": None,
                        "current_score": None,
                        "delta": None,
                        "is_regression": False,
                        "reason": "no_numeric_metric",
                    }
                )
                continue

            baseline_score = None
            base_metrics = baseline_results.get(task_name)
            model_mismatch = False
            if isinstance(base_metrics, dict):
                # Align model when baseline declares one; mismatch => no baseline.
                if baseline_model != "unknown" and model_name != "unknown" and baseline_model != model_name:
                    baseline_score = None
                    model_mismatch = True
                else:
                    if metric_key and metric_key in base_metrics and _is_number(base_metrics[metric_key]):
                        baseline_score = float(base_metrics[metric_key])
                    else:
                        _, baseline_score = extract_task_score(base_metrics, self.metric_priority)

            comp = self.compare(
                baseline_score=baseline_score,
                current_score=current_score,
                task_name=task_name,
                model_name=model_name,
                task_version=task_version,
                metric=metric_key,
            )
            if model_mismatch:
                comp["reason"] = "model_mismatch"
                comp["baseline_score"] = None
                comp["delta"] = None
                comp["is_regression"] = False
            comparisons.append(comp)

        regressions = [c for c in comparisons if c.get("is_regression") is True]
        return {
            "is_regression": len(regressions) > 0,
            "reason": "regression_detected" if regressions else "ok",
            "model_name": model_name,
            "baseline_model_name": baseline_model if isinstance(baseline, dict) else None,
            "task_version": task_version,
            "comparisons": comparisons,
            "regressions": regressions,
        }
