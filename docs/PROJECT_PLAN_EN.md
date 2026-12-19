# AI Agent Automated Evaluation Platform — Project Plan (English Version)

## 1. Project Overview

Based on `lm-evaluation-harness` (EleutherAI) with custom modifications, this project builds a regression evaluation and Continuous Integration (CI) platform for AI Agents.  
Core goal: Make AI Agents not just "runnable" but also "quantifiable, traceable, and regression-blockable".

Target career direction: AI Engineer, Agent Engineer, LLM Application Engineer, Algorithm Engineer.

---

## 2. Core Function Modules

| Module | Function | Purpose |
|--------|----------|---------|
| **Agent Task Set** | Custom multi-step Agent tasks (e.g., web navigation, code fixing, API orchestration) | Tests whether Agents can actually "do work", not just single-turn QA |
| **Tool Sandbox** | Provides web search, code execution, calculator tools for Agent invocation | Enables Agents to interact with the external world |
| **Trace Recorder** | Records every Agent step: thought → tool call → observation → result | Enables replay and root-cause localization of failures |
| **LLM-as-Judge** | Strong model scores Agent trajectories (0~1) and writes comments | Solves "only know right/wrong, don't know where it went wrong" |
| **Mem0 Memory** | Mem0 open-source + Qdrant/PostgreSQL, stores Agent experience and mistakes | Similar tasks can retrieve past memory, avoid repeating errors |
| **Long-term Memory Regression Detection** | Z-Score and continuous downward trend detection on historical score sequences, identifies gradual Agent capability degradation | Complements PR baseline comparison blind spots, detects long-term capability drift |
| **Context Management** | Short-term sliding-window Trace, long-term Top-K retrieval, Prompt dynamic Token budget | Prevents multi-step reasoning and memory retrieval from causing Prompt overflow / context explosion |
| **CI Integration** | GitHub Actions auto-triggers evaluation, posts report on PR, blocks regression | "Change code once, test once", prevents silent capability regression |
| **Dashboard** | Streamlit visualization: model comparison, score trends, token cost | Helps team compare models and make release decisions |

---

## 3. Phase Breakdown & Timeline

Total effort: ~80–110 hours (15–20 hours per Phase, estimated 5–6 Phases; not tied to calendar weeks)

> Naming: this plan uses **Phase** as the delivery unit, not calendar weeks.

### Phase 1: Environment Setup + Original Harness Run
- Create GitHub repo, Fork `lm-evaluation-harness`
- Setup Python 3.12 virtual environment + pip mirror
- Run original single-turn evaluation task locally
- Understand `Task` base class and evaluation flow

### Phase 2: Custom Agent Tasks
- Implement `AgentTask` base class (state machine: pending → thinking → calling → observing → finished)
- Develop tool set (WebSearch, CodeExec, Calculator)
- Implement 2–3 business-relevant evaluation tasks (e.g., medical literature search, code fix, API orchestration)
- Write unit tests for tasks

### Phase 3: LLM-as-Judge + Trace System
- Design `Trace` data structure, record full answer trajectory
- Connect domestic LLM API (Alibaba Bailian, Zhipu, Moonshot, etc.) as LLM-as-Judge
- Integrate Judge into evaluation flow, support threshold judgment (e.g., score < 0.7 = fail)

### Phase 4: Mem0 Long/Short-term Memory Integration
- Deploy Qdrant + PostgreSQL (Docker Compose)
- Initialize Mem0 open-source (self-hosted backend, no reliance on Mem0 cloud API)
- Integrate short-term memory (SQLite records current Trace)
- Write key trajectories into Mem0 long-term memory after task completion
- Retrieve relevant memories from Mem0 before evaluation and inject into prompt (Few-shot)

### Phase 5: GitHub Actions CI Integration
- Design baseline comparison logic (main vs PR branch)
- Write custom GitHub Action
- Configure workflow file, trigger on PR
- Implement auto-post evaluation report to PR
- Implement capability regression blocking logic
- Integrate long-term memory regression detection script (`scripts/check_regression.py`), comparing Z-Score and continuous downward trend of the last N scores

### Phase 6: Visualization Dashboard + Documentation + Open Source Operations
- Streamlit dashboard: model comparison, memory hit rate, trace replay
- Write README + architecture diagram (including memory architecture)
- Contribution guide, Issue templates, Release v0.1.0
- Submit PR to upstream (new Chinese Agent tasks)

---

## 4. Recommended Tech Stack

| Layer | Recommended Choice | Notes |
|-------|-------------------|-------|
| Language | Python 3.12 | 3.13 may lack wheels for some deps, 3.12 is most stable |
| Agent Orchestration | LangGraph / Custom DAG | Multi-step reasoning orchestration |
| Evaluation Engine | lm-evaluation-harness (modified) | Extend `Task` class |
| Judge | Domestic LLM with OpenAI-compatible API | No reliance on OpenAI official API |
| Tool/Sandbox | Docker / Restricted subprocess | E2B/Daytona not recommended (unstable in China) |
| CI/CD | GitHub Actions | Custom Action |
| Vector DB | Qdrant / Chroma | For Mem0 |
| Relational DB | PostgreSQL | Mem0 relational backend |
| Visualization | Streamlit | Quick dashboard |

---

## 5. Context Management & Context Explosion Prevention

AI Agent evaluation involves multi-step reasoning (Thought → Tool → Observation) and long-term memory retrieval, which easily leads to Prompt overflow and model context window saturation (Context Explosion). This project adopts a **three-layer defense** strategy:

