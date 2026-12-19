from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class ShortTermMemory:
    """Simple sliding-window memory for agent traces.

    Keeps the most recent N steps and can compress older steps into a short summary.
    """

    window_size: int = 6
    _steps: list[dict[str, Any]] = field(default_factory=list)

    def add(self, step: dict[str, Any]) -> None:
        self._steps.append(dict(step))

    def clear(self) -> None:
        self._steps.clear()

    def all_steps(self) -> list[dict[str, Any]]:
        return list(self._steps)

    def get_context(self, last_n: int | None = None) -> list[dict[str, Any]]:
        n = self.window_size if last_n is None else last_n
        if n <= 0:
            return []
        return [dict(s) for s in self._steps[-n:]]

    def summarize_old_steps(self, keep_last: int | None = None) -> str:
        keep = self.window_size if keep_last is None else keep_last
        if keep < 0:
            keep = 0
        old = self._steps[:-keep] if keep else list(self._steps)
        if not old:
            return "No earlier steps summarized."

        tool_names: list[str] = []
        states: list[str] = []
        for s in old:
            state = str(s.get("state", ""))
            if state:
                states.append(state)
            tc = s.get("tool_call")
            if isinstance(tc, dict):
                name = tc.get("name")
                if isinstance(name, str) and name:
                    tool_names.append(name)

        tool_text = ", ".join(sorted(set(tool_names))) if tool_names else "none"
        state_text = ", ".join(states[:6])
        if len(states) > 6:
            state_text += ", ..."
        return (
            f"Summary of {len(old)} earlier steps: states=[{state_text}]; "
            f"tools_used=[{tool_text}]."
        )
