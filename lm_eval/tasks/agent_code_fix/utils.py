from __future__ import annotations

import ast
import re

from lm_eval.api.agent_task import ConfigurableAgentTask
from lm_eval.tools.code_exec import CodeExecTool


class AgentCodeFixTask(ConfigurableAgentTask):
    """Offline code-fix task scored by executing the submitted Python code."""

    VERSION = 0
    DATASET_PATH = "json"
    DATASET_NAME = None

    def __init__(self, data_dir=None, cache_dir=None, download_mode=None, config=None, **kwargs):
        super().__init__(
            data_dir=data_dir,
            cache_dir=cache_dir,
            download_mode=download_mode,
            config=config,
            **kwargs,
        )
        metadata = getattr(self.config, "metadata", {}) or {}
        timeout = float(metadata.get("code_exec_timeout", 2.0))
        self._code_exec = CodeExecTool(timeout_seconds=timeout)

    def has_training_docs(self):
        return False

    def has_validation_docs(self):
        return True

    def has_test_docs(self):
        return False

    def validation_docs(self):
        return self.dataset["validation"]

    def doc_to_text(self, doc):
        return f"{doc['question']}\n\n```python\n{doc['buggy_code']}\n```"

    def doc_to_target(self, doc):
        return str(doc["expected_stdout"])

    def construct_requests(self, doc, ctx, **kwargs):
        memory_context = self._build_agent_memory_context(doc)
        prompt = self.render_prompt(
            doc, trace=self.init_trace(doc), memory_context=memory_context
        )
        prompt += (
            "\n\nReturn the corrected full Python script. "
            "Use this format exactly:\n"
            "FINAL:\n```python\n<fixed code>\n```"
        )
        return super().construct_requests(doc, prompt, **kwargs)

    def _build_agent_memory_context(self, doc: dict[str, Any]) -> str | None:
        """Retrieve memory and build a context string for prompt injection.

        Returns None when memory is disabled or not configured, keeping behavior
        identical to Phase 3.
        """
        store = getattr(self, "_memory_store", None)
        if not store or not getattr(self, "_memory_inject", False):
            return None
        query = self.doc_to_text(doc)
        top_k = int(getattr(self, "_memory_top_k", 3) or 3)
        max_chars = int(getattr(self, "_memory_max_chars", 2000) or 2000)
        metadata = getattr(self.config, "metadata", None) or {}
        filters = {
            k: metadata.get(k)
            for k in ("task_name", "model_name", "run_id", "doc_id", "memory_scope")
            if metadata.get(k) is not None
        }
        try:
            hits = store.search(query, top_k=top_k, filters=filters)
        except Exception:
            hits = []
        hit_count = len(hits) if hits else 0
        if not hasattr(self, "_memory_hit_counts"):
            self._memory_hit_counts = []
        self._memory_hit_counts.append(hit_count)
        return self.build_memory_context(hits, max_chars=max_chars)

    def score_prediction(self, prediction: str, target: str, doc=None) -> int:
        code = self._extract_python_code(prediction)
        if not code.strip():
            return 0

        # Basic syntax check before execution for cleaner failures.
        try:
            ast.parse(code)
        except SyntaxError:
            return 0

        result = self._code_exec.run({"code": code})
        if not result.ok:
            return 0

        stdout = ((result.output or {}).get("stdout") or "")
        return int(self._normalize_stdout(stdout) == self._normalize_stdout(target))

    @staticmethod
    def _normalize_stdout(text: str) -> str:
        text = (text or "").replace("\r\n", "\n").strip()
        lines = [ln.rstrip() for ln in text.split("\n")]
        return "\n".join(lines).strip()

    def _extract_python_code(self, text: str) -> str:
        raw = (text or "").strip()
        if not raw:
            return ""

        # Prefer fenced python block
        m = re.search(r"```python\s*(.*?)```", raw, flags=re.IGNORECASE | re.DOTALL)
        if m:
            return m.group(1).strip()

        # Any fenced block
        m = re.search(r"```\s*(.*?)```", raw, flags=re.DOTALL)
        if m:
            return m.group(1).strip()

        # After FINAL:
        final = self.extract_final_answer(raw)
        if final:
            # If FINAL itself contained code fences, strip them.
            m = re.search(r"```(?:python)?\s*(.*?)```", final, flags=re.IGNORECASE | re.DOTALL)
            if m:
                return m.group(1).strip()
            return final.strip()

        return raw
