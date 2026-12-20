# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.1.0] - 2026-12-19

### Added

**Phase 1: Environment Setup + Original Harness Run**
- Python 3.12 virtual environment setup with pip mirror configuration
- Original `lm-evaluation-harness` single-turn evaluation tasks runnable locally
- Understanding of `Task` base class and evaluation flow

**Phase 2: Custom Agent Tasks**
- `AgentTask` base class with state machine: pending → thinking → calling → observing → finished
- Tool set: Calculator, CodeExec, WebSearch (offline stub)
- Example Agent tasks: `agent_math`, `agent_code_fix`, `agent_doc_qa`
- Unit tests for tasks and tools

**Phase 3: LLM-as-Judge + Trace System**
- `Trace` data structure recording full answer trajectory (JSONL, schema v2)
- LLM-as-Judge integration with OpenAI-compatible API (Alibaba Bailian, Zhipu, Moonshot, etc.)
- `judge_score` numeric metric (0~1, mean aggregation)
- Judge threshold judgment (default fail when score < 0.7)
- Fail-closed failure policy
- `--agent_trace_output` CLI flag for optional agent trace JSONL persistence

**Phase 4: Mem0 Long/Short-term Memory Integration**
- Short-term memory: SQLite backend (`SqliteShortTermMemory`)
- Long-term memory: Mem0 library mode + external Qdrant vector store
- Memory injection before evaluation (Few-shot style, default off)
- Memory write-back after evaluation (best_effort/strict policy)
- Metrics: `memory_hit_rate`, `memory_write_count`
- `memory_scope` isolation: task / model / run

**Phase 5: GitHub Actions CI Integration**
- Custom GitHub Action (`.github/actions/agent-eval/action.yml`)
- CI workflow (`.github/workflows/agent-eval.yml`) triggered on `pull_request`
- Baseline comparison logic (main vs PR branch) with configurable thresholds
- Long-term regression detection script (`scripts/check_longterm_regression.py`): Z-Score + continuous downward trend
- Auto-posting evaluation report to PR (Markdown)
- Capability regression blocking logic (fail-closed)

**Phase 6: Visualization Dashboard + Documentation + Release**
- Streamlit dashboard (`streamlit_app.py`): model comparison, memory hit rate, trace replay
  - Read-only data sources; no writes to `outputs/` or Mem0
  - Optional `[dashboard]` extra dependency (`streamlit`, `pandas`, `plotly`)
- README.md: project positioning, quick start, phase progress, module docs, contributing & release
- `docs/architecture.md`: system architecture, memory architecture, data flow (Mermaid diagrams)
- `CONTRIBUTING.md`: code of conduct, dev environment, code style, testing, commit conventions, PR flow
- `.github/ISSUE_TEMPLATE/`: bug_report, feature_request, task_proposal
- `.github/pull_request_template.md`
- Upstream PR documentation record (new Chinese Agent tasks: `agent_math_zh`, `agent_doc_qa_zh`) — kept as documentation, not actually submitted

### Changed

- `pyproject.toml`: version bumped to `0.1.0`
- `pyproject.toml`: added `[dashboard]` optional dependency group
- `README.md`: added AI Agent automated evaluation platform overview section (Phase 1-6)

### Removed

- None

### Deprecated

- None

### Fixed

- None

### Security

- No secrets or tokens committed to the repository; secrets injected via GitHub Secrets / environment variables

## [Unreleased]

### Added

- None

### Changed

- None

### Deprecated

- None

### Removed

- None

### Fixed

- None

### Security

- None
