from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from typing import Any

from .base import Judge, JudgeRequest, JudgeResult

DEFAULT_BASE_URL = "https://api.openai.com/v1"


class JudgeError(RuntimeError):
    """Raised when a judge request fails or returns an unusable response."""


def _extract_json_object(content: str) -> dict[str, Any]:
    text = (content or "").strip()
    if text.startswith("```"):
        lines = text.splitlines()
        if lines and lines[0].strip().startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        text = "\n".join(lines).strip()

    if not text.startswith("{"):
        start, end = text.find("{"), text.rfind("}")
        if start >= 0 and end > start:
            text = text[start : end + 1]

    try:
        obj = json.loads(text)
    except json.JSONDecodeError as exc:
        raise JudgeError("judge response is not valid JSON") from exc
    if not isinstance(obj, dict):
        raise JudgeError("judge response must be a JSON object")
    return obj


def build_prompt(request: JudgeRequest) -> str:
    parts = [
        "You are an evaluation judge. Score the model answer against the question.",
        "Return ONLY a JSON object with this shape:",
        '{"score": 0.0, "comment": "short explanation"}',
        "score must be a float between 0 and 1.",
        "",
        f"Question:\n{request.question}",
        f"Model answer:\n{request.model_answer}",
    ]
    if request.reference is not None:
        parts.append(f"Reference answer:\n{request.reference}")
    if request.trace:
        trace_text = json.dumps(request.trace, ensure_ascii=False, indent=2)
        if len(trace_text) > 12000:
            trace_text = trace_text[:12000] + "\n... [trace truncated]"
        parts.append(f"Agent trace:\n{trace_text}")
    if request.rubric:
        parts.append(f"Rubric:\n{request.rubric}")
    return "\n\n".join(parts)


class OpenAICompatibleJudge(Judge):
    """OpenAI-compatible Chat Completions judge using only the stdlib.

    Phase 3 note: this class does not alter evaluator behavior. It is a
    standalone client that can be used by demos/tests and later wired into the
    evaluation flow in 14.4.
    """

    name = "openai_compatible"

    def __init__(
        self,
        model: str,
        base_url: str | None = None,
        api_key: str | None = None,
        timeout: float = 30.0,
        threshold: float | None = None,
    ) -> None:
        if not model:
            raise JudgeError("model must be provided")
        self.model = model
        self.base_url = (base_url or os.getenv("OPENAI_BASE_URL") or DEFAULT_BASE_URL).rstrip("/")
        self.api_key = api_key or os.getenv("OPENAI_API_KEY")
        if not self.api_key:
            raise JudgeError("api_key must be provided directly or via OPENAI_API_KEY")
        self.timeout = float(timeout)
        if self.timeout <= 0:
            raise JudgeError("timeout must be positive")
        self.threshold = None if threshold is None else float(threshold)
        if self.threshold is not None and not 0.0 <= self.threshold <= 1.0:
            raise JudgeError("threshold must be in [0, 1]")

    @property
    def endpoint(self) -> str:
        if self.base_url.endswith("/chat/completions"):
            return self.base_url
        return self.base_url + "/chat/completions"

    def judge(self, request: JudgeRequest) -> JudgeResult:
        payload = {
            "model": self.model,
            "messages": [{"role": "user", "content": build_prompt(request)}],
            "temperature": 0,
        }
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        http_request = urllib.request.Request(
            self.endpoint,
            data=data,
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self.api_key}",
            },
            method="POST",
        )

        try:
            with urllib.request.urlopen(http_request, timeout=self.timeout) as response:
                body = response.read().decode("utf-8")
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")[:500]
            raise JudgeError(f"judge API returned HTTP {exc.code}: {detail}") from exc
        except urllib.error.URLError as exc:
            raise JudgeError(f"judge API connection failed: {exc.reason}") from exc
        except TimeoutError as exc:
            raise JudgeError("judge API request timed out") from exc

        try:
            response_obj = json.loads(body)
        except json.JSONDecodeError as exc:
            raise JudgeError("judge API response is not valid JSON") from exc

        try:
            content = response_obj["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise JudgeError("judge API response did not contain chat content") from exc

        parsed = _extract_json_object(str(content))
        if "score" not in parsed:
            raise JudgeError("judge response is missing 'score'")

        try:
            return JudgeResult(
                score=parsed["score"],
                comment=str(parsed.get("comment", "")),
                threshold=self.threshold,
                raw_response=str(content),
                meta={
                    "model": self.model,
                    "response_model": response_obj.get("model"),
                    "usage": response_obj.get("usage"),
                },
            )
        except (TypeError, ValueError) as exc:
            raise JudgeError(str(exc)) from exc
