from pathlib import Path

import pytest

from lm_eval.memory.short_term_sqlite import (
    DEFAULT_SHORT_TERM_DB,
    SqliteShortTermMemory,
    make_short_term_key,
)


def test_short_term_sqlite_roundtrip(tmp_path):
    store = SqliteShortTermMemory(tmp_path / "memory.sqlite3")
    key = make_short_term_key("run-1", "agent_math", 0)
    steps = [
        {"step": 0, "state": "pending", "thought": "Task received."},
        {"step": 1, "state": "finished", "final": "391"},
    ]
    for step in steps:
        store.add_step(key, step)

    assert store.get_steps(key) == steps
    assert store.all_keys() == [key]
    store.clear(key)
    assert store.get_steps(key) == []
    store.close()


def test_append_trace_writes_full_trace(tmp_path):
    store = SqliteShortTermMemory(tmp_path / "memory.sqlite3")
    trace = [
        {"step": 0, "state": "pending", "thought": "Task received."},
        {"step": 1, "state": "finished", "final": "391", "raw_output": "FINAL: 391"},
    ]
    key = store.append_trace("run-2", "agent_math", 3, trace)

    assert key == make_short_term_key("run-2", "agent_math", 3)
    assert store.get_trace("run-2", "agent_math", 3) == trace
    store.close()


def test_default_db_path_is_under_outputs(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    store = SqliteShortTermMemory()

    assert Path(DEFAULT_SHORT_TERM_DB) == Path("outputs/memory/short_term.sqlite3")
    assert Path(DEFAULT_SHORT_TERM_DB).exists()
    store.close()


def test_invalid_db_path_raises(tmp_path):
    blocker = tmp_path / "not_a_dir"
    blocker.write_text("block", encoding="utf-8")

    with pytest.raises(Exception):
        SqliteShortTermMemory(blocker / "memory.sqlite3")


def test_short_term_sqlite_key_isolation(tmp_path):
    store = SqliteShortTermMemory(tmp_path / "memory.sqlite3")
    key_a = make_short_term_key("run-1", "agent_math", 0)
    key_b = make_short_term_key("run-1", "agent_math", 1)
    # Ids containing the old "::" separator must not collide.
    key_c = make_short_term_key("run::1", "agent_math", 0)

    store.add_step(key_a, {"step": 0, "state": "a"})
    store.add_step(key_b, {"step": 0, "state": "b"})
    store.add_step(key_c, {"step": 0, "state": "c"})

    assert len({key_a, key_b, key_c}) == 3
    assert [s["state"] for s in store.get_steps(key_a)] == ["a"]
    assert [s["state"] for s in store.get_steps(key_b)] == ["b"]
    assert [s["state"] for s in store.get_steps(key_c)] == ["c"]
    store.close()
