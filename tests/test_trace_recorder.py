from lm_eval.memory.trace_recorder import TraceRecorder


def test_trace_recorder_jsonl_roundtrip(tmp_path):
    out = tmp_path / "agent_traces.jsonl"
    rec = TraceRecorder(out, default_model_name="dummy-model", default_task_name="agent_math")

    trace = [
        {"step": 0, "state": "pending", "thought": "Task received.", "tool_call": None, "observation": None, "final": None},
        {"step": 1, "state": "finished", "thought": "done", "tool_call": None, "observation": None, "final": "391", "raw_output": "FINAL: 391"},
    ]
    record = rec.save_trace(
        run_id="run-001",
        task_id="agent_math#0",
        doc_id=0,
        trace=trace,
        final_answer="391",
        score=1.0,
        extra={"doc_id": 0},
    )

    assert out.exists()
    assert record["schema_version"] == 2
    assert record["run_id"] == "run-001"
    assert record["task_id"] == "agent_math#0"
    assert record["doc_id"] == 0
    assert record["model_name"] == "dummy-model"
    assert record["task_name"] == "agent_math"
    assert record["final_answer"] == "391"
    assert record["score"] == 1.0  # legacy alias
    assert record["task_score"] == 1.0
    assert record["trace"][-1]["raw_output"] == "FINAL: 391"

    rows = rec.load_traces()
    assert len(rows) == 1
    assert rows[0]["extra"]["doc_id"] == 0
    assert rows[0]["task_score"] == 1.0
    assert rows[0]["score"] == 1.0


def test_trace_recorder_loads_legacy_phase2_record(tmp_path):
    out = tmp_path / "legacy.jsonl"
    out.write_text(
        '{"run_id":"r","task_id":"t#1","trace":[{"step":0,"state":"pending"}],"final_answer":"x","score":0.5}\n',
        encoding="utf-8",
    )
    rec = TraceRecorder(out)
    rows = rec.load_traces()
    assert rows[0]["score"] == 0.5
    assert rows[0]["task_score"] == 0.5
    assert rows[0]["schema_version"] == 2
