from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


class ToolError(ValueError):
    """Raised when a tool input is invalid or execution is unsafe."""


@dataclass
class ToolResult:
    ok: bool
    output: Any = None
    error: str | None = None
    meta: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "output": self.output,
            "error": self.error,
            "meta": dict(self.meta),
        }


class Tool:
    name: str = "tool"
    description: str = ""

    def run(self, input_data: Any) -> ToolResult:  # pragma: no cover - interface
        raise NotImplementedError

    def __call__(self, input_data: Any) -> ToolResult:
        return self.run(input_data)
