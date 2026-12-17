"""LLM-as-Judge package for Phase 3 agent evaluation scaffolding.

This package is intentionally standalone: importing it does not change the
evaluation flow. Evaluator integration is handled separately in 14.4.
"""

from __future__ import annotations

from .base import Judge, JudgeRequest, JudgeResult
from .mock import MockJudge
from .openai_compatible import JudgeError, OpenAICompatibleJudge

__all__ = [
    "Judge",
    "JudgeRequest",
    "JudgeResult",
    "JudgeError",
    "MockJudge",
    "OpenAICompatibleJudge",
]
