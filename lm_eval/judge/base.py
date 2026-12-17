from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class JudgeRequest:
    question: str
    model_answer: str
    reference: str | None = None
    trace: list[dict[str, Any]] | None = None
    rubric: str | None = None


@dataclass
class JudgeResult:
    score: float
    comment: str = ""
    passed: bool | None = None
    threshold: float | None = None
    raw_response: str | None = None
    meta: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        self.score = float(self.score)
        if not 0.0 <= self.score <= 1.0:
            raise ValueError(f"judge score must be in [0, 1], got {self.score}")
        if self.threshold is not None:
            self.threshold = float(self.threshold)
            if self.passed is None:
                self.passed = self.score >= self.threshold

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class Judge(ABC):
    """Common interface for LLM-as-Judge implementations.

    Phase 3 note: this is a package-level interface only. It does not modify
    the evaluator flow; integration is handled separately in 14.4.
    """

    name: str = "judge"

    @abstractmethod
    def judge(self, request: JudgeRequest) -> JudgeResult:
        raise NotImplementedError

    def threshold_pass(self, score: float, threshold: float) -> bool:
        return float(score) >= float(threshold)
