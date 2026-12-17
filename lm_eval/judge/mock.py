from __future__ import annotations

from typing import Any, Iterable

from .base import Judge, JudgeRequest, JudgeResult


def _checked_score(value: float) -> float:
    score = float(value)
    if not 0.0 <= score <= 1.0:
        raise ValueError(f"judge score must be in [0, 1], got {score}")
    return score


class MockJudge(Judge):
    """Deterministic offline judge for tests and demos.

    ``score`` may be a single float or a list/tuple of floats. When a sequence
    is supplied, scores are returned in order and then cycle, which is useful
    for threshold-boundary tests.
    """

    name = "mock"

    def __init__(
        self,
        score: float | Iterable[float] = 0.8,
        comment: str = "mock judge result",
        threshold: float | None = None,
        meta: dict[str, Any] | None = None,
    ) -> None:
        if isinstance(score, (list, tuple)):
            scores = [_checked_score(s) for s in score]
            if not scores:
                raise ValueError("score sequence must not be empty")
            self._scores: list[float] | None = scores
            self.score = scores[0]
        else:
            self._scores = None
            self.score = _checked_score(score)

        self.comment = comment
        self.threshold = None if threshold is None else float(threshold)
        if self.threshold is not None and not 0.0 <= self.threshold <= 1.0:
            raise ValueError(f"judge threshold must be in [0, 1], got {self.threshold}")
        self.meta = dict(meta or {})
        self._index = 0

    def _next_score(self) -> float:
        if self._scores is None:
            return self.score
        value = self._scores[self._index % len(self._scores)]
        self._index += 1
        return value

    def judge(self, request: JudgeRequest) -> JudgeResult:
        return JudgeResult(
            score=self._next_score(),
            comment=self.comment,
            threshold=self.threshold,
            meta=dict(self.meta),
            raw_response=None,
        )