### 5.1 Short-term Memory Layer: Sliding Window + Importance Compression

- **Sliding window**: Keep only the most recent N steps (default 6–8 steps) of Trace; older steps are compressed into a one-line summary (e.g., "Tools used: WebSearch, CodeExec; 5 steps executed").
- **Key step protection**: Current task question, System instruction, and the last observation result are highest priority and never truncated.
- **Implementation class**: `ShortTermMemory`, providing `add(step)`, `get_context(last_n)`, and `summarize_old_steps()` methods.

### 5.2 Long-term Memory Layer: Mem0 Top-K + Similarity Threshold + Domain Filtering

- **Top-K limit**: `memory.search()` returns at most 3–5 most relevant memories, not all.
- **Similarity threshold**: Discard memories with similarity below 0.7 to avoid noise interference.
- **Metadata filtering**: Retrieve only same-domain memories (e.g., `domain="award_search"`) to reduce cross-domain redundancy.
- **Summary compression**: Each memory keeps only the core sentence (first 150 characters), not the full long Trace.

### 5.3 Prompt Construction Layer: Dynamic Token Budget + Priority Truncation

- Allocate a total Token budget for the Prompt (e.g., 4000 Tokens).
- Add content in priority order: System instruction > Current task question > Short-term memory > Long-term memory.
- When exceeding budget, skip/truncate from the lowest priority upward, ensuring key instructions are preserved.
- Optional: Pair with large context-window models (e.g., Qwen2.5 128K, GLM-4 128K).

### 5.4 Integration Example (in `construct_requests`)

```python
def construct_requests(self, doc, ctx, **kwargs):
    short_ctx = self.short_term.get_context(last_n=6)
    old_summary = self.short_term.summarize_old_steps(keep_last=3)
    long_ctx = self.retrieve_memories(doc["question"], self.user_id)
    
    messages = build_agent_prompt(
        system_instruction="You are a web navigation Agent...",
        task_question=f"Task: {doc['question']}",
        short_term_ctx=f"{old_summary}\n{short_ctx}",
        long_term_memories=long_ctx,
        max_total_tokens=4000
    )
    return Instance(request_type="generate_until", doc=doc, arguments=(messages,), idx=0)
```

---

## 6. Long-term Memory-Based Agent Capability Regression Detection

### 6.1 Why Regression Detection Is Needed

Existing CI baseline comparison only detects sudden regressions ("current PR vs main branch snapshot"), but cannot answer **"Is the Agent's capability slowly degrading over time?"** (e.g., cumulative small changes causing performance drift). Regression detection based on Mem0 long-term memory stores every evaluation score into the vector database, builds a time series, and identifies early signs of gradual degradation.

### 6.2 Core Principle

After each Agent completes a task, write the following metadata into Mem0 via `memory.add()`:

| Field | Example | Purpose |
|-------|---------|---------|
| `task_name` | `web_nav_001` | Aligns same task type |
| `task_version` | `v1` | Distinguishes whether the task itself became harder (trend resets on version change) |
| `score` | `0.82` | LLM-as-Judge score, core metric for regression detection |
| `success` | `true` | Secondary indicator |
| `timestamp` | `2026-12-15T10:00:00Z` | Builds time series |
| `model_version` | `qwen-max-2026-12` | Excludes model-side variables |

### 6.3 Detection Algorithm (Z-Score + Continuous Downward Trend)

Implemented in `src/memory/regression_detector.py`:

1. **History retrieval**: Use `memory.search()` or `memory.get_all()` to retrieve the most recent N scores (default N=5) for the same `task_name` + same `task_version`.
2. **Cold start protection**: If historical samples `< 2`, return `is_regression = False` and skip detection.
3. **Z-Score detection**: Compute historical mean μ and standard deviation σ. If `z = (current_score - μ) / σ < -2.0`, flag as significant regression.
4. **Continuous downward trend**: If the last 3 scores are strictly decreasing (`s1 > s2 > s3`), also flag as regression.
5. **Zero variance case**: If historical scores are identical, any drop is considered regression.

### 6.4 Comparison with Existing Baseline Comparison (Two Complementary Dimensions)

| Detection Dimension | Existing CI Baseline Comparison | New Scheme: Long-term Memory Trend Detection |
|---------------------|---------------------------------|---------------------------------------------|
| Comparison target | Current PR vs main branch snapshot | Current vs last N runs of itself |
| Detects what | Sudden regression from single code change | Gradual drift, cumulative degradation |
| Use case | Pre-merge gate | Periodic health check (e.g., daily/weekly auto-run) |
| False positive risk | Low (same task, same data) | Medium (must exclude task difficulty changes via `task_version`) |

**Recommendation**: Use both in parallel. Baseline comparison handles PR-level gating; long-term memory trend handles capability health checks.

### 6.5 Integration into GitHub Actions

In `.github/workflows/agent-eval.yml`, add a step:

```yaml
- name: Detect capability regression (based on long-term memory)
  run: |
    python scripts/check_regression.py \
      --task ${{ steps.eval.outputs.task_name }} \
      --score ${{ steps.eval.outputs.score }} \
      --task-version v1
  env:
    MEMORY_DB_URL: ${{ secrets.MEMORY_DB_URL }}
- name: Block if regression detected
  if: steps.regression.outputs.is_regression == 'true'
  run: |
    echo "Agent capability regression detected, rejecting merge"
    exit 1
```

### 6.6 Three Pitfalls to Solve

