# Phase 3 Trace + Judge (usage)

This covers the Phase 3 (14.2/14.4) integration: optional agent trace JSONL output and optional LLM-as-Judge scoring.

## What it does

- `--agent_trace_output <path.jsonl>`: writes agent trace JSONL records.
  - Independent of `--log_samples` (you can write traces even when `log_samples=False`).
  - Only agent-task samples emit trace records.
  - File is overwritten at the start of each evaluation run.
  - Write failures propagate (fail-closed); they are not silently dropped.
- `--judge_model <model>`: enables judge scoring for agent tasks (OpenAI-compatible chat/completions API).
  - Adds numeric metric `judge_score` (0~1, mean aggregation).
  - Stores full judge details in sample `judge` (when `--log_samples` is on) and in trace JSONL `judge`.
  - `comment` is not aggregated into metrics.
  - `passed` is derived from `score >= judge_threshold` (default `0.7`); it is not a default aggregate metric.
- Failure policy: judge errors fail the run (fail-closed). No fail-open mode is provided in Phase 3.

## Preparing the API key

Put the key in the project-root `.env` (it is gitignored):

```env
OPENAI_API_KEY=your_openrouter_api_key_here
OPENAI_BASE_URL=https://openrouter.ai/api/v1
```

The code reads environment variables, not `.env` directly. Load it into the current PowerShell session:

```powershell
Get-Content .env | ForEach-Object {
  if ($_ -match '^\s*([^#=]+)=(.*)$') {
    [System.Environment]::SetEnvironmentVariable($matches[1].Trim(), $matches[2].Trim(), 'Process')
  }
}
$env:PYTHONIOENCODING='utf-8'
```

## CLI smoke (dummy model, no real judge API)

```powershell
.\.venv\Scripts\python.exe -m lm_eval run `
  --model dummy `
  --tasks agent_math `
  --limit 2 `
  --batch_size 1 `
  --agent_trace_output outputs/phase3_trace_smoke.jsonl
```

## CLI smoke (real OpenAI-compatible judge)

```powershell
.\.venv\Scripts\python.exe -m lm_eval run `
  --model dummy `
  --tasks agent_math `
  --limit 2 `
  --batch_size 1 `
  --agent_trace_output outputs/judge_trace.jsonl `
  --judge_model nvidia/nemotron-3.5-super-vl:free `
  --judge_base_url https://openrouter.ai/api/v1 `
  --judge_timeout 120 `
  --judge_threshold 0.7 `
  --log_samples `
  --output_path outputs/judge_out
```

Notes:
- `--judge_base_url` can be omitted if `OPENAI_BASE_URL` is set.
- `OPENAI_API_KEY` is required by `OpenAICompatibleJudge`.
- `--judge_timeout` defaults to 30s; some free models need 120s.
- For local free testing, an OpenAI-compatible local server (e.g. Ollama at `http://localhost:11434/v1`) works if the model returns judge JSON.

## Automated real-API integration test (optional)

When `.env` contains a real OpenRouter key (`OPENAI_API_KEY`) and optional `OPENAI_BASE_URL`, you can run the real cloud-boundary tests:

```powershell
# uses .env automatically (does not override already-set env vars)
.\.venv\Scripts\python.exe -m pytest tests/test_openrouter_integration.py -q
```

Notes:
- Markers: `network`, `openrouter` (select with `-m openrouter`).
- Auto-skips when the key is missing/placeholder, when `SKIP_OPENROUTER_TESTS=1`, or on transient OpenRouter errors (429/5xx/timeout/rate limit).
- Override the judge model with `OPENROUTER_JUDGE_MODEL` (default: `nvidia/nemotron-3.5-super-vl:free`).
- These tests exercise the real OpenAI-compatible judge path; they do not run a cloud evaluated model (the evaluated model is a local deterministic dummy) to keep cost/latency bounded.

## Cloud smoke: free OpenRouter models (verified 2026-12-18)

The same free model acted as both the evaluated agent model and the judge. All three runs produced consistent `exact_match` and `judge_score`:

| Model | Task | `exact_match` | `judge_score` |
|---|---|---:|---:|
| `nvidia/nemotron-3.5-super-vl:free` | `agent_math` | 0.6667 | 0.6667 |
| `nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free` | `agent_doc_qa` | 1.0 | 1.0 |
| `recursive/flint-v1.1:free` | `agent_math` | 0.5 | 0.5 (needs `--judge_timeout 120`) |

Full-cloud command (Phase 2 + Phase 3 in one run):

```powershell
.\.venv\Scripts\python.exe -m lm_eval run `
  --model openai-completions `
  --model_args "model=nvidia/nemotron-3.5-super-vl:free,base_url=https://openrouter.ai/api/v1/completions,tokenizer_backend=None" `
  --tasks agent_math `
  --limit 3 `
  --batch_size 1 `
  --agent_trace_output outputs/phase23_cloud_nv_super_vl.jsonl `
  --judge_model nvidia/nemotron-3.5-super-vl:free `
  --judge_base_url https://openrouter.ai/api/v1 `
  --judge_timeout 120 `
  --judge_threshold 0.7 `
  --log_samples `
  --output_path outputs/phase23_cloud_nv_super_vl
```

Why `openai-completions` + `tokenizer_backend=None`:
- Agent tasks build plain-string prompts via `render_prompt()`, which is incompatible with `--apply_chat_template` / `openai-chat-completions` (that path asserts the messages are a chat list).
- OpenRouter supports the legacy `/v1/completions` endpoint, and `tokenizer_backend=None` avoids needing `tiktoken` or a HuggingFace tokenizer.
- `tenacity` is required by API models (`pip install tenacity`, already installed in the project venv).

Models excluded by testing:
- `google/gemma-4-*:free` — region not supported by Google AI Studio / rate limited.
- `~z-ai/glm-latest:free` — upstream 429 on the judge endpoint.
- `nvidia/nemotron-3-ultra-550b-a55b:free` — slow; returned a non-choices error payload after timeout.
- `nvidia/nemotron-3.5-lightning:free` — reasoning model; `text` was empty within `max_gen_toks=128`.
- `scaledown/toolcall*:free` — require a non-empty `tools` array; plain judge prompts return 400.

Results summary: `outputs/cloud_llm_smoke_summary.md`.

## Trace JSONL fields (Phase 3)

Each JSONL line includes:
- `schema_version`, `run_id`, `task_name`, `task_id`, `doc_id`, `model_name`
- `trace` (step records), `final_answer`
- `task_score` (canonical) and `score` (legacy alias)
- `judge` (nullable): `score`, `passed`, `threshold`, `comment`, `raw_response`, `meta`
- `extra`
