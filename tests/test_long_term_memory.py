from lm_eval.memory import InMemoryLongTermMemory, LongTermMemory


def test_in_memory_backend_satisfies_interface():
    store = InMemoryLongTermMemory()
    assert isinstance(store, LongTermMemory)


def test_in_memory_add_search_delete_clear():
    store = InMemoryLongTermMemory()
    ids = store.add(
        [{"role": "user", "content": "solver prefers concise final answers"}],
        metadata={"task_name": "agent_math", "run_id": "run-1"},
    )
    assert len(ids) == 1

    hits = store.search("concise final answers", top_k=3)
    assert hits
    assert hits[0]["id"] == ids[0]
    assert hits[0]["metadata"]["task_name"] == "agent_math"

    filtered = store.search("concise", top_k=3, filters={"run_id": "missing"})
    assert filtered == []

    assert store.delete(ids[0]) is True
    assert store.search("concise") == []
    store.clear()
    assert store.all_items() == []


def test_in_memory_search_respects_top_k():
    store = InMemoryLongTermMemory()
    for i in range(4):
        store.add([{"role": "user", "content": f"alpha item {i}"}], metadata={})
    hits = store.search("alpha", top_k=2)
    assert len(hits) == 2