| Pitfall | Solution |
|---------|----------|
| Task itself became harder, score drop is not Agent regression | Record `task_version` in metadata; only compare scores from the same task version. Bump version when task changes, trend restarts. |
| Cold start (no history on first run) | Skip detection if historical samples `< 2`; enable after sufficient data accumulation. |
| Tested model itself changed (e.g., API version change) | Add `model_version` to metadata; only compare scores from the same model version, or mark in report "Model changed, trend for reference only". |

---

## 7. Environment Setup Steps (Windows + Python 3.12)

```powershell
# 1. Enter project directory
cd C:\Users\fyf08\OneDrive\Desktop\CODE\lm-evaluation-harness

# 2. Create Python 3.12 virtual environment
python3.12 -m venv .venv

# 3. Activate virtual environment
.venv\Scripts\Activate.ps1

# 4. Configure pip mirror (China acceleration)
# Create C:\Users\fyf08\pip\pip.ini
[global]
index-url = https://pypi.tuna.tsinghua.edu.cn/simple
trusted-host = pypi.tuna.tsinghua.edu.cn

# 5. Install dependencies
pip install -e .

# 6. Verify
lm-eval --help
```

---

## 8. Resume Writing (Suggested)

> **AI Agent Continuous Evaluation Platform (Open Source, GitHub: github.com/yourname/agent-eval-harness)**  
> Modified EleutherAI lm-evaluation-harness to build a regression evaluation and CI platform for AI Agents. Supports multi-step tool-use tasks, LLM-as-Judge process scoring, answer trajectory recording, Mem0 long-term memory, context explosion prevention, and long-term memory-based capability regression detection; integrated with GitHub Actions for PR-level automatic evaluation and regression blocking.  
> Tech Stack: Python, lm-evaluation-harness, GitHub Actions, Docker, PostgreSQL, LLM API, Mem0, Qdrant.

---

## 9. Risks & Mitigation

| Risk | Mitigation |
|------|------------|
| Cannot access GitHub / PyPI directly in China | Configure pip mirror, use proxy for GitHub |
| OpenAI / Claude API not directly accessible | Use domestic LLM compatible APIs (Alibaba Bailian, Zhipu, etc.) |
| Python 3.13 dependency missing | Use Python 3.12 as main development environment |
| Docker Hub image pull slow | Configure Docker mirror accelerator (Aliyun, etc.) |
| E2B/Daytona overseas SaaS unavailable | Self-host Docker code sandbox, or use domestic cloud functions |

---

## 10. Notes (from environment setup and local end-to-end verification)

The following points were validated by running the local demo `scripts/local_demo_eval.py` and are recommended to be followed in future implementation:

1. **`Instance.metadata.repeats` must not be `None`**  
   `evaluator.evaluate()` executes `[req] * req.repeats`; if `repeats` is `None` it raises `TypeError: can't multiply sequence by non-int of type 'NoneType'`. When constructing `Instance`, always pass `metadata=(task_name, doc_id, repeats)` with an integer (usually `1`).

2. **Return numeric metrics only from `process_results`**  
   Aggregation (e.g. `mean`) is applied to values returned for each document. Mixing strings like `prediction`/`target` into the returned metric dict will cause `TypeError: unsupported operand type(s) for +: 'int' and 'str'`. If you need to keep text for debugging/logging, put it into `log_samples`/result records instead of the metric dict.

3. **Network/download constraints and offline verification**  
   The original `hf + gpt2 + hellaswag` flow requires downloading model weights and datasets from Hugging Face Hub. If offline, first verify the pipeline with a custom local `Task` + `DummyLM` calling `simple_evaluate`, then re-run the original flow once network/mirror is available (note: some HF mirrors may not proxy model file downloads).

4. **Default `num_fewshot` override behavior**  
   Logs like `Overwriting default num_fewshot of ... from None to 0` are normal in the evaluator flow; if you want fewshot, explicitly pass `num_fewshot` and implement `fewshot_docs()`/`fewshot_context()` logic.

5. **Caching**  
   `Task.build_all_requests()` supports `cache_requests`. Cache keys depend on parameters (e.g. `num_fewshot`, chat template). When iterating on prompts/templates, consider clearing or rebuilding caches.

6. **Windows PowerShell Unicode output**  
   Printing non-ASCII in some PowerShell/console encodings may cause encoding issues. Prefer ASCII in scripts/logs during early development, or explicitly handle stdout encoding.

---

## 11. Conflict/overlap check against the current codebase (conclusion)

Based on a repository scan (excluding `.venv`/`.git`):

| Planned item (from the plan) | Current state | Conclusion |
|---|---|---|
| `src/memory/regression_detector.py` (example path in Section 6.3) | No top-level `src/`; no `regression_detector.py`, no `check_regression.py` (`lm_eval/memory/*` landed in Phase 2, see 13.8) | **No conflict; not implemented**. Prefer placing code in the existing layout (e.g. `scripts/check_regression.py`, or a module under `lm_eval/` such as `lm_eval/utils/regression.py`). |
| `scripts/check_regression.py` (Sections 5/6 examples) | No such file under `scripts/` (existing: `regression.py`, `build_benchmark.py`, etc.) | **No conflict; not implemented**. If added, avoid name collision with `scripts/regression.py` (e.g. `scripts/check_longterm_regression.py`) and document intent. |
| `AgentTask` base class (Sections 3, Phase 2) | Implemented at `lm_eval/api/agent_task.py` (see 13.8) | **Completed in Phase 2**; keep using this path instead of adding a new top-level module. |
| `ShortTermMemory`, sliding window/compression (Section 5.1) | Minimal implementation at `lm_eval/memory/short_term.py` (see 13.8) | **Completed in Phase 2**; Mem0/Qdrant integration remains Phase 4. |
| Mem0 + Qdrant/PostgreSQL integration (Phases 4/5) | No deps in `pyproject.toml`, no code | **No conflict; not implemented**. Add optional extras in `pyproject.toml` when introducing, and watch dependency/version conflicts. |
| `scripts/local_demo_eval.py` (offline demo added during this work) | Exists; used to verify pipeline offline | **No conflict**; can stay as Phase 1 artifact (optionally move later to `examples/` or `tests/` per repo conventions). |

