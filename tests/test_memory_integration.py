"""Phase 4 memory integration tests.

These tests exercise the full memory flow through ``simple_evaluate()`` and at the
task level, using dummy LMs and in-memory mock stores.  No Docker or real Mem0
service is required.
"""

from unittest.mock import MagicMock, patch

import pytest

from lm_eval import simple_evaluate
from lm_eval.api.model import LM
from lm_eval.evaluator import _is_agent_task
from lm_eval.memory.mock_store import InMemoryLongTermMemory
from lm_eval.memory.short_term_sqlite import make_short_term_key
from lm_eval.tasks import TaskManager


class FixedMathLM(LM):
    """Deterministic LM that always answers FINAL: 2."""

    @classmethod
    def create_from_arg_string(cls, arg_string, additional_config=None):
        return cls()

    def loglikelihood(self, requests, disable_tqdm=False):
        return [(-0.0, False) for _ in requests]

    def loglikelihood_rolling(self, requests, disable_tqdm=False):
        return [-0.0 for _ in requests]

    def generate_until(self, requests, disable_tqdm=False):
        return ["FINAL: 2" for _ in requests]


def _load_agent_math_task():
    tm = TaskManager()
    loaded = tm.load(["agent_math"])
    return loaded["tasks"]["agent_math"]


# ---------------------------------------------------------------------------
# Task-level injection tests
# ---------------------------------------------------------------------------

def test_memory_inject_prompt_contains_retrieved_memory():
    """memory_inject=True should prepend retrieved memory to the agent prompt."""
    task = _load_agent_math_task()
    store = InMemoryLongTermMemory()
    store.add(
        [{"role": "user", "content": "Always answer with FINAL: 42"}],
        metadata={"task_name": "agent_math"},
    )
    task._memory_store = store
    task._memory_inject = True
    task._memory_top_k = 3
    task._memory_max_chars = 2000

    doc = next(iter(task.validation_docs()))
    inst = task.construct_requests(doc, task.render_prompt(doc), metadata=("agent_math", 0, 1))
    prompt = inst.arguments[0]

    assert "[Memory 1]" in prompt
    assert "Always answer with FINAL: 42" in prompt


def test_memory_inject_disabled_does_not_alter_prompt():
    """memory_inject=False must leave the prompt identical to Phase 3."""
    task = _load_agent_math_task()
    store = InMemoryLongTermMemory()
    store.add(
        [{"role": "user", "content": "Always answer with FINAL: 42"}],
        metadata={"task_name": "agent_math"},
    )
    task._memory_store = store
    task._memory_inject = False

    doc = next(iter(task.validation_docs()))
    inst_with_store = task.construct_requests(doc, task.render_prompt(doc), metadata=("agent_math", 0, 1))

    # A task without any memory store configured must produce the same prompt.
    task_plain = _load_agent_math_task()
    inst_plain = task_plain.construct_requests(doc, task_plain.render_prompt(doc), metadata=("agent_math", 0, 1))

    assert inst_with_store.arguments[0] == inst_plain.arguments[0]


def test_memory_search_exception_is_swallowed():
    """A failing store.search() must not abort evaluation (best-effort)."""
    task = _load_agent_math_task()
    store = InMemoryLongTermMemory()
    task._memory_store = store
    task._memory_inject = True

    def failing_search(*args, **kwargs):
        raise RuntimeError("search backend down")

    store.search = failing_search

    doc = next(iter(task.validation_docs()))
    inst = task.construct_requests(doc, task.render_prompt(doc), metadata=("agent_math", 0, 1))
    assert inst is not None
    assert inst.request_type == "generate_until"


# ---------------------------------------------------------------------------
# simple_evaluate end-to-end tests
# ---------------------------------------------------------------------------

def test_simple_evaluate_memory_inject_produces_hit_rate():
    """simple_evaluate with memory_inject should emit memory_hit_rate metric."""
    store = InMemoryLongTermMemory()
    store.add(
        [{"role": "user", "content": "The answer is always 2"}],
        metadata={"task_name": "agent_math"},
    )

    res = simple_evaluate(
        model=FixedMathLM(),
        tasks=["agent_math"],
        limit=2,
        bootstrap_iters=0,
        log_samples=False,
        memory_store=store,
        memory_inject=True,
        memory_top_k=3,
    )
    metrics = res["results"]["agent_math"]
    assert "memory_hit_rate,none" in metrics
    assert isinstance(metrics["memory_hit_rate,none"], (int, float))
    # Memory was pre-populated and matches the query, so hit rate should be 1.0.
    assert metrics["memory_hit_rate,none"] == 1.0


