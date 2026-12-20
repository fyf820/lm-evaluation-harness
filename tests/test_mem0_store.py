import sys
from unittest.mock import MagicMock, patch

import pytest

from lm_eval.memory.mem0_store import (
    Mem0LongTermMemory,
    resolve_memory_scope,
)


def test_build_config_uses_qdrant_without_postgres():
    store = Mem0LongTermMemory(
        qdrant_url="http://localhost:6333",
        qdrant_api_key="secret",
        collection_name="agent_eval_memory",
        llm_model="gpt-4o-mini",
        embedder_model="text-embedding-3-small",
    )
    config = store.build_config()

    assert config["vector_store"]["provider"] == "qdrant"
    assert config["vector_store"]["config"]["collection_name"] == "agent_eval_memory"
    assert config["vector_store"]["config"]["host"] == "localhost"
    assert config["vector_store"]["config"]["port"] == 6333
    assert config["vector_store"]["config"]["api_key"] == "secret"
    assert config["llm"]["config"]["model"] == "gpt-4o-mini"
    assert config["embedder"]["config"]["model"] == "text-embedding-3-small"
    assert "postgres" not in str(config).lower()


def test_missing_dependency_raises_clear_error():
    store = Mem0LongTermMemory()
    with patch.dict(sys.modules, {"mem0": None}):
        with pytest.raises(RuntimeError, match="\\[memory\\]"):
            store._get_client()


def test_add_and_search_via_mocked_mem0():
    client = MagicMock()
    client.add.return_value = {"results": [{"id": "mem-1"}]}
    client.search.return_value = {"results": [{"id": "mem-1", "memory": "hit"}]}
    fake_module = MagicMock()
    fake_module.Memory.from_config.return_value = client

    store = Mem0LongTermMemory()
    with patch.dict(sys.modules, {"mem0": fake_module}):
        ids = store.add(
            [{"role": "user", "content": "remember this"}],
            metadata={"user_id": "agent_math", "run_id": "run-1"},
        )
        hits = store.search("remember", top_k=3, filters={"user_id": "agent_math"})

    assert ids == ["mem-1"]
    assert hits == [{"id": "mem-1", "memory": "hit"}]
    kwargs = client.add.call_args.kwargs
    assert kwargs["user_id"] == "agent_math"
    assert kwargs["run_id"] == "run-1"
    assert client.search.call_args.kwargs["limit"] == 3


def test_resolve_memory_scope_task():
    assert resolve_memory_scope("task", task_name="agent_math") == {
        "memory_scope": "task",
        "user_id": "agent_math",
    }


def test_resolve_memory_scope_model():
    assert resolve_memory_scope("model", task_name="agent_math", model_name="gpt-4o") == {
        "memory_scope": "model",
        "user_id": "agent_math",
        "agent_id": "gpt-4o",
    }


def test_resolve_memory_scope_run():
    assert resolve_memory_scope("run", run_id="run-42") == {
        "memory_scope": "run",
        "user_id": "run-42",
    }


def test_resolve_memory_scope_invalid():
    with pytest.raises(ValueError, match="memory_scope must be one of"):
        resolve_memory_scope("invalid")


def test_resolve_scope_drops_memory_scope():
    store = Mem0LongTermMemory(memory_scope="task")
    resolved = store.resolve_scope(task_name="agent_math")
    assert resolved == {"user_id": "agent_math"}
    assert "memory_scope" not in resolved


def test_resolve_scope_model():
    store = Mem0LongTermMemory(memory_scope="model")
    resolved = store.resolve_scope(task_name="agent_math", model_name="gpt-4o")
    assert resolved == {"user_id": "agent_math", "agent_id": "gpt-4o"}


def test_add_forwards_resolved_scope_not_memory_scope():
    client = MagicMock()
    client.add.return_value = {"results": [{"id": "mem-1"}]}
    fake_module = MagicMock()
    fake_module.Memory.from_config.return_value = client

    store = Mem0LongTermMemory(memory_scope="model")
    with patch.dict(sys.modules, {"mem0": fake_module}):
        store.add(
            [{"role": "user", "content": "remember this"}],
            metadata={"task_name": "agent_math", "model_name": "gpt-4o"},
        )

    kwargs = client.add.call_args.kwargs
    assert kwargs["user_id"] == "agent_math"
    assert kwargs["agent_id"] == "gpt-4o"
    assert "memory_scope" not in kwargs


def test_search_forwards_identity_fields_from_filters():
    client = MagicMock()
    client.search.return_value = {"results": []}
    fake_module = MagicMock()
    fake_module.Memory.from_config.return_value = client

    store = Mem0LongTermMemory(memory_scope="task")
    with patch.dict(sys.modules, {"mem0": fake_module}):
        store.search(
            "query",
            top_k=3,
            filters={"task_name": "agent_math", "run_id": "run-1", "user_id": "explicit-user"},
        )

    kwargs = client.search.call_args.kwargs
    assert kwargs["limit"] == 3
    # Mem0 2.2.x requires identity fields in filters (not top-level kwargs).
    assert "user_id" not in kwargs
    assert "run_id" not in kwargs
    assert kwargs["filters"]["user_id"] == "agent_math"
    assert kwargs["filters"]["run_id"] == "run-1"
    assert "memory_scope" not in kwargs["filters"]