**Layout recommendation (align with current repo, avoid “plan says `src/` but repo has none”):**
- Evaluation/agent extensions: prefer inside the `lm_eval` package (e.g. `lm_eval/tasks/agent_*`, `lm_eval/memory/*`).
- Standalone scripts: put under `scripts/`.
- Docs: `docs/`.
- Introducing a `src/` layout would require changes to `pyproject.toml` (`tool.setuptools.packages.find`) and is not recommended as an ad-hoc step.

---

## 12. Next steps (updated)

1. Phase 1 wrap-up (optional): with network/proxy or a usable HF mirror, re-run `lm-eval run --model hf --model_args pretrained=gpt2 --tasks hellaswag --limit 10` and record results alongside the local `scripts/local_demo_eval.py` flow.
2. Phase 2 completed: `AgentTask` lives at `lm_eval/api/agent_task.py` and follows Section 10 notes (especially `Instance.repeats` and numeric-only `process_results`); see 13.8.
3. Phase 3: 14.1 (Judge/Trace schema scaffolding), 14.2/14.4 (optional trace persistence, CLI/config plumbing, judge integration), and 14.8 (regression tests, cloud smoke, usage docs) are committed and pushed (`9ac05bb7`, `10f3c489`, `4f53368d`). Long-term regression detection remains in Phase 5.

---

## 13. Phase 2 Kickoff Checklist (actionable)

### 13.1 Directories and file placement (align with current repo)
- **Agent base class** (choose one, stay consistent):
  - `lm_eval/api/agent_task.py` (recommended: close to `Task` abstractions and `Instance` reuse)
  - or `lm_eval/tasks/agent_task_base.py` (more task-implementation oriented)
- **Tool sandbox / tool set**:
  - `lm_eval/tools/__init__.py`
  - `lm_eval/tools/calculator.py` (safe arithmetic/expression evaluation; avoid unrestricted `eval`)
  - `lm_eval/tools/code_exec.py` (restricted `subprocess`/temp dir; **do not** run arbitrary `exec` without controls; add timeouts and output truncation)
  - `lm_eval/tools/web_search.py` (may start as a stub/offline corpus lookup; no hard dependency on real network in Phase 2)
  - (optional) `lm_eval/tools/base.py` to define a common interface such as `Tool.run(input) -> dict`, error shape, timeout policy
- **Example Agent tasks** (under `lm_eval/tasks/`, e.g.):
  - `lm_eval/tasks/agent_demo/` or `agent_medsearch/`, `agent_codefix/`, `agent_apiorch/`
  - Each should include at least: `*.yaml` (if config-based) and Python modules if custom logic is needed
- **Unit tests**:
  - `tests/test_agent_task_base.py` (state machine, `construct_requests` producing `Instance`, `repeats` defaults, etc.)
  - `tests/test_tools_*.py` (I/O, timeouts, error handling)
  - `tests/test_agent_tasks_*.py` (small/offline assertions for 2–3 example tasks)

> Note: the repo currently has **no** `src/` directory. Do not add `src/` unless you also update `pyproject.toml` (`tool.setuptools.packages.find`).

### 13.2 Minimal `AgentTask` design (suggested)
- **Inheritance**: `class AgentTask(Task)` to stay consistent with the existing lifecycle (`download`/`build_all_requests`/`construct_requests`/`process_results`/`aggregation`).
- **State machine (conceptual)**: document trajectory phases `pending → thinking → calling(tool) → observing → ... → finished`.  
  In Phase 2, prioritize **structured trajectory data** and **reproducible prompt assembly**; a full ReAct execution loop is optional, but reserve fields/hooks for it.
- **Suggested core fields/methods** (names flexible):
  - Config: `tool_names`, `max_steps`, `stop_keywords`, etc., via `TaskConfig`/YAML
  - Trajectory item (dataclass or dict, standardized):  
    `{ "step": int, "state": "pending|thinking|calling|observing|finished", "thought": str, "tool_call": {...}|None, "observation": str|None, "final": str|None }`
  - Suggested methods:
    - `init_trace(self, doc) -> list[dict]`
    - `render_prompt(self, doc, trace, step_budget_info=None) -> str|list[dict]`
    - `parse_model_output(self, text: str) -> dict`
    - `step_once(self, doc, trace, lm_or_tool_router) -> list[dict]` (generate → optionally run tool → append observation → update state). **Note**: standard `lm-eval` request scheduling is typically batch-oriented; Phase 2 may choose an **offline replay** or **single-step generate + scripted tool simulation** path and document the tradeoff.
    - `is_finished(self, trace) -> bool`
- **Compatibility with `Task` (must follow Section 10)**:
  - Every `Instance` from `construct_requests` must include `metadata=(task_name, doc_id, repeats)` with integer `repeats` (default `1`).
  - `process_results` must return **numeric metrics only**; put traces/logs into `log_samples` or separate artifacts, not into aggregated metric dicts.

