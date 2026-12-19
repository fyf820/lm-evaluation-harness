"""
本地单轮评测演示脚本（绕过需联网下载的 gpt2 / hellaswag）。

目的：验证 lm-evaluation-harness 原版评测流程端到端可跑通：
    Task(下载/构建文档) -> construct_requests(产出 loglikelihood 请求)
    -> LM.loglikelihood(推理/打分) -> process_results(每条文档打分)
    -> aggregation(汇总指标) -> simple_evaluate 输出报表。

不依赖 HuggingFace Hub、不依赖外网，可在完全离线环境运行。
"""

from __future__ import annotations

from typing import Any

from lm_eval.api.model import LM


def mean(x):
    return sum(x) / len(x) if x else 0.0
from lm_eval.api.task import Task
from lm_eval.api.instance import Instance
from lm_eval import evaluator


class DummyLM(LM):
    """完全本地的伪语言模型，不加载任何权重。

    loglikelihood 按 continuation 长度返回确定性分数（越短分越高），
    使得 process_results 能得出可聚合的 acc 指标，仅用于打通流程。
    """

    def __init__(self) -> None:
        super().__init__()
        self._device = "cpu"

    def loglikelihood(self, requests: list[Instance]) -> list[tuple[float, bool]]:
        results: list[tuple[float, bool]] = []
        for req in requests:
            context, continuation = req.args
            # 确定性打分：continuation 越短得分越高（负长度）
            logprob = -float(len(continuation))
            is_greedy = True
            results.append((logprob, is_greedy))
        return results

    def loglikelihood_rolling(self, requests: list[Instance]) -> list[float]:
        return [float(-len(req.args[0])) for req in requests]

    def generate_until(self, requests: list[Instance]) -> list[str]:
        return ["dummy_generation"] * len(requests)


class LocalHelloTask(Task):
    """本地多选题风格任务，模拟 hellaswag 这类 single-turn 评测。"""

    VERSION = 1
    OUTPUT_TYPE = "loglikelihood"

    def __init__(self, **kwargs) -> None:
        # 离线：不调用 datasets.load_dataset
        self.dataset = []
        self._config_kwargs = kwargs
        super().__init__(config=kwargs)

    def download(self, data_dir=None, cache_dir=None, download_mode=None) -> None:
        # 离线环境不下载数据
        self.dataset = []

    def has_training_docs(self) -> bool:
        return False

    def has_validation_docs(self) -> bool:
        return False

    def has_test_docs(self) -> bool:
        return True

    def test_docs(self):
        return [
            {
                "question": "The capital of France is",
                "choices": ["London", "Paris", "Berlin", "Madrid"],
                "label": "Paris",
            },
            {
                "question": "2 + 2 equals",
                "choices": ["3", "4", "5", "6"],
                "label": "4",
            },
            {
                "question": "The largest planet is",
                "choices": ["Earth", "Mars", "Jupiter", "Venus"],
                "label": "Jupiter",
            },
            {
                "question": "Python is a",
                "choices": ["snake", "programming language", "car", "fruit"],
                "label": "programming language",
            },
        ]

    def training_docs(self):
        return []

    def validation_docs(self):
        return []

    def fewshot_docs(self):
        return []

    def doc_to_text(self, doc: dict) -> str:
        return doc["question"]

    def doc_to_target(self, doc: dict) -> str:
        return doc["label"]

    def doc_to_choice(self, doc: dict) -> list[str]:
        return doc["choices"]

    def construct_requests(self, doc: dict, ctx: str, **kwargs) -> list[Instance]:
        # 为每个选项产出一条 loglikelihood 请求 (context, continuation)
        task_name, doc_id, repeats = kwargs.get("metadata", (None, 0, 1))
        repeats = repeats if repeats is not None else 1
        request_list: list[Instance] = []
        for choice in self.doc_to_choice(doc):
            request_list.append(
                Instance(
                    request_type="loglikelihood",
                    doc=doc,
                    arguments=(ctx, choice),
                    idx=0,
                    metadata=(task_name, doc_id, repeats),
                )
            )
        return request_list

    def process_results(self, doc: dict, results: list[tuple[float, bool]]) -> dict[str, Any]:
        # results[i] 对应第 i 个选项的 (logprob, is_greedy)
        choices = self.doc_to_choice(doc)
        best_idx = max(range(len(results)), key=lambda i: results[i][0])
        prediction = choices[best_idx]
        # 仅返回数值型指标，避免 evaluator 对字符串字段做 mean 聚合
        return {"acc": float(prediction == doc["label"])}

    def aggregation(self) -> dict[str, Any]:
        return {"acc": mean}

    def higher_is_better(self) -> dict[str, bool]:
        return {"acc": True}


def main() -> None:
    lm = DummyLM()
    task = LocalHelloTask()
    results = evaluator.simple_evaluate(
        model=lm,
        tasks=[task],
        num_fewshot=0,
        bootstrap_iters=0,
        write_out=False,
        log_samples=False,
    )
    print("\n========== Local single-turn evaluation results ==========")
    for task_name, metrics in results["results"].items():
        print(f"Task: {task_name}")
        for metric_name, value in metrics.items():
            print(f"  {metric_name}: {value}")
    print("=====================================\n")


if __name__ == "__main__":
    main()
