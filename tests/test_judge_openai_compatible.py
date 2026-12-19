import io
import json
import urllib.error

import pytest

from lm_eval.judge import JudgeError, JudgeRequest, OpenAICompatibleJudge


class FakeResponse:
    def __init__(self, body: str) -> None:
        self._body = body.encode("utf-8")

    def read(self) -> bytes:
        return self._body

    def __enter__(self) -> "FakeResponse":
        return self

    def __exit__(self, *args: object) -> bool:
        return False


def _content_response(score: float, comment: str = "good") -> FakeResponse:
    content = json.dumps({"score": score, "comment": comment})
    return FakeResponse(json.dumps({"choices": [{"message": {"content": content}}]}))


def test_openai_compatible_builds_request_and_parses_result(monkeypatch):
    captured: dict[str, object] = {}

    def fake_urlopen(req, timeout=None):
        captured["req"] = req
        captured["timeout"] = timeout
        return _content_response(0.82)

    monkeypatch.setattr("lm_eval.judge.openai_compatible.urllib.request.urlopen", fake_urlopen)

    judge = OpenAICompatibleJudge(
        model="judge-model",
        base_url="https://example.test/v1",
        api_key="test-key",
        timeout=12,
        threshold=0.7,
    )
    result = judge.judge(
        JudgeRequest(
            question="1+1?",
            model_answer="2",
            reference="2",
            trace=[{"step": 0, "state": "finished"}],
            rubric="be strict",
        )
    )

    req = captured["req"]
    assert getattr(req, "full_url") == "https://example.test/v1/chat/completions"
    assert req.headers.get("Authorization") == "Bearer test-key"
    assert captured["timeout"] == 12

    payload = json.loads(req.data.decode("utf-8"))
    assert payload["model"] == "judge-model"
    assert payload["temperature"] == 0
    assert "1+1?" in payload["messages"][0]["content"]
    assert "Rubric" in payload["messages"][0]["content"]

    assert result.score == 0.82
    assert result.passed is True
    assert result.meta["model"] == "judge-model"


def test_openai_compatible_http_error(monkeypatch):
    def fake_urlopen(req, timeout=None):
        raise urllib.error.HTTPError(
            req.full_url,
            401,
            "Unauthorized",
            {},
            io.BytesIO(b'{"error": "bad key"}'),
        )

    monkeypatch.setattr("lm_eval.judge.openai_compatible.urllib.request.urlopen", fake_urlopen)
    judge = OpenAICompatibleJudge(model="judge-model", api_key="test-key")

    with pytest.raises(JudgeError, match="HTTP 401"):
        judge.judge(JudgeRequest(question="q", model_answer="a"))


def test_openai_compatible_bad_json_and_out_of_range(monkeypatch):
    monkeypatch.setattr(
        "lm_eval.judge.openai_compatible.urllib.request.urlopen",
        lambda req, timeout=None: FakeResponse("not json"),
    )
    judge = OpenAICompatibleJudge(model="judge-model", api_key="test-key")
    with pytest.raises(JudgeError, match="valid JSON"):
        judge.judge(JudgeRequest(question="q", model_answer="a"))

    monkeypatch.setattr(
        "lm_eval.judge.openai_compatible.urllib.request.urlopen",
        lambda req, timeout=None: _content_response(1.5),
    )
    with pytest.raises(JudgeError, match="\\[0, 1\\]"):
        judge.judge(JudgeRequest(question="q", model_answer="a"))


def test_openai_compatible_timeout(monkeypatch):
    def fake_urlopen(req, timeout=None):
        raise TimeoutError("timed out")

    monkeypatch.setattr(
        "lm_eval.judge.openai_compatible.urllib.request.urlopen", fake_urlopen
    )
    judge = OpenAICompatibleJudge(model="judge-model", api_key="test-key", timeout=0.1)
    with pytest.raises(JudgeError, match="timed out"):
        judge.judge(JudgeRequest(question="q", model_answer="a"))