### 13.3 Tool set (Phase 2 minimum)
- **Calculator**: safe parsing/evaluation; no unsafe `eval` of arbitrary code; unit tests for invalid input.
- **CodeExec**: working dir restrictions, timeouts (e.g. 2–10s configurable), truncated output; return shape like `{ "stdout", "stderr", "exit_code", "timed_out" }`; document Windows/Linux differences.
- **WebSearch**: Phase 2 may be an injectible stub backed by local JSON/CSV to mirror a real search API; avoid network dependence in CI.

### 13.4 Example tasks (suggest 2–3, prefer offline-first)
1. **Q&A + Calculator**: requires intermediate computation via `calculator` (or simulated tool calls in traces) before final answer.
2. **Local document retrieval Q&A (simulated WebSearch/local corpus)**: retrieve snippets then answer; easy to test offline.
3. **(Optional) small code-fix task**: short buggy snippet + description → fixed code; validate with `code_exec` assertions carefully sandboxed.

Each task should provide a few sample docs (inline YAML or task dir), clear `doc_to_text`/ground truth fields, and numeric scoring in `process_results`.

### 13.5 Suggested unit tests
- `AgentTask`: instantiation, `init_trace` shape, robust `parse_model_output`, forced stop at `max_steps`.
- Tools: happy path, invalid inputs, timeout/error branches (mocks where useful).
- Lightweight end-to-end: run one example task with `DummyLM`/fixed-output LM via `simple_evaluate` (`bootstrap_iters=0`), assert numeric metrics exist and no string fields are aggregated.

### 13.6 Local validation commands (examples)
```powershell
.venv\Scripts\python.exe -m pytest tests\test_agent_task_base.py -v
.venv\Scripts\python.exe -m pytest tests\test_tools_calculator.py -v  # adjust filename
```

### 13.7 Phase 2 Definition of Done (DoD)
- At least one runnable `AgentTask` subclass + one example task (YAML/implementation) evaluated offline with a pseudo LM through `simple_evaluate`.
- Tool set includes a tested `Calculator` and a restricted `CodeExec`; `WebSearch` has an offline/injectable implementation.
- New tests pass; any new dirs/conventions documented consistently in both `docs/PROJECT_PLAN_CN.md` and `docs/PROJECT_PLAN_EN.md`.

### 13.8 Phase 2 Progress Record (2026-12-16, supplement)

> This section records the actual deliverables at the end of Phase 2 and the mapping against the 13.7 DoD.

- **Completed / verified**
  - `AgentTask` scaffold: `lm_eval/api/agent_task.py`
    - `AgentStep` / `AgentTaskMixin` / `AgentTask(Task)` / `ConfigurableAgentTask(ConfigurableTask)`
    - Interfaces include `init_trace` / `render_prompt` / `parse_model_output` / `step_once` / `is_finished` / `construct_requests` / `process_results`
    - `construct_requests` uses `metadata=(task_name, doc_id, repeats)` with `repeats` as `int`
    - `process_results` returns numeric metrics only (`exact_match`) plus `mean` aggregation; traces never enter aggregated metrics
  - Tools: `lm_eval/tools/`
    - `base.py`: unified `Tool` / `ToolResult` interface
    - `calculator.py`: AST allowlist calculator
    - `code_exec.py`: subprocess + timeout + output truncation + basic dangerous-token denylist; explicitly documented as a restricted runner, **not** a strong sandbox
    - `web_search.py`: offline corpus stub with token scoring, no network access
  - Three offline Agent tasks, discoverable via `TaskManager` and runnable through `simple_evaluate` with a dummy LM
    - `lm_eval/tasks/agent_math/`: arithmetic questions with `FINAL:` answers
    - `lm_eval/tasks/agent_code_fix/`: code fixes validated by local stdout
    - `lm_eval/tasks/agent_doc_qa/`: offline corpus + `web_search` stub evidence injection
  - Tests (passing in `.venv`)
    - `tests/test_agent_task_scaffold.py`: `8 passed` (including boundary cases)
    - `tests/test_agent_tools.py`: `5 passed`
    - `tests/test_agent_code_fix_task.py`: `2 passed`
    - `tests/test_agent_doc_qa_task.py`: `2 passed`
    - `tests/test_trace_recorder.py`: `1 passed`
    - Combined run: `15 passed` (the local `TaskManager` scan is slow)

- **Phase 3 pre-adaptation (not a full Phase 3 delivery)**
  - `lm_eval/memory/trace_recorder.py`: JSONL trace recorder (`timestamp/run_id/task_id/model_name/task_name/trace/final_answer/score`)
  - `tests/test_trace_recorder.py`: `1 passed`
  - `scripts/export_agent_traces.py`: simplified trace export from `log_samples`; does not modify the evaluator flow
  - `scripts/demo_agent_multistep_trace.py`: offline multi-step demo (`tool_call -> observation -> FINAL`) with real observations produced by `step_once(..., tools=...)`

- **DoD mapping (13.7)**
  - ✅ Reusable `AgentTask` scaffold + 3 offline tasks (YAML/implementation), registry-discoverable and runnable via `simple_evaluate` with a dummy LM
  - ✅ Tool set includes `Calculator` / `CodeExec`, plus an offline `WebSearch` stub
  - ✅ Offline-testable with no network dependency (`TaskManager` scan is slow on first run, but evaluation completes)
  - ✅ Phase 2 tests completed and passing, including scaffold/tool/task smoke tests and boundary cases

