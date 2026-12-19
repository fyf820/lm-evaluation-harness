import json

import pytest

from lm_eval import simple_evaluate
from lm_eval.api.instance import Instance
from lm_eval.api.metrics import mean
from lm_eval.api.model import LM
from lm_eval.api.task import Task
from lm_eval.judge import MockJudge


class FixedMathLM(LM):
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
            elif "5 notebooks" in prompt:
                outputs.append("FINAL: 35")
            elif "(25 + 17) * 2" in prompt:
                outputs.append("FINAL: 84")
            elif "100 and spend 38" in prompt:
                outputs.append("FINAL: 62")
            else:
                outputs.append("FINAL: 0")
        return outputs


def test_agent_trace_output_written_when_log_samples_false(tmp_path):
    trace_path = tmp_path / "agent_traces.jsonl"
    res = simple_evaluate(
        model=FixedMathLM(),
        tasks=["agent_math"],
        limit=2,
        bootstrap_iters=0,
        log_samples=False,
        agent_trace_output=str(trace_path),
    )

    assert "samples" not in res
    metrics = res["results"]["agent_math"]
    assert metrics["exact_match,none"] == 1.0

    lines = trace_path.read_text(encoding="utf-8").strip().splitlines()
    assert len(lines) == 2
    rows = [json.loads(line) for line in lines]
    assert all(r["schema_version"] == 2 for r in rows)
    assert all(r["task_name"] == "agent_math" for r in rows)
    assert all(isinstance(r["trace"], list) and r["trace"] for r in rows)
    assert all("task_score" in r and "score" in r for r in rows)
    assert all(r["task_score"] == r["score"] for r in rows)
    assert all(r["final_answer"] in {"391", "12"} for r in rows)


