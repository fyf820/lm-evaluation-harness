from lm_eval import simple_evaluate
from lm_eval.api.model import LM
from lm_eval.tasks import TaskManager
from lm_eval.tasks.agent_doc_qa.utils import AgentDocQATask


class FixedQALM(LM):
    @classmethod
    def create_from_arg_string(cls, arg_string, additional_config=None):
        return cls()

    def loglikelihood(self, requests, disable_tqdm=False):
        return [(-0.0, False) for _ in requests]

    def loglikelihood_rolling(self, requests, disable_tqdm=False):
        return [-0.0 for _ in requests]

    def generate_until(self, requests, disable_tqdm=False):
        outputs = []
        for req in requests:
            prompt = req.arguments[0]
            if "capital of France" in prompt:
                outputs.append("FINAL: Paris")
            elif "Red Planet" in prompt:
                outputs.append("FINAL: Mars")
            elif "Python programming language" in prompt:
                outputs.append("FINAL: Guido van Rossum")
            elif "chemical symbol for water" in prompt:
                outputs.append("FINAL: H2O")
            elif "highest mountain on Earth" in prompt:
                outputs.append("FINAL: Mount Everest")
            else:
                outputs.append("FINAL: unknown")
        return outputs


def test_agent_doc_qa_constructs_prompt_with_evidence():
    task = AgentDocQATask(
        config={
            "task": "agent_doc_qa",
            "dataset_path": "json",
            "dataset_kwargs": {"data_files": {"validation": "lm_eval/tasks/agent_doc_qa/data/validation.jsonl"}},
            "output_type": "generate_until",
            "validation_split": "validation",
            "doc_to_text": "{{question}}",
            "doc_to_target": "{{answer}}",
            "metric_list": [{"metric": "exact_match", "aggregation": "mean", "higher_is_better": True}],
            "metadata": {
                "version": 0.0,
                "max_steps": 3,
                "tool_names": ["web_search"],
                "search_corpus_path": "lm_eval/tasks/agent_doc_qa/data/corpus.jsonl",
                "top_k": 3,
            },
        }
    )
    task.download(task.config.dataset_kwargs)
    doc = list(task.validation_docs())[0]
    inst = task.construct_requests(doc, task.render_prompt(doc), metadata=("agent_doc_qa", 0, 1))
    assert inst.request_type == "generate_until"
    assert "Paris is the capital and largest city of France." in inst.arguments[0]
    assert task.process_results(doc, ["FINAL: Paris"])["exact_match"] == 1.0


def test_agent_doc_qa_registry_and_simple_evaluate():
    tm = TaskManager()
    assert "agent_doc_qa" in tm.list_all_tasks()

    loaded = tm.load(["agent_doc_qa"])
    task = loaded["tasks"]["agent_doc_qa"]
    doc = next(iter(task.validation_docs()))
    inst = task.construct_requests(doc, task.render_prompt(doc), metadata=("agent_doc_qa", 0, 1))
    assert inst.metadata == ("agent_doc_qa", 0, 1)

    res = simple_evaluate(model=FixedQALM(), tasks=["agent_doc_qa"], limit=5, bootstrap_iters=0, log_samples=False)
    metrics = res["results"]["agent_doc_qa"]
    assert metrics["exact_match,none"] == 1.0