- **Wrap-up items completed in this pass**
  - Priority 1: added `scripts/demo_agent_multistep_trace.py` to show the offline `pending -> calling -> observing -> finished` trace; 3 samples verified.
  - Priority 2: extended `tests/test_agent_task_scaffold.py` with `parse_model_output` boundary cases (empty/bad JSON/non-dict/invalid `tool_call`) and `step_once` error cases (missing field/tool exception).
  - Priority 3: added `docs/PHASE2_AGENT_EVAL_USAGE.md` with test/task/trace/demo commands and linked it from `docs/README.md`.
  - Priority 4: documented the `CodeExecTool` security boundary in `lm_eval/tools/code_exec.py` and mirrored it in the usage doc.

- **Behavior fixes**
  - `AgentTask` reads `stop_keywords` from metadata; `is_finished()` counts model steps instead of raw trace length for the `max_steps` boundary.
  - `step_once()` executes tool calls when a `tools` mapping is passed, writes `observation`, records `raw_output`, and handles unknown tools without crashing.
  - `construct_requests()` fills missing `doc_id/repeats` and validates malformed metadata shapes.

- **Current boundary / deferred work (not DoD blockers)**
  - The scaffold is still Phase 2 shaped: single-turn `generate_until` + structured trace/parsing + offline scoring; full multi-step ReAct orchestration is not wired into harness scheduling.
  - Trace recorder/export scripts exist, but automatic trace persistence in the evaluator main flow is planned for Phase 3.
  - `CodeExecTool` is only for trusted local offline fixtures; container/system-call isolation is out of scope for Phase 2.

## 14. Phase 3 Kickoff Checklist (actionable)

### 14.1 Directories and file placement (align with current repo)
- **Trace (extend Phase 2 pre-adaptation)**:
  - `lm_eval/memory/trace_recorder.py`: keep existing JSONL recording, add schema/version fields and write options
  - (optional) `lm_eval/memory/trace_schema.py`: lightweight trace record/step schema and validation (no heavy deps)
- **Judge**:
  - `lm_eval/judge/__init__.py`
  - `lm_eval/judge/base.py`: define `JudgeResult` (`score` 0~1, `passed`, `comment`, `meta`) and a common interface
  - `lm_eval/judge/openai_compatible.py`: OpenAI-compatible Chat Completions client (`base_url` / `api_key` / `model` / `timeout`)
  - (optional) `lm_eval/judge/mock.py`: MockJudge for offline tests
- **Evaluation flow integration points (careful, default behavior unchanged)**:
  - `lm_eval/evaluator.py`: add optional trace/judge args and persistence in `simple_evaluate` / `evaluate` (off by default)
  - `lm_eval/_cli/run.py`: CLI arg plumbing (trace output path, judge enable/threshold etc.); `lm_eval/__main__.py` is only an entrypoint, not the main change point
  - (optional) `lm_eval/loggers/evaluation_tracker.py`: only if alignment with existing output naming/layout is needed; do not mix trace text into aggregated results
  - Principle: no behavior change for existing tasks unless trace/judge is explicitly enabled
- **Scripts/examples**:
  - Keep `scripts/export_agent_traces.py` (offline export)
  - Add `scripts/run_agent_judge_demo.py` (or similar): score agent traces with MockJudge or a configured API
- **Tests**:
  - `tests/test_trace_schema_or_recorder.py` (or extend existing recorder tests)
  - `tests/test_judge_mock.py` / `tests/test_judge_openai_compatible.py` (HTTP mocked, no real network)
  - `tests/test_agent_trace_integration.py` (dummy LM + mock judge, verify optional trace output/scoring)

> Note: keep extensions inside `lm_eval/` and scripts under `scripts/`; do not add a top-level `src/`.

### 14.2 Trace system (Phase 3 goal: from script export to optional main-flow persistence)
- **Schema standardization (backward compatible with Phase 2)**:
  - Recommended record fields: `schema_version`, `timestamp`, `run_id`, `task_name`, `task_id`, `doc_id`, `model_name`, `trace`, `final_answer`, `task_score`, `judge` (nullable), `extra`
  - Recommended step fields reuse Phase 2: `step`, `state`, `thought`, `tool_call`, `observation`, `final`, `raw_output` (optional)
  - Compatibility: keep Phase 2 `score` readable as a legacy alias (new writes use `task_score` as canonical and also write `score`); do not break `TraceRecorder.load_traces()` / export scripts
- **Automatic main-flow persistence (off by default)**:
  - Add an optional arg in `simple_evaluate`/`evaluate` (e.g. `agent_trace_output`) to write JSONL when enabled; pass it through `lm_eval/_cli/run.py`
  - **Allow agent trace writing even when `log_samples=False`**: trace persistence is controlled independently by `agent_trace_output` (or equivalent flag), not by `log_samples`; either can be enabled alone
  - Write only agent-task samples/traces; normal tasks remain unaffected
  - Define failure policy (fail loudly by default to avoid silent trace loss; warning mode only if explicitly documented)
- **Boundary**:
  - Trace text/tool logs/judge comments must **not** enter aggregated `process_results` metrics
  - Focus on observability + export in Phase 3; do not force full multi-turn ReAct scheduling into harness
  - No semantic changes to existing tasks and no default result-shape changes unless the new feature is explicitly enabled

### 14.3 LLM-as-Judge (offline-testable, real API configurable)
- **Interface**:
  - Input: `question` / `model_answer` / `reference` (optional) / `trace` (optional) / rubric
  - Output: `score` (float 0~1), `passed` (bool by threshold), `comment` (short), `raw_response` or `meta`
