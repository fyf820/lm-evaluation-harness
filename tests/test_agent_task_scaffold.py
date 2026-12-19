from lm_eval import simple_evaluate
from lm_eval.api.instance import Instance
from lm_eval.api.model import LM
from lm_eval.api.agent_task import AgentTask
from lm_eval.tasks import TaskManager
from lm_eval.tools.calculator import CalculatorTool
from lm_eval.memory.short_term import ShortTermMemory
import json


class DummyAgentTask(AgentTask):
    VERSION = 0
    OUTPUT_TYPE = "generate_until"

    def download(self, data_dir=None, cache_dir=None, download_mode=None):
        self.dataset = {
            "validation": [
                {"question": "What is 1+1?", "answer": "2"},
            ]
        }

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
        return doc["answer"]


class FixedLM(LM):
    @classmethod
    def create_from_arg_string(cls, arg_string, additional_config=None):
        return cls()

    def loglikelihood(self, requests, disable_tqdm: bool = False):
        return [(-0.0, False) for _ in requests]

    def loglikelihood_rolling(self, requests, disable_tqdm: bool = False):
        return [-0.0 for _ in requests]

    def generate_until(self, requests, disable_tqdm: bool = False):
        outputs = []
        for req in requests:
            prompt = req.arguments[0]
            if "17 * 23" in prompt:
                outputs.append("FINAL: 391")
            elif "144 / 12" in prompt:
                outputs.append("FINAL: 12")
            elif "5 notebooks" in prompt or "7 dollars" in prompt:
                outputs.append("FINAL: 35")
            elif "(25 + 17) * 2" in prompt:
                outputs.append("FINAL: 84")
            elif "100 and spend 38" in prompt:
                outputs.append("FINAL: 62")
            else:
                outputs.append("FINAL: 0")
        return outputs


def test_agent_task_parse_and_step():
    task = DummyAgentTask(config={"task": "dummy_agent", "metadata": {"max_steps": 2, "tool_names": ["calculator"]}})
    doc = {"question": "What is 1+1?", "answer": "2"}
    trace = task.init_trace(doc)
    trace = task.step_once(doc, trace, '{"thought":"use calculator","tool_call":{"name":"calculator","input":"1+1"}}')
    assert trace[-2]["state"] == "calling"
    assert trace[-2]["raw_output"].startswith("{")
    assert trace[-1]["state"] == "observing"
    trace = task.step_once(doc, trace, "FINAL: 2")
    assert task.is_finished(trace)
    assert trace[-1]["final"] == "2"
    assert trace[-1]["raw_output"] == "FINAL: 2"


def test_agent_task_step_once_executes_tool_and_max_steps_boundary():
    task = DummyAgentTask(config={"task": "dummy_agent", "metadata": {"max_steps": 1, "tool_names": ["calculator"]}})
    doc = {"question": "What is 2+2?", "answer": "4"}
    trace = task.init_trace(doc)

    trace = task.step_once(
        doc,
        trace,
        '{"thought":"call tool","tool_call":{"name":"calculator","input":"2+2"}}',
        tools={"calculator": CalculatorTool()},
    )
    assert trace[-2]["state"] == "calling"
    assert trace[-1]["state"] == "observing"
    obs = json.loads(trace[-1]["observation"])
    assert obs["ok"] is True
    assert obs["output"] == 4
    assert task.is_finished(trace) is False  # 1 model step used, boundary not exceeded yet

    trace = task.step_once(doc, trace, "still thinking")
    assert task.is_finished(trace) is True  # exceeded max_steps after 2nd model step


