from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from lm_eval import simple_evaluate
from lm_eval.api.model import LM
from lm_eval.judge import JudgeError, JudgeRequest, OpenAICompatibleJudge


REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_BASE_URL = "https://openrouter.ai/api/v1"
DEFAULT_JUDGE_MODEL = "nvidia/nemotron-3.5-super-vl:free"
PLACEHOLDER_PREFIXES = ("your_", "sk-xxx", "replace_", "changeme")


def _load_dotenv(path: Path) -> dict[str, str]:
    """Minimal .env loader (no extra dependency). Does not override existing env."""
    values: dict[str, str] = {}
    if not path.exists():
        return values
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key:
            values[key] = value
            os.environ.setdefault(key, value)
    return values


def _resolve_openrouter_config() -> dict[str, str]:
    _load_dotenv(REPO_ROOT / ".env")
    api_key = (os.getenv("OPENAI_API_KEY") or "").strip()
    base_url = (os.getenv("OPENAI_BASE_URL") or DEFAULT_BASE_URL).strip().rstrip("/")
    model = (os.getenv("OPENROUTER_JUDGE_MODEL") or DEFAULT_JUDGE_MODEL).strip()
    return {"api_key": api_key, "base_url": base_url, "model": model}


def _skip_reason(cfg: dict[str, str]) -> str | None:
    key = cfg["api_key"]
    if not key:
        return "OPENAI_API_KEY not set (and .env missing/empty); skipping real OpenRouter test"
    lowered = key.lower()
    if any(lowered.startswith(p) for p in PLACEHOLDER_PREFIXES):
        return "OPENAI_API_KEY looks like a placeholder; skipping real OpenRouter test"
    if os.getenv("SKIP_OPENROUTER_TESTS", "").strip().lower() in {"1", "true", "yes"}:
        return "SKIP_OPENROUTER_TESTS is set; skipping real OpenRouter test"
    return None


def _skip_on_transient_openrouter_error(exc: JudgeError) -> None:
    msg = str(exc).lower()
    transient_markers = (
        "http 429",
        "http 500",
        "http 502",
        "http 503",
        "http 504",
        "rate-limited",
        "rate limit",
        "temporarily",
        "timeout",
        "timed out",
        "connection failed",
    )
    if any(marker in msg for marker in transient_markers):
        pytest.skip(f"OpenRouter transient/unavailable: {exc}")
    raise exc


class FixedMathLM(LM):
    @classmethod
    def create_from_arg_string(cls, arg_string, additional_config=None):
        return cls()

    def loglikelihood(self, requests, disable_tqdm: bool = False):
        return [(-0.0, False) for _ in requests]

    def loglikelihood_rolling(self, requests, disable_tqdm: bool = False):
        return [-0.0 for _ in requests]

    def generate_until(self, requests, disable_tqdm: bool = False):
        outputs = []
        for req in requests:
            prompt = req.arguments[0]
            if "17 * 23" in prompt:
                outputs.append("FINAL: 391")
            elif "144 / 12" in prompt:
                outputs.append("FINAL: 12")
            else:
                outputs.append("FINAL: unknown")
        return outputs



@pytest.fixture(scope="module")
def openrouter_judge():
    cfg = _resolve_openrouter_config()
    reason = _skip_reason(cfg)
    if reason:
        pytest.skip(reason)
    return OpenAICompatibleJudge(
        model=cfg["model"],
        base_url=cfg["base_url"],
        api_key=cfg["api_key"],
        timeout=120.0,
        threshold=0.7,
    )


@pytest.mark.network
@pytest.mark.openrouter
def test_openrouter_judge_scores_real_api(openrouter_judge):
    """Real cloud boundary: OpenAICompatibleJudge talks to OpenRouter and returns a valid score."""
    request = JudgeRequest(
        question="What is 17 * 23? Reply with the number.",
        model_answer="FINAL: 391",
        reference="391",
        rubric="Score 1.0 if the answer is mathematically correct, else 0.0.",
    )
    try:
        result = openrouter_judge.judge(request)
    except JudgeError as exc:
        _skip_on_transient_openrouter_error(exc)

    assert 0.0 <= float(result.score) <= 1.0
    assert isinstance(result.comment, str)
    # For an obviously correct answer the judge should give a high score.
    assert float(result.score) >= 0.7
    payload = result.to_dict()
    assert payload["passed"] is True
    assert payload["threshold"] == 0.7
    assert "model" in (payload.get("meta") or {})


@pytest.mark.network
@pytest.mark.openrouter
def test_openrouter_judge_integrates_with_simple_evaluate_trace(tmp_path, openrouter_judge):
    """Real cloud judge + local evaluated model: exercises evaluator judge/trace path end-to-end."""
    trace_path = tmp_path / "openrouter_trace.jsonl"
    try:
        res = simple_evaluate(
            model=FixedMathLM(),
            tasks=["agent_math"],
            limit=1,
            bootstrap_iters=0,
            log_samples=False,
            agent_trace_output=str(trace_path),
            judge=openrouter_judge,
            judge_threshold=0.7,
        )
    except JudgeError as exc:
        _skip_on_transient_openrouter_error(exc)

    metrics = res["results"]["agent_math"]
    assert metrics["exact_match,none"] == 1.0
    assert "judge_score,none" in metrics
    assert 0.0 <= float(metrics["judge_score,none"]) <= 1.0

    rows = [json.loads(line) for line in trace_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    assert len(rows) == 1
    row = rows[0]
    assert row["schema_version"] == 2
    assert row["task_name"] == "agent_math"
    assert row["task_score"] == 1.0
    assert row["score"] == 1.0
    assert isinstance(row["judge"], dict)
    assert 0.0 <= float(row["judge"]["score"]) <= 1.0
    assert row["judge"]["threshold"] == 0.7
    assert isinstance(row["judge"]["comment"], str)