def test_agent_judge_scores_are_numeric_and_comments_not_aggregated(tmp_path):
    trace_path = tmp_path / "judged.jsonl"
    res = simple_evaluate(
        model=FixedMathLM(),
        tasks=["agent_math"],
        limit=2,
        bootstrap_iters=0,
        log_samples=True,
        agent_trace_output=str(trace_path),
        judge=MockJudge(score=[0.69, 0.7], threshold=0.7, comment="ok"),
        judge_threshold=0.7,
    )

    metrics = res["results"]["agent_math"]
    assert metrics["exact_match,none"] == 1.0
    assert metrics["judge_score,none"] == 0.695
    # comment must not enter aggregated metrics; numeric judge_score is allowed.
    assert not any("comment" in k for k in metrics.keys())
    assert not any(k.startswith("judge.") for k in metrics.keys())
    assert "judge_score,none" in metrics

    samples = res["samples"]["agent_math"]
    assert [s["judge_score"] for s in samples] == [0.69, 0.7]
    assert [s["judge"]["passed"] for s in samples] == [False, True]
    assert all(s["judge"]["comment"] == "ok" for s in samples)

    rows = [json.loads(line) for line in trace_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    assert [r["judge"]["score"] for r in rows] == [0.69, 0.7]
    assert [r["judge"]["passed"] for r in rows] == [False, True]
    assert all(r["judge"]["comment"] == "ok" for r in rows)


def test_agent_judge_failure_is_fail_closed(tmp_path):
    class BoomJudge:
        def judge(self, request):
            raise RuntimeError("judge backend unavailable")

    trace_path = tmp_path / "fail_closed.jsonl"
    try:
        simple_evaluate(
            model=FixedMathLM(),
            tasks=["agent_math"],
            limit=1,
            bootstrap_iters=0,
            log_samples=False,
            agent_trace_output=str(trace_path),
            judge=BoomJudge(),
            judge_threshold=0.7,
        )
    except RuntimeError as e:
        assert "judge backend unavailable" in str(e)
    else:
        raise AssertionError("expected judge failure to propagate (fail-closed)")


def test_non_agent_task_unaffected_when_trace_output_enabled(tmp_path, monkeypatch):
    """Phase 3 regression: non-agent tasks produce no agent trace records even when trace output is enabled."""
    import lm_eval.evaluator as evaluator

    trace_path = tmp_path / "non_agent.jsonl"
    # Force classification as non-agent while reusing a real agent task flow.
    monkeypatch.setattr(evaluator, "_is_agent_task", lambda task: False)

    res = simple_evaluate(
        model=FixedMathLM(),
        tasks=["agent_math"],
        limit=2,
        bootstrap_iters=0,
        log_samples=False,
        agent_trace_output=str(trace_path),
    )

    assert "samples" not in res
    metrics = res["results"]["agent_math"]
    assert "exact_match,none" in metrics
    assert "judge_score,none" not in metrics
    assert trace_path.exists()
    assert trace_path.read_text(encoding="utf-8").strip() == ""


def test_openai_compatible_judge_end_to_end_local_http(tmp_path):
    """Real end-to-end path: CLI-style args equivalent -> simple_evaluate + OpenAICompatibleJudge + local HTTP server."""
    import threading
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

    from lm_eval.judge import OpenAICompatibleJudge

    seen_requests: list[dict] = []

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            n = int(self.headers.get("Content-Length", "0"))
            body = json.loads(self.rfile.read(n).decode("utf-8"))
            seen_requests.append(body)
            resp = {
                "model": "fake-judge-2026",
                "choices": [{"message": {"content": '{"score": 0.8, "comment": "solid"}'}}],
                "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2},
            }
            data = json.dumps(resp).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, *args):
            return

    srv = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    port = srv.server_address[1]
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    try:
        judge = OpenAICompatibleJudge(
            model="fake-judge",
            base_url=f"http://127.0.0.1:{port}/v1",
            api_key="dummy",
            timeout=10,
            threshold=0.7,
        )
        trace_path = tmp_path / "trace.jsonl"
        res = simple_evaluate(
            model=FixedMathLM(),
            tasks=["agent_math"],
            limit=2,
            bootstrap_iters=0,
            log_samples=False,
            agent_trace_output=str(trace_path),
            judge=judge,
            judge_threshold=0.7,
        )
    finally:
        srv.shutdown()
        srv.server_close()
        t.join(timeout=2)

    # Assert in the main thread: exceptions raised inside the HTTP handler
    # thread would otherwise surface as a confusing connection error.
    assert len(seen_requests) == 2
    assert all(req["model"] == "fake-judge" for req in seen_requests)
    assert all(req["messages"][0]["role"] == "user" for req in seen_requests)

    metrics = res["results"]["agent_math"]
    assert metrics["exact_match,none"] == 1.0
    assert metrics["judge_score,none"] == 0.8
    rows = [json.loads(line) for line in trace_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    assert len(rows) == 2
    assert all(r["judge"]["score"] == 0.8 for r in rows)
    assert all(r["judge"]["passed"] is True for r in rows)
    assert all(r["judge"]["comment"] == "solid" for r in rows)


def test_non_agent_task_not_judged_even_when_judge_enabled(tmp_path, monkeypatch):
    """Judge should only apply to agent tasks."""
    import lm_eval.evaluator as evaluator

    class BoomJudge:
        def judge(self, request):
            raise AssertionError("judge must not be called for non-agent tasks")

    # Reuse real agent_math execution but force non-agent classification.
    monkeypatch.setattr(evaluator, "_is_agent_task", lambda task: False)
    res = simple_evaluate(
        model=FixedMathLM(),
        tasks=["agent_math"],
        limit=1,
        bootstrap_iters=0,
        log_samples=False,
        agent_trace_output=str(tmp_path / "t.jsonl"),
        judge=BoomJudge(),
        judge_threshold=0.7,
    )
    metrics = res["results"]["agent_math"]
    assert "judge_score,none" not in metrics


def test_real_non_agent_task_unaffected_when_trace_and_judge_enabled(tmp_path):
    """A genuine (non-AgentTaskMixin) task stays default-only under trace/judge hooks."""

    class PlainTask(Task):
        VERSION = 0
        OUTPUT_TYPE = "generate_until"
        task_name = "plain_math"

        def download(self, data_dir=None, cache_dir=None, download_mode=None):
            self.dataset = {
                "validation": [{"question": "What is 17 * 23?", "answer": "FINAL: 391"}]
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

        def construct_requests(self, doc, ctx, **kwargs):
            return Instance(
                request_type="generate_until",
                doc=doc,
                arguments=(ctx, {"until": ["\n"], "do_sample": False, "max_gen_toks": 16}),
                idx=0,
                metadata=(self.task_name, 0, 1),
            )

        def process_results(self, doc, results):
            return {
                "exact_match": float(
                    (results[0] or "").strip() == self.doc_to_target(doc)
                )
            }

        def aggregation(self):
            return {"exact_match": mean}

        def higher_is_better(self):
            return {"exact_match": True}

    trace_path = tmp_path / "plain.jsonl"
    task = PlainTask(config={"task": "plain_math", "output_type": "generate_until"})
    res = simple_evaluate(
        model=FixedMathLM(),
        tasks=[task],
        limit=1,
        bootstrap_iters=0,
        log_samples=False,
        agent_trace_output=str(trace_path),
        judge=MockJudge(score=[0.9], threshold=0.7, comment="should not run"),
        judge_threshold=0.7,
    )

    metrics = res["results"]["plain_math"]
    assert metrics["exact_match,none"] == 1.0
    assert "judge_score,none" not in metrics
    assert trace_path.exists()
    assert trace_path.read_text(encoding="utf-8").strip() == ""


def test_agent_trace_write_failure_is_not_silently_swallowed(tmp_path):
    """Trace write failures must propagate instead of being silently dropped."""
    with pytest.raises(OSError):
        simple_evaluate(
            model=FixedMathLM(),
            tasks=["agent_math"],
            limit=1,
            bootstrap_iters=0,
            log_samples=False,
            agent_trace_output=str(tmp_path),  # a directory, not a JSONL file
        )