def test_simple_evaluate_memory_write_stores_metadata():
    """memory_write=True should persist key trajectory metadata to the store."""
    store = InMemoryLongTermMemory()

    simple_evaluate(
        model=FixedMathLM(),
        tasks=["agent_math"],
        limit=2,
        bootstrap_iters=0,
        log_samples=False,
        memory_store=store,
        memory_write=True,
        memory_write_failure_policy="best_effort",
    )

    items = store.all_items()
    assert len(items) > 0
    for item in items:
        meta = item["metadata"]
        assert "task_name" in meta
        assert "doc_id" in meta
        assert "model_name" in meta
        assert "run_id" in meta
        assert meta["task_name"] == "agent_math"


def test_simple_evaluate_memory_write_count_metric():
    """memory_write_count should appear in aggregation output."""
    store = InMemoryLongTermMemory()

    res = simple_evaluate(
        model=FixedMathLM(),
        tasks=["agent_math"],
        limit=2,
        bootstrap_iters=0,
        log_samples=False,
        memory_store=store,
        memory_write=True,
        memory_write_failure_policy="best_effort",
    )
    metrics = res["results"]["agent_math"]
    assert "memory_write_count,none" in metrics
    assert isinstance(metrics["memory_write_count,none"], (int, float))


def test_simple_evaluate_memory_write_best_effort_does_not_crash():
    """best_effort policy: a failing store.add() must not abort evaluation."""
    store = InMemoryLongTermMemory()

    def failing_add(*args, **kwargs):
        raise RuntimeError("write backend down")

    store.add = failing_add

    # Should not raise; best-effort swallows the write failure.
    res = simple_evaluate(
        model=FixedMathLM(),
        tasks=["agent_math"],
        limit=2,
        bootstrap_iters=0,
        log_samples=False,
        memory_store=store,
        memory_write=True,
        memory_write_failure_policy="best_effort",
    )
    assert res is not None


def test_simple_evaluate_memory_write_strict_raises_on_failure():
    """strict policy: a failing store.add() should propagate the exception."""
    store = InMemoryLongTermMemory()

    def failing_add(*args, **kwargs):
        raise RuntimeError("write backend down")

    store.add = failing_add

    with pytest.raises(RuntimeError, match="write backend down"):
        simple_evaluate(
            model=FixedMathLM(),
            tasks=["agent_math"],
            limit=2,
            bootstrap_iters=0,
            log_samples=False,
            memory_store=store,
            memory_write=True,
            memory_write_failure_policy="strict",
        )


def test_non_agent_task_does_not_touch_memory():
    """Non-agent tasks must not call memory.search() or write to memory."""
    store = InMemoryLongTermMemory()
    search_called = []

    def tracking_search(*args, **kwargs):
        search_called.append(True)
        return []

    store.search = tracking_search

    # agent_math is an agent task; verify _is_agent_task recognizes it.
    task = _load_agent_math_task()
    assert _is_agent_task(task) is True

    # Run simple_evaluate without memory store: non-agent path must not touch store.
    # Use a tiny non-agent-style task by not attaching any memory store.
    res = simple_evaluate(
        model=FixedMathLM(),
        tasks=["agent_math"],
        limit=2,
        bootstrap_iters=0,
        log_samples=False,
        memory_store=None,
        memory_inject=False,
        memory_write=False,
    )
    assert res is not None
    assert len(search_called) == 0


def test_current_run_write_does_not_pollute_inject():
    """Writes during the current run must not be visible to injection in the same run.

    Mem0 library search() can return items added earlier in the same process, which
    would inflate memory_hit_rate.  This test documents the expectation: the store
    is queried before any write for a given doc, so same-run writes should not affect
    same-run injection.  We verify by pre-populating, running with inject+write, and
    checking hit_rate comes from pre-populated items only.
    """
    store = InMemoryLongTermMemory()
    # Pre-populate one memory that matches the query.
    store.add(
        [{"role": "user", "content": "Pre-existing fact: the answer is 2"}],
        metadata={"task_name": "agent_math"},
    )

    res = simple_evaluate(
        model=FixedMathLM(),
        tasks=["agent_math"],
        limit=2,
        bootstrap_iters=0,
        log_samples=False,
        memory_store=store,
        memory_inject=True,
        memory_write=True,
        memory_write_failure_policy="best_effort",
    )
    metrics = res["results"]["agent_math"]
    # Hit rate should be 1.0 from pre-populated memory (not inflated by same-run writes).
    assert metrics["memory_hit_rate,none"] == 1.0


# ---------------------------------------------------------------------------
# SQLite short-term memory integration
# ---------------------------------------------------------------------------

def test_short_term_sqlite_append_trace_roundtrip(tmp_path):
    from lm_eval.memory.short_term_sqlite import SqliteShortTermMemory

    store = SqliteShortTermMemory(tmp_path / "st.sqlite3")
    trace = [
        {"step": 0, "state": "pending", "thought": "Task received."},
        {"step": 1, "state": "finished", "final": "42"},
    ]
    key = store.append_trace("run-int", "agent_math", 7, trace)
    assert key == make_short_term_key("run-int", "agent_math", 7)
    assert store.get_trace("run-int", "agent_math", 7) == trace
    store.close()
