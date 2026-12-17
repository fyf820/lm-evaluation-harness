from __future__ import annotations

import re

from lm_eval.api.agent_task import ConfigurableAgentTask


class AgentMathTask(ConfigurableAgentTask):
    """Small offline-friendly agent math task.

    The dataset is local JSONL (no network). The model is expected to answer with
    `FINAL: <number>`. The task also exposes calculator-friendly questions.
    """

    VERSION = 0
    DATASET_PATH = "json"
    DATASET_NAME = None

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

    def construct_requests(self, doc, ctx, **kwargs):
        # Ensure the prompt contains explicit instructions for the agent format.
        prompt = self.render_prompt(doc, trace=self.init_trace(doc))
        return super().construct_requests(doc, prompt, **kwargs)

    def score_prediction(self, prediction: str, target: str, doc=None) -> int:
        pred = self.extract_final_answer(prediction)
        pred_n = self._normalize_number(pred)
        gold_n = self._normalize_number(str(target))
        if pred_n is not None and gold_n is not None:
            return int(pred_n == gold_n)
        return super().score_prediction(prediction, target, doc)

    @staticmethod
    def _normalize_number(text: str):
        t = (text or "").strip().replace(",", "")
        m = re.fullmatch(r"[+-]?\d+(?:\.\d+)?", t)
        if not m:
            # try to pull a trailing number
            m2 = re.search(r"([+-]?\d+(?:\.\d+)?)", t)
            if not m2:
                return None
            t = m2.group(1)
        try:
            if "." in t:
                return float(t)
        except ValueError:
            return None
        try:
            return int(t)
        except ValueError:
            return None
