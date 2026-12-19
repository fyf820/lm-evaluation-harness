from __future__ import annotations

import os
import subprocess
import sys
import tempfile
from typing import Any

from .base import Tool, ToolError, ToolResult


class CodeExecTool(Tool):
    """Restricted Python code runner for trusted/local eval fixtures.

    Security boundary: this is NOT a strong sandbox. It provides only basic
    guardrails: execution in a separate process with ``python -I``, a timeout,
    a temporary working directory, truncated output capture, and a small
    denylist of dangerous tokens. It does NOT provide system-call isolation,
    network/filesystem restrictions, resource quotas, or reliable protection
    against denylist bypasses.

    Use only with trusted offline evaluation fixtures. Never execute untrusted
    or user-submitted code with this tool. Container/process-level isolation
    is out of scope for the Phase 2 scaffold.
    """

    name = "code_exec"
    description = "Execute small Python snippets in a subprocess with timeout."

    def __init__(self, timeout_seconds: float = 5.0, max_output_chars: int = 4000):
        self.timeout_seconds = float(timeout_seconds)
        self.max_output_chars = int(max_output_chars)

    def run(self, input_data: Any) -> ToolResult:
        try:
            code = self._coerce_code(input_data)
        except ToolError as e:
            return ToolResult(ok=False, output=None, error=str(e))

        with tempfile.TemporaryDirectory(prefix="lm_eval_codeexec_") as tmpdir:
            script_path = os.path.join(tmpdir, "snippet.py")
            with open(script_path, "w", encoding="utf-8") as f:
                f.write(code)

            try:
                proc = subprocess.run(
                    [sys.executable, "-I", script_path],
                    cwd=tmpdir,
                    capture_output=True,
                    text=True,
                    timeout=self.timeout_seconds,
                    env={"PYTHONIOENCODING": "utf-8"},
                )
            except subprocess.TimeoutExpired as e:
                stdout = (e.stdout or "") if isinstance(e.stdout, str) else ""
                stderr = (e.stderr or "") if isinstance(e.stderr, str) else ""
                return ToolResult(
                    ok=False,
                    output={
                        "stdout": self._truncate(stdout),
                        "stderr": self._truncate(stderr),
                        "exit_code": None,
                        "timed_out": True,
                    },
                    error=f"timeout after {self.timeout_seconds}s",
                    meta={"cwd": tmpdir},
                )

        stdout = self._truncate(proc.stdout or "")
        stderr = self._truncate(proc.stderr or "")
        result = {
            "stdout": stdout,
            "stderr": stderr,
            "exit_code": proc.returncode,
            "timed_out": False,
        }
        ok = proc.returncode == 0
        return ToolResult(
            ok=ok,
            output=result,
            error=None if ok else f"process exited with code {proc.returncode}",
            meta={"cwd": tmpdir},
        )

    def _coerce_code(self, input_data: Any) -> str:
        if isinstance(input_data, str):
            code = input_data
        elif isinstance(input_data, dict) and "code" in input_data:
            code = str(input_data["code"])
        else:
            raise ToolError("code_exec input must be a string or {'code': ...}")
        if not code.strip():
            raise ToolError("code is empty")
        # Minimal denylist only. This is not a sandbox and is bypassable;
        # see the class docstring for the explicit security boundary.
        banned = [
            "os.system(",
            "subprocess.",
            "subprocess ",
            "import subprocess",
            "shutil.rmtree(",
            "open('/",
            'open("C:',
            "__import__",
        ]
        lowered = code.lower()
        for token in banned:
            if token.lower() in lowered:
                raise ToolError(f"blocked token in code: {token}")
        return code

    def _truncate(self, text: str) -> str:
        if len(text) <= self.max_output_chars:
            return text
        return text[: self.max_output_chars] + "\n...[truncated]..."
