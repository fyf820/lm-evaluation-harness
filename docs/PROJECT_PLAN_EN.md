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
3. Next Phase 3: trace integration and LLM-as-Judge; long-term regression detection remains in Phase 5, starting with local JSON/CSV history via `scripts/check_regression.py`.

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