- **Implementation strategy**:
  - Prefer a generic OpenAI-compatible implementation to cover domestic compatible endpoints (Alibaba Bailian/Zhipu/Moonshot etc.) without provider-specific SDKs in MVP
  - Pass `api_key`/`base_url`/`model` via env vars or CLI args; never hardcode secrets or print keys in logs
  - Handle timeout/HTTP errors/non-JSON/bad JSON/out-of-range scores with clear errors or a configurable fallback policy
- **Testing strategy**:
  - Unit tests use MockJudge / mocked HTTP; no real network in default tests
  - Real API is manual smoke only (optional)

### 14.4 Evaluation-flow integration (threshold)
- **Integration (minimal invasive)**:
  - Call judge where sample results/traces are available (e.g. after agent sample is built, before trace write), produce `judge.score` and `judge.comment`
  - Use **`judge_score`** (float 0~1, mean aggregation) as the aggregated metric; `passed` is derived from threshold and is not a default aggregated metric (can add `judge_pass_rate` later if needed)
- **Threshold and metrics**:
  - Config example: `judge_threshold=0.7` (CLI arg first; task metadata can be a later extension)
  - Document comparison rule in code/docs (recommended: `score >= threshold` passes)
  - Comments go only to trace JSONL / sample `judge` field, never to aggregation
- **Samples / trace field contract (explicit)**:
  - **Trace JSONL (`agent_trace_output`)**: keep Phase 2 top-level fields; use `task_score` as canonical task score and also write `score` as legacy alias. Add nested `judge` object:
    - `judge.score`: judge score (0~1)
    - `judge.passed`: threshold pass boolean
    - `judge.threshold`: threshold used (e.g. 0.7)
    - `judge.comment`: short comment
    - `judge.model` / `judge.meta` (optional): judge model and metadata
  - **Harness `log_samples` entries (`results["samples"]`)**: include `judge_score` as the numeric metric only (aggregated). Put full judge details in a non-metric `judge` field on the sample, e.g. `judge.comment/passed/threshold/model`, to avoid mixing text into metrics
  - `judge.score` (trace) and `judge_score` (metric/sample numeric field) must be consistent; comments never enter `process_results` / aggregation
- **Failure policy (must be explicit)**:
  - Recommended default: fail-closed when judge is enabled but call fails
  - Optional fail-open for debugging only, with explicit marking in output (not default)

### 14.5 Phase 3 test checklist
- **Trace**:
  - JSONL write/read roundtrip; new fields do not break old Phase 2 records (including legacy `score` compatibility)
  - When trace output is enabled, agent eval produces JSONL (dummy LM, no network)
  - When `log_samples=False` but `agent_trace_output` is enabled, agent trace JSONL is still written
- **Judge**:
  - MockJudge returns stable score/comment
  - OpenAI-compatible client builds requests correctly (HTTP mock)
  - Timeout/non-200/bad JSON/out-of-range score handling
- **Integration**:
  - dummy LM + mock judge runs one agent task; assert numeric metrics include `exact_match` and `judge_score`
  - Threshold boundary: `0.69 fail / 0.7 pass` (comparison rule documented in code/docs)
  - Assert judge comment does not enter aggregated metrics
- **Regression**:
  - Existing Phase 2 tests still pass
  - With trace/judge disabled by default, existing non-agent task behavior is unchanged

### 14.6 Phase 3 Definition of Done (DoD)
- Trace system can auto-persist JSONL in the main evaluation flow behind a flag, compatible with Phase 2 trace structure (including legacy `score`).
- Agent trace can be written independently when `log_samples=False` (controlled by trace output flag).
- LLM-as-Judge has a common interface and OpenAI-compatible implementation; MockJudge supports offline tests.
- Evaluation flow supports judge thresholding (default fail when `score < 0.7`) and emits numeric metric `judge_score`.
- Judge comments/trace text are not aggregated; failure policy is explicit and tested.
- New tests pass, and both `docs/PROJECT_PLAN_CN.md` and `docs/PROJECT_PLAN_EN.md` are updated.


### 14.7 Phase 3 Progress Record (2026-12-17, updated 2026-12-18)

- **14.1 (completed and pushed)**
  - Commit `9ac05bb7` (verified on `origin/main`): added `lm_eval/judge/*`, `lm_eval/memory/trace_schema.py`, `scripts/run_agent_judge_demo.py`, and 3 test files; updated `docs/PROJECT_PLAN_CN/EN.md` with Phase 3 sections 14.1-14.6.

- **14.2 Trace main-flow integration (completed and pushed: `10f3c489`)**
  - `lm_eval/memory/trace_recorder.py`: Phase 3-compatible fields (`schema_version`, canonical `task_score` + legacy `score` alias, `doc_id`, `judge`); `load_traces()` normalizes legacy Phase 2 records.
  - `lm_eval/evaluator.py` / `simple_evaluate` / `evaluate`: added optional `agent_trace_output`, `judge`, `judge_threshold`, `model_name` (default off); `agent_trace_output` is independent of `log_samples` (trace JSONL can be written when `log_samples=False`); only agent samples emit traces; trace records are gathered and written on rank 0.
  - `lm_eval/config/evaluate_config.py` + `lm_eval/_cli/run.py`: added/plumbed `--agent_trace_output`, `--judge_model`, `--judge_base_url`, `--judge_timeout`, `--judge_threshold`.
  - `lm_eval/api/agent_task.py`: aggregation declares `judge_score` (mean, higher_is_better=True) so judge-enabled runs emit numeric aggregated score.

