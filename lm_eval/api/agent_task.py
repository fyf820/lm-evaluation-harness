from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass
from typing import Any

from lm_eval.api.instance import Instance
from lm_eval.api.task import ConfigurableTask, Task


@dataclass
class AgentStep:
    """A single structured step in an agent trajectory."""

    step: int
    state: str
    thought: str = ""
    tool_call: dict[str, Any] | None = None
    observation: str | None = None
    final: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class AgentTaskMixin:
    """Mixin with agent-trajectory helpers for Task/ConfigurableTask subclasses.

    Use with a concrete task base:
    - AgentTask (programmatic, Task-based)
    - ConfigurableAgentTask (YAML/config-based, ConfigurableTask-based)
    """

    OUTPUT_TYPE = "generate_until"
    DEFAULT_MAX_STEPS = 6
    STOP_KEYWORDS = ("FINAL:", "final_answer")

    def _init_agent_state(self, raw_metadata: dict[str, Any] | None = None) -> None:
        metadata = raw_metadata
        if metadata is None:
            cfg = getattr(self, "config", None)
            metadata = getattr(cfg, "metadata", None)
        if metadata is None:
            cfg2 = getattr(self, "_config", None)
            metadata = getattr(cfg2, "metadata", None)
        if metadata is None:
            metadata = {}
        if not isinstance(metadata, dict):
            try:
                metadata = dict(metadata)
            except Exception:
                metadata = {}
        self.max_steps = int(metadata.get("max_steps", self.DEFAULT_MAX_STEPS))
        self.tool_names = list(metadata.get("tool_names", []) or [])
        stop_keywords = metadata.get("stop_keywords", self.STOP_KEYWORDS)
        if isinstance(stop_keywords, str):
            stop_keywords = [stop_keywords]
        self.stop_keywords = tuple(str(x) for x in (stop_keywords or self.STOP_KEYWORDS))

    def init_trace(self, doc: dict[str, Any]) -> list[dict[str, Any]]:
        """Initialize a trajectory for a document."""
        return [
            AgentStep(
                step=0,
                state="pending",
                thought="Task received.",
                tool_call=None,
                observation=None,
                final=None,
            ).to_dict()
        ]

    def get_tool_names(self) -> list[str]:
        return list(self.tool_names)

    @staticmethod
    def build_memory_context(
        hits: list[dict[str, Any]],
        *,
        max_chars: int = 2000,
    ) -> str:
        """Build a Few-shot style memory context string from retrieval hits.

        Each hit is expected to carry ``memory`` (the recalled text) and optional
        ``metadata``. Output is truncated to ``max_chars`` to bound prompt length.
        Returns an empty string when there are no hits.
        """
        if not hits:
            return ""
        blocks: list[str] = []
        total = 0
        for i, hit in enumerate(hits, start=1):
            memory_text = str(hit.get("memory", hit.get("content", "")) or "").strip()
            if not memory_text:
                continue
            meta = hit.get("metadata") or {}
            src = ", ".join(
                f"{k}={v}"
                for k, v in meta.items()
                if k in {"task_name", "model_name", "run_id", "doc_id"} and v is not None
            )
            block = f"[Memory {i}]" + (f" ({src})" if src else "") + f": {memory_text}"
            # "\n".join(blocks) inserts one separator between blocks, so
            # account for 1 extra char per block after the first.
            sep_overhead = 1 if blocks else 0
            if total + len(block) + sep_overhead > max_chars:
                break
            blocks.append(block)
            total += len(block) + sep_overhead
        return "\n".join(blocks)

    def render_prompt(
        self,
        doc: dict[str, Any],
        trace: list[dict[str, Any]] | None = None,
        memory_context: str | None = None,
    ) -> str:
        """Render the model prompt from task input and current trace.

        When ``memory_context`` is provided (Phase 4 memory injection), it is
        inserted as a Few-shot block before ``Task:``. Default ``None`` keeps the
        Phase 3 behavior unchanged.
        """
        trace = trace or self.init_trace(doc)
        question = self.doc_to_text(doc)
        trace_text = json.dumps(trace, ensure_ascii=False, indent=2)
        tools = ", ".join(self.get_tool_names()) or "(none)"
        memory_block = ""
        if memory_context:
            memory_block = (
                "Relevant memories from previous runs:\n"
                f"{memory_context}\n\n"
            )
        return (
            "You are an agent solving a task step by step.\n"
            f"Available tools: {tools}\n"
            "Reply with either:\n"
            '- a JSON object like {"thought": "...", "tool_call": {"name": "tool", "input": ...}}\n'
            "- or a final answer prefixed with FINAL: <answer>\n\n"
            f"{memory_block}"
            f"Task:\n{question}\n\n"
            f"Current trace:\n{trace_text}\n\n"
            "Next action:"
        )

    def parse_model_output(self, text: str) -> dict[str, Any]:
        """Parse model output into a structured action/final payload."""
        raw = (text or "").strip()
        if not raw:
            return {"thought": "", "tool_call": None, "final": ""}

        json_candidate = raw
        fenced = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", raw, flags=re.DOTALL | re.IGNORECASE)
        if fenced:
            json_candidate = fenced.group(1)
        if json_candidate.startswith("{") and json_candidate.endswith("}"):
            try:
                data = json.loads(json_candidate)
                if isinstance(data, dict):
                    return {
                        "thought": str(data.get("thought", "") or ""),
                        "tool_call": data.get("tool_call") if isinstance(data.get("tool_call"), dict) else None,
                        "final": str(data.get("final", "") or "") if data.get("final") is not None else None,
                    }
            except json.JSONDecodeError:
                pass

        m = re.search(r"(?:^|\n)\s*FINAL\s*:\s*(.+)$", raw, flags=re.IGNORECASE | re.DOTALL)
        if m:
            return {"thought": raw, "tool_call": None, "final": m.group(1).strip()}

        return {"thought": raw, "tool_call": None, "final": raw.splitlines()[-1].strip()}

    def is_finished(self, trace: list[dict[str, Any]]) -> bool:
        if not trace:
            return False
        last = trace[-1]
        if last.get("state") in {"finished", "error"}:
            return True
        if last.get("final"):
            return True
        # Count model outputs (one per step_once). Fallback supports manual traces in tests.
        model_steps = sum(
            1
            for s in trace
            if s.get("state") in {"calling", "finished"} and ("raw_output" in s or s.get("tool_call") is not None or s.get("final") is not None)
        )
        if model_steps == 0:
            model_steps = max(0, len(trace) - 1)
        return model_steps > int(self.max_steps)

    def step_once(
        self,
        doc: dict[str, Any],
        trace: list[dict[str, Any]],
        model_output: str,
        tools: dict[str, Any] | None = None,
    ) -> list[dict[str, Any]]:
        """Apply one model output to the trace.

        If a tool_call is present and a matching tool is provided, the tool is executed
        and an observation step is appended. This keeps Phase 2 usable for offline
        single-step/controlled multi-step simulations without changing harness scheduling.
        """
        next_step = len(trace)
        parsed = self.parse_model_output(model_output)
        raw = model_output or ""

        if parsed.get("tool_call"):
            tool_call = parsed.get("tool_call") or {}
            trace.append(
                AgentStep(
                    step=next_step,
                    state="calling",
                    thought=str(parsed.get("thought", "")),
                    tool_call=tool_call,
                    observation=None,
                    final=None,
                ).to_dict() | {"raw_output": raw}
            )

            observation = None
            obs_state = "observing"
            if isinstance(tool_call, dict) and tools is not None:
                tool_name = str(tool_call.get("name", ""))
                tool = tools.get(tool_name)
                if tool is None:
                    observation = json.dumps({"ok": False, "error": f"unknown tool: {tool_name}"}, ensure_ascii=False)
                else:
                    tool_input = tool_call.get("input", tool_call.get("arguments", ""))
                    try:
                        result = tool.run(tool_input) if hasattr(tool, "run") else tool(tool_input)
                        if hasattr(result, "to_dict"):
                            observation = json.dumps(result.to_dict(), ensure_ascii=False)
                        elif isinstance(result, (dict, list, str, int, float, bool)) or result is None:
                            observation = json.dumps(result, ensure_ascii=False)
                        else:
                            observation = str(result)
                    except Exception as e:
                        observation = json.dumps({"ok": False, "error": f"tool execution failed: {e}"}, ensure_ascii=False)
            elif parsed.get("observation"):
                observation = str(parsed.get("observation"))

            if observation is None:
                observation = "Tool call recorded; execution handled by runner/subclass."

            trace.append(
                AgentStep(
                    step=next_step + 1,
                    state=obs_state,
                    thought="Tool result recorded." if tools is not None else "Tool call recorded; execution handled by runner/subclass.",
                    tool_call=None,
                    observation=observation,
                    final=None,
                ).to_dict()
            )
            return trace

        final = parsed.get("final")
        trace.append(
            AgentStep(
                step=next_step,
                state="finished",
                thought=str(parsed.get("thought", "")),
                tool_call=None,
                observation=None,
                final="" if final is None else str(final),
            ).to_dict() | {"raw_output": raw}
        )
        return trace

    def construct_requests(self, doc, ctx, **kwargs):
        """Create a single generate_until request."""
        metadata = kwargs.get("metadata")
        if metadata is None:
            task_name = getattr(getattr(self, "config", None), "task", None) or getattr(self, "task_name", "agent_task")
            doc_id = kwargs.get("doc_id", 0)
            try:
                doc_id = int(doc_id)
            except Exception:
                doc_id = 0
            repeats = getattr(getattr(self, "config", None), "repeats", 1) or 1
            metadata = (task_name, doc_id, int(repeats))

        if not (isinstance(metadata, (tuple, list)) and len(metadata) == 3):
            raise ValueError("metadata must be a tuple/list of (task_name, doc_id, repeats)")

        task_name, doc_id, repeats = metadata
        repeats = 1 if repeats is None else int(repeats)
        metadata = (task_name, doc_id, repeats)

        cfg = getattr(self, "config", None)
        gen_kwargs = dict(getattr(cfg, "generation_kwargs", None) or {})
        gen_kwargs.setdefault("until", ["\nTask:", "\n\nTask:"])
        gen_kwargs.setdefault("do_sample", False)
        gen_kwargs.setdefault("max_gen_toks", 256)

        return Instance(
            request_type="generate_until",
            doc=doc,
            arguments=(ctx, gen_kwargs),
            idx=0,
            metadata=metadata,
        )

    def process_results(self, doc, results):
        """Default numeric-only scoring for agent tasks."""
        prediction = (results[0] if results else "") or ""
        target = self.doc_to_target(doc)
        score = self.score_prediction(prediction, target, doc)
        return {
            "exact_match": float(score),
        }

    def aggregation(self):
        from lm_eval.api.metrics import mean
        return {
            "exact_match": mean,
            "judge_score": mean,
            "memory_hit_rate": mean,
            "memory_write_count": mean,
        }

    def higher_is_better(self):
        return {
            "exact_match": True,
            "judge_score": True,
            "memory_hit_rate": True,
            "memory_write_count": True,
        }

    @staticmethod
    def normalize_answer(text: str) -> str:
        text = (text or "").strip().lower()
        text = re.sub(r"\s+", " ", text)
        text = re.sub(r"[^0-9a-z\.\-\+\/= ]", "", text)
        return text.strip()

    def score_prediction(self, prediction: str, target: str, doc: dict[str, Any] | None = None) -> int:
        pred = self.normalize_answer(self.extract_final_answer(prediction))
        gold = self.normalize_answer(str(target))
        return int(pred == gold and gold != "")

    @staticmethod
    def extract_final_answer(text: str) -> str:
        raw = (text or "").strip()
        m = re.search(r"(?:^|\n)\s*FINAL\s*:\s*(.+)$", raw, flags=re.IGNORECASE | re.DOTALL)
        if m:
            return m.group(1).strip()
        lines = [ln.strip() for ln in raw.splitlines() if ln.strip()]
        return lines[-1] if lines else ""


class AgentTask(AgentTaskMixin, Task):
    """Programmatic agent task base (Task-based)."""

    def __init__(self, data_dir=None, cache_dir=None, download_mode=None, config=None):
        raw_metadata = (config or {}).get("metadata") if isinstance(config, dict) else None
        super().__init__(data_dir=data_dir, cache_dir=cache_dir, download_mode=download_mode, config=config)
        self._init_agent_state(raw_metadata=raw_metadata)


class ConfigurableAgentTask(AgentTaskMixin, ConfigurableTask):
    """Config/YAML-friendly agent task base (ConfigurableTask-based)."""

    def __init__(self, data_dir=None, cache_dir=None, download_mode=None, config=None, **kwargs):
        cfg = dict(config or {})
        raw_metadata = cfg.get("metadata") if isinstance(cfg.get("metadata"), dict) else None
        # 'class' is a YAML loading directive key used by the task loader/factory.
        cfg.pop("class", None)
        super().__init__(data_dir=data_dir, cache_dir=cache_dir, download_mode=download_mode, config=cfg)
        self._init_agent_state(raw_metadata=raw_metadata)
