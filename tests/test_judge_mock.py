import pytest

from lm_eval.judge import JudgeRequest, MockJudge


def _request() -> JudgeRequest:
    return JudgeRequest(question="1+1?", model_answer="2")


def test_mock_judge_returns_stable_result():
    judge = MockJudge(score=0.8, comment="ok", meta={"source": "mock"})
    result = judge.judge(_request())

    assert result.score == 0.8
    assert result.comment == "ok"
    assert result.meta == {"source": "mock"}
    assert result.passed is None


def test_mock_judge_threshold_boundary_and_score_sequence():
    judge = MockJudge(score=[0.69, 0.7], threshold=0.7)

    first = judge.judge(_request())
    second = judge.judge(_request())
    third = judge.judge(_request())

    assert first.score == 0.69
    assert first.passed is False
    assert second.score == 0.7
    assert second.passed is True
    assert third.score == 0.69


def test_mock_judge_rejects_invalid_score_and_threshold():
    with pytest.raises(ValueError, match="\\[0, 1\\]"):
        MockJudge(score=1.2)
    with pytest.raises(ValueError, match="threshold"):
        MockJudge(threshold=-0.1)
