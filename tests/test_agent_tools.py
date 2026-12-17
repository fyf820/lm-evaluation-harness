import json

from lm_eval.api.agent_task import AgentTask
from lm_eval.memory.short_term import ShortTermMemory
from lm_eval.tools.calculator import CalculatorTool
from lm_eval.tools.code_exec import CodeExecTool
from lm_eval.tools.web_search import WebSearchTool


class DummyAgentTask(AgentTask):
    VERSION = 0
    OUTPUT_TYPE = "generate_until"

    def download(self, data_dir=None, cache_dir=None, download_mode=None):
        self.dataset = {"validation": [{"question": "Q", "answer": "A"}]}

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


def test_calculator_basic_and_safe_guards():
    tool = CalculatorTool()
    ok = tool.run("(2 + 3) * 4")
    assert ok.ok and ok.output == 20

    ok2 = tool.run({"expression": "sqrt(9) + 1"})
    assert ok2.ok and ok2.output == 4.0

    bad = tool.run("2 ** 999")
    assert not bad.ok
    assert "exponent" in (bad.error or "").lower()

    bad2 = tool.run("__import__('os').system('echo hi')")
    assert not bad2.ok

    bad3 = tool.run("")
    assert not bad3.ok


def test_code_exec_success_timeout_and_blocked_token():
    tool = CodeExecTool(timeout_seconds=2)
    ok = tool.run("print('hello')")
    assert ok.ok
    assert ok.output["stdout"].strip() == "hello"
    assert ok.output["exit_code"] == 0

    bad = tool.run("import time\ntime.sleep(5)\nprint('late')")
    assert not bad.ok
    assert bad.output["timed_out"] is True

    blocked = tool.run("import subprocess\nprint('x')")
    assert not blocked.ok
    assert "blocked token" in (blocked.error or "").lower()

    blocked2 = tool.run("__import__('os').system('echo hi')")
    assert not blocked2.ok


def test_web_search_offline_stub_scores_tokens():
    corpus = [
        {"title": "France", "snippet": "Paris is the capital and largest city of France.", "url": "local://france"},
        {"title": "Japan", "snippet": "Tokyo is the capital city of Japan.", "url": "local://japan"},
    ]
    tool = WebSearchTool(corpus=corpus)
    res = tool.run("What is the capital of France?")
    assert res.ok
    assert res.output["results"][0]["title"] == "France"


def test_short_term_memory_window_and_summary():
    mem = ShortTermMemory(window_size=2)
    mem.add({"step": 0, "state": "pending"})
    mem.add({"step": 1, "state": "calling", "tool_call": {"name": "calculator", "input": "1+1"}})
    mem.add({"step": 2, "state": "finished", "final": "2"})
    ctx = mem.get_context()
    assert [s["step"] for s in ctx] == [1, 2]
    summary = mem.summarize_old_steps()
    assert "1 earlier steps" in summary
    assert "calculator" not in summary  # first step had no tool call


def test_agent_task_parse_construct_and_finish_behavior():
    task = DummyAgentTask(config={"task": "dummy_agent", "metadata": {"max_steps": 2, "tool_names": ["calculator"]}})
    assert task.max_steps == 2
    assert task.tool_names == ["calculator"]
    doc = {"question": "Q", "answer": "A"}

    # JSON parse
    p = task.parse_model_output('```json\n{"thought":"t","tool_call":{"name":"calculator","input":"1+1"}}\n```')
    assert p["tool_call"]["name"] == "calculator"

    # FINAL parse
    p2 = task.parse_model_output("Reasoning...\nFINAL: 42")
    assert p2["final"] == "42"

    # construct_requests metadata/repeats
    inst = task.construct_requests(doc, "ctx", metadata=("dummy_agent", 7, 3))
    assert inst.metadata == ("dummy_agent", 7, 3)
    assert inst.repeats == 3
    assert isinstance(inst.repeats, int)

    # max_steps finish
    trace = task.init_trace(doc)
    trace.append({"step": 1, "state": "thinking"})
    trace.append({"step": 2, "state": "thinking"})
    trace.append({"step": 3, "state": "thinking"})
    assert task.is_finished(trace) is True
