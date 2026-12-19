from lm_eval import simple_evaluate
from lm_eval.api.model import LM
from lm_eval.tasks import TaskManager
from lm_eval.tasks.agent_code_fix.utils import AgentCodeFixTask


def _fixed_outputs():
    return {
        "sum of 1 through 5": "FINAL:\n```python\ntotal = 0\nfor i in range(1, 6):\n    total += i\nprint(total)\n```",
        "factorial(5)": "FINAL:\n```python\ndef factorial(n):\n    if n == 0:\n        return 1\n    return n * factorial(n - 1)\n\nprint(factorial(5))\n```",
        "Hello, Ada": "FINAL:\n```python\nname = \"Ada\"\nprint(f\"Hello, {name}\")\n```",
        "even numbers from 2 to 6": "FINAL:\n```python\nfor n in range(2, 7):\n    if n % 2 == 0:\n        print(n)\n```",
        "length of the list": "FINAL:\n```python\nitems = [\"a\", \"b\", \"c\", \"d\"]\nprint(len(items))\n```",
    }


class FixedCodeLM(LM):
    @classmethod
    def create_from_arg_string(cls, arg_string, additional_config=None):
        return cls()

    def loglikelihood(self, requests, disable_tqdm=False):
        return [(-0.0, False) for _ in requests]

    def loglikelihood_rolling(self, requests, disable_tqdm=False):
        return [-0.0 for _ in requests]

    def generate_until(self, requests, disable_tqdm=False):
        outputs = []
        mapping = _fixed_outputs()
        for req in requests:
            prompt = req.arguments[0]
            out = "FINAL:\n```python\nprint('wrong')\n```"
            for key, value in mapping.items():
                if key in prompt:
                    out = value
                    break
            outputs.append(out)
        return outputs


def test_agent_code_fix_scores_fixed_code_direct():
    task = AgentCodeFixTask(
        config={
            "task": "agent_code_fix",
            "dataset_path": "json",
            "dataset_kwargs": {"data_files": {"validation": "lm_eval/tasks/agent_code_fix/data/validation.jsonl"}},
            "output_type": "generate_until",
            "validation_split": "validation",
            "doc_to_text": "{{question}}",
            "doc_to_target": "{{expected_stdout}}",
            "metric_list": [{"metric": "exact_match", "aggregation": "mean", "higher_is_better": True}],
            "metadata": {"version": 0.0, "max_steps": 4, "tool_names": ["code_exec"]},
        }
    )
    task.download(task.config.dataset_kwargs)
    doc = list(task.validation_docs())[0]
    pred = _fixed_outputs()["sum of 1 through 5"]
    assert task.process_results(doc, [pred])["exact_match"] == 1.0


def test_agent_code_fix_registry_and_simple_evaluate():
    tm = TaskManager()
    assert "agent_code_fix" in tm.list_all_tasks()

    loaded = tm.load(["agent_code_fix"])
    task = loaded["tasks"]["agent_code_fix"]
    doc = next(iter(task.validation_docs()))
    inst = task.construct_requests(doc, task.render_prompt(doc), metadata=("agent_code_fix", 0, 1))
    assert inst.request_type == "generate_until"
    assert inst.metadata == ("agent_code_fix", 0, 1)

    res = simple_evaluate(model=FixedCodeLM(), tasks=["agent_code_fix"], limit=5, bootstrap_iters=0, log_samples=False)
    metrics = res["results"]["agent_code_fix"]
    assert metrics["exact_match,none"] == 1.0