def test_agent_task_unknown_tool_and_invalid_metadata():
    task = DummyAgentTask(config={"task": "dummy_agent", "metadata": {"max_steps": 2, "tool_names": ["calculator"]}})
    doc = {"question": "Q", "answer": "A"}
    trace = task.init_trace(doc)

    # unknown tool should be recorded as an observation error (not crash)
    trace = task.step_once(
        doc,
        trace,
        '{"thought":"call missing tool","tool_call":{"name":"missing","input":"x"}}',
        tools={"calculator": CalculatorTool()},
    )
    obs = json.loads(trace[-1]["observation"])
    assert obs["ok"] is False
    assert "unknown tool" in obs["error"]

    # invalid metadata shape should fail fast
    try:
        task.construct_requests(doc, "ctx", metadata=("only_two", 0))
        assert False, "expected ValueError"
    except ValueError:
        pass


def test_parse_model_output_boundary_cases():
    task = DummyAgentTask(config={"task": "dummy_agent"})

    # empty output
    assert task.parse_model_output("") == {"thought": "", "tool_call": None, "final": ""}

    # bad JSON object should fall back (no crash)
    bad = task.parse_model_output("{bad json")
    assert bad["tool_call"] is None
    assert bad["final"] == "{bad json"

    # non-dict/unsupported JSON-like payload should fall back to final text
    arr = task.parse_model_output("[1, 2, 3]")
    assert arr["tool_call"] is None
    assert arr["final"] == "[1, 2, 3]"

    # dict JSON but tool_call has wrong type should be normalized
    mixed = task.parse_model_output('{"thought":"x","tool_call":"oops","final":"ok"}')
    assert mixed["thought"] == "x"
    assert mixed["tool_call"] is None
    assert mixed["final"] == "ok"


def test_step_once_tool_error_and_missing_fields():
    task = DummyAgentTask(config={"task": "dummy_agent", "metadata": {"max_steps": 2, "tool_names": ["calculator"]}})
    doc = {"question": "Q", "answer": "A"}

    # missing tool name -> unknown tool error observation, no crash
    trace = task.init_trace(doc)
    trace = task.step_once(
        doc,
        trace,
        '{"thought":"call","tool_call":{"input":"2+2"}}',
        tools={"calculator": CalculatorTool()},
    )
    assert trace[-2]["state"] == "calling"
    obs = json.loads(trace[-1]["observation"])
    assert obs["ok"] is False
    assert "unknown tool" in obs["error"]

    # tool execution exception -> recorded error observation, no crash
    class BoomTool:
        name = "boom"

        def run(self, input_data):
            raise RuntimeError("boom")

    trace = task.init_trace(doc)
    trace = task.step_once(
        doc,
        trace,
        '{"thought":"boom","tool_call":{"name":"boom","input":"x"}}',
        tools={"boom": BoomTool()},
    )
    obs2 = json.loads(trace[-1]["observation"])
    assert obs2["ok"] is False
    assert "tool execution failed" in obs2["error"]
    assert "boom" in obs2["error"]


def test_calculator_and_short_term_memory():
    calc = CalculatorTool()
    result = calc.run("2 + 3 * 4")
    assert result.ok
    assert result.output == 14

    mem = ShortTermMemory(window_size=2)
    mem.add({"step": 1})
    mem.add({"step": 2})
    mem.add({"step": 3})
    assert [s["step"] for s in mem.get_context()] == [2, 3]
    assert "1 earlier steps" in mem.summarize_old_steps()


def test_agent_math_registered_and_runnable_via_task_manager():
    tm = TaskManager()
    assert "agent_math" in tm.list_all_tasks()

    loaded = tm.load(["agent_math"])
    task = loaded["tasks"]["agent_math"]

    doc = next(iter(task.validation_docs()))
    inst = task.construct_requests(doc, task.render_prompt(doc), metadata=("agent_math", 0, 1))
    assert isinstance(inst, Instance)
    assert inst.metadata == ("agent_math", 0, 1)

    assert task.process_results(doc, ["FINAL: 391"]) == {"exact_match": 1.0}


def test_simple_evaluate_runs_agent_math_offline():
    res = simple_evaluate(
        model=FixedLM(),
        tasks=["agent_math"],
        limit=5,
        bootstrap_iters=0,
        log_samples=False,
    )
    metrics = res["results"]["agent_math"]
    assert metrics["exact_match,none"] == 1.0