- **14.4 Judge integration (completed and pushed: `10f3c489`; edge tests in 14.8)**
  - Evaluator can optionally call a judge on agent samples and record numeric metric `judge_score` (mean aggregation); full judge details go to sample `judge` field and trace JSONL `judge` object; `comment` is not aggregated.
  - Threshold rule is `score >= threshold` (default `0.7`); `judge_score` matches trace `judge.score`.
  - Failure policy is currently fail-closed (judge exceptions propagate; no silent swallow). No explicit fail-open mode yet (if added later, it must be documented/flagged).

- **Tests (local verification)**
  - `tests/test_trace_recorder.py tests/test_trace_schema_or_recorder.py tests/test_judge_mock.py tests/test_judge_openai_compatible.py`: `12 passed`
  - `tests/test_agent_task_scaffold.py tests/test_agent_code_fix_task.py tests/test_agent_doc_qa_task.py tests/test_agent_tools.py`: `17 passed` (TaskManager scan is slow locally)
  - `tests/test_agent_trace_integration.py`: `8 passed` (includes 14.8 regressions; see 14.8)
  - `tests/test_cli_subcommands.py -k "agent_trace or judge"`: `5 passed`

- **Current status / next (updated 2026-12-18)**
  - 14.2/14.4 code and tests are committed and pushed: `10f3c489` (verified on `origin/main`).
  - CLI end-to-end smoke is complete: independent `--agent_trace_output` persistence and real OpenAI-compatible judge calls (local mock HTTP + OpenRouter free models) both pass.
  - Fail-open is explicitly out of Phase 3 scope: judge stays fail-closed and exceptions propagate.
  - Section 14.8 test/doc additions are committed and pushed: `4f53368d` (verified on `origin/main`).


### 14.8 Phase 3 Acceptance Gap Closure (2026-12-18, local)

- **14.4/14.5 gap closure (done)**
  - Added regression coverage: when `agent_trace_output`/judge config is enabled, **non-agent tasks are not judged** and produce no agent trace records (`tests/test_agent_trace_integration.py`, including a genuine non-agent `Task` regression).
  - Added CLI wiring test: `run` builds `OpenAICompatibleJudge` and passes `agent_trace_output/judge/judge_threshold` into `simple_evaluate` (`tests/test_cli_subcommands.py`).
  - Added a local OpenAI-compatible **end-to-end smoke test** (local HTTP server + `OpenAICompatibleJudge` + `simple_evaluate`) verifying aggregated `judge_score` and trace JSONL `judge` fields.
  - Added unit coverage for judge timeout errors and for trace write failures not being silently swallowed.

- **Cloud smoke (OpenRouter free models, verified)**
  - The same free model acted as both evaluated model and judge, exercising Phase 2 (agent task) and Phase 3 (judge) end to end.
  - Working models: `nvidia/nemotron-3.5-super-vl:free` (`agent_math`, `exact_match`/`judge_score` both 0.6667), `nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free` (`agent_doc_qa`, both 1.0), `recursive/flint-v1.1:free` (`agent_math`, both 0.5, needs `--judge_timeout 120`).
  - Phase 2 evaluated model uses `openai-completions` + `tokenizer_backend=None` (OpenRouter supports `/v1/completions`); judge uses `OpenAICompatibleJudge` + `/v1/chat/completions`.
  - Excluded: `google/gemma-4-*:free` (region restriction / rate limit), `~z-ai/glm-latest:free` (upstream 429), `nvidia/nemotron-3-ultra-550b-a55b:free` (non-choices error payload after timeout), `nvidia/nemotron-3.5-lightning:free` (reasoning model, empty `text` within `max_gen_toks=128`).
  - Summary: `outputs/cloud_llm_smoke_summary.md`; see `docs/PHASE3_TRACE_JUDGE_USAGE.md` for commands.

- **Verification (passed)**
  - `pytest tests/test_trace_recorder.py tests/test_trace_schema_or_recorder.py tests/test_judge_mock.py tests/test_judge_openai_compatible.py -q` (12 passed)
  - `pytest tests/test_agent_trace_integration.py tests/test_cli_subcommands.py -k "agent_trace or judge or wires_judge_and_agent_trace" -q` (13 passed, 86 deselected)
  - `pytest tests/test_judge_openai_compatible.py tests/test_agent_trace_integration.py tests/test_trace_recorder.py tests/test_trace_schema_or_recorder.py tests/test_judge_mock.py -q` (20 passed)
  - `pytest tests/test_agent_task_scaffold.py tests/test_agent_code_fix_task.py tests/test_agent_doc_qa_task.py tests/test_agent_tools.py -q` (17 passed, Phase 2 regression)
  - `pytest tests/test_openrouter_integration.py -q` (2 passed, real OpenRouter; reads `.env`/env `OPENAI_API_KEY`; auto-skips on missing/placeholder key or transient rate limits)

- **Remaining boundaries (explicit)**
  - Judge stays **fail-closed** (exceptions propagate); no fail-open mode in Phase 3. `passed` is not a default aggregate metric.
  - Real cloud smoke/integration tests can run via OpenRouter config in `.env` (`tests/test_openrouter_integration.py`, `network/openrouter` markers); they auto-skip when the key is missing/placeholder or on transient rate-limit/timeout errors, so CI without a key is not blocked. Local mock HTTP tests remain.
  - Full multi-turn ReAct orchestration, Mem0/Qdrant, CI regression gating and dashboards are out of Phase 3 scope.
