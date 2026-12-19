from __future__ import annotations

import json
from pathlib import Path

from lm_eval.api.agent_task import ConfigurableAgentTask
from lm_eval.tools.web_search import WebSearchTool


class AgentDocQATask(ConfigurableAgentTask):
    """Offline doc QA task using a local corpus and the web_search tool stub."""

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
        corpus_path = metadata.get(
            "search_corpus_path",
            "lm_eval/tasks/agent_doc_qa/data/corpus.jsonl",
        )
        self.top_k = int(metadata.get("top_k", 3))
        self._corpus = self._load_corpus(corpus_path)
        self._search = WebSearchTool(corpus=self._corpus)

    def _load_corpus(self, path_str: str):
        path = Path(path_str)
        if not path.exists():
            # Fallback: resolve relative to this task directory.
            candidate = Path(__file__).resolve().parent / "data" / Path(path_str).name
            if candidate.exists():
                path = candidate
        if not path.exists():
            raise FileNotFoundError(f"Search corpus not found: {path_str}")

        items = []
        with path.open("r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                items.append(json.loads(line))
        return items

    def has_training_docs(self):
        return False

    def has_validation_docs(self):
        return True

    def has_test_docs(self):
        return False

    def validation_docs(self):
        return self.dataset["validation"]

    def doc_to_text(self, doc):
        return doc["question"]

    def doc_to_target(self, doc):
        return str(doc["answer"])

    def _retrieve(self, doc):
        query = doc.get("query") or doc.get("question") or ""
        result = self._search.run({"query": query})
        if not result.ok:
            return []
        results = (result.output or {}).get("results", [])
        return results[: self.top_k]

    def construct_requests(self, doc, ctx, **kwargs):
        trace = self.init_trace(doc)
        memory_context = self._build_agent_memory_context(doc)
        retrieved = self._retrieve(doc)
        evidence_lines = []
        for i, item in enumerate(retrieved, start=1):
            title = item.get("title", "")
            snippet = item.get("snippet", "")
            url = item.get("url", "")
            evidence_lines.append(f"[{i}] {title}: {snippet} ({url})")
        evidence = "\n".join(evidence_lines) if evidence_lines else "(no results)"

        memory_block = ""
        if memory_context:
            memory_block = (
                "Relevant memories from previous runs:\n"
                f"{memory_context}\n\n"
            )
        prompt = (
            "You are an agent solving a question-answering task using a local document search tool.\n"
            f"Available tools: {', '.join(self.get_tool_names()) or '(none)'}\n"
            "Use the retrieved evidence to answer the question.\n"
            "Reply with the final answer only in this format: FINAL: <answer>\n\n"
            f"{memory_block}"
            f"Question:\n{doc['question']}\n\n"
            f"Retrieved evidence:\n{evidence}\n\n"
            f"Current trace:\n{json.dumps(trace, ensure_ascii=False)}\n\n"
            "Next action:"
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
