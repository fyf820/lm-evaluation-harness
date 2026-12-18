import json

from lm_eval import simple_evaluate
from lm_eval.api.model import LM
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
