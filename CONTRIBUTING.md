# Contributing to AI Agent Evaluation Platform (Phase 1-6)

Welcome and thank you for your interest in contributing! This repository extends
`lm-evaluation-harness` (EleutherAI) into an **AI Agent regression evaluation and
Continuous Integration (CI) platform**. We welcome contributions and feedback.

> 本项目的贡献指南。欢迎提交 Issue 和 PR。请先阅读本文档。

## Table of Contents

1. [Project Overview](#project-overview)
2. [How to Contribute](#how-to-contribute)
3. [Development Environment Setup](#development-environment-setup)
4. [Code Style](#code-style)
5. [Testing Requirements](#testing-requirements)
6. [Commit Message Conventions](#commit-message-conventions)
7. [Pull Request Process](#pull-request-process)
8. [Contributor License Agreement](#contributor-license-agreement)
9. [Issue Templates](#issue-templates)
10. [Phase Roadmap](#phase-roadmap)

---

## Project Overview / 项目概述

This project provides a unified framework to test generative language models on a
large number of different evaluation tasks, extended with:

- **AgentTask** base class and multi-step Agent tasks (Phase 2)
- **Trace Recorder** and **LLM-as-Judge** (Phase 3)
- **Mem0 long/short-term memory** integration (Phase 4)
- **GitHub Actions CI** integration with baseline comparison and regression gating (Phase 5)
- **Streamlit dashboard** for model comparison, memory hit rate, and trace replay (Phase 6)

本仓库在上游 `lm-evaluation-harness` 基础上，扩展为**面向 AI Agent 的回归评测与持续集成（CI）平台**。
核心目标：让 AI Agent 不只是"能跑通"，更要"**可量化、可回溯、可阻断退步**"。

适用岗位：AI 工程师、Agent 工程师、LLM 应用工程师、算法工程师。

---

## How to Contribute / 如何贡献

### Reporting Bugs / 报告 Bug

Use the [Bug Report](.github/ISSUE_TEMPLATE/bug_report.md) issue template. Include:

- A short, clear description of the bug
- A reproducible example (the exact `lm_eval` command that triggers the error)
- Full error traceback
- Your environment (Python version, OS, relevant dependencies)
- Expected vs. actual behavior

使用 [Bug 报告模板](.github/ISSUE_TEMPLATE/bug_report.md)，包含：

- 简洁明了的错误描述
- 可复现的示例（触发错误的 `lm_eval` 命令）
- 完整的错误堆栈跟踪
- 你的环境（Python 版本、操作系统、相关依赖）
- 预期行为 vs 实际行为

### Requesting Features / 功能请求

Use the [Feature Request](.github/ISSUE_TEMPLATE/feature_request.md) issue template. Describe:

- The feature motivation and use case
- How it differs from currently supported functionality
- Optional design sketch

使用 [功能请求模板](.github/ISSUE_TEMPLATE/feature_request.md)，描述：

- 动机与使用场景
- 与当前已支持功能的区别
- 可选的设计草图

### Proposing New Agent Tasks / 提议新 Agent 任务

Use the [Task Proposal](.github/ISSUE_TEMPLATE/task_proposal.md) issue template. Describe:

- Task name and question type
- Scoring method (exact_match, judge_score, etc.)
- Offline-runnable requirement (no external API dependency)

使用 [任务提议模板](.github/ISSUE_TEMPLATE/task_proposal.md)，描述：

- 任务名与题型
- 评分方式（exact_match、judge_score 等）
- 离线可运行要求（不依赖外网 API）

---

## Development Environment Setup / 开发环境搭建

### Prerequisites / 前提条件

- Python 3.12 (recommended; 3.13 may lack wheels for some dependencies)
- Git

### Setup / 安装

```powershell
# 1. Clone the repository
git clone https://github.com/<your-org>/lm-evaluation-harness.git
cd lm-evaluation-harness

# 2. Create a Python 3.12 virtual environment
python3.12 -m venv .venv
.venv\Scripts\Activate.ps1   # Windows
# source .venv/bin/activate  # Linux/macOS

# 3. Configure pip mirror (recommended in China)
# Create ~/.pip/pip.ini or C:\Users\<you>\pip\pip.ini:
#   [global]
#   index-url = https://pypi.tuna.tsinghua.edu.cn/simple
#   trusted-host = pypi.tuna.tsinghua.edu.cn

# 4. Install the package in editable mode
pip install -e .

# 5. Install dev dependencies (for linting and testing)
pip install -e ".[dev]"

# 6. Install dashboard optional dependency (for Phase 6 Streamlit UI)
pip install -e ".[dashboard]"

# 7. Verify
lm-eval --help
```

### Verifying the Environment / 验证环境

```powershell
# Run the full test suite (network-dependent tests may be skipped without internet)
.venv\Scripts\python.exe -m pytest tests/ -q

# Run Phase 6 dashboard data-layer tests (no streamlit required)
.venv\Scripts\python.exe -m pytest tests/test_streamlit_app.py -q
```

---

## Code Style / 代码风格

This project uses [ruff](https://github.com/astral-sh/ruff) for linting, configured in
`pyproject.toml` under `[tool.ruff.lint]`.

Install and enable pre-commit:

```powershell
pip install pre-commit
pre-commit install
```

Key conventions:

- Follow the existing code style in `lm_eval/`, `scripts/`, and `tests/`
- Do **not** introduce a top-level `src/` directory; place new code under `lm_eval/`, `scripts/`, or repo-root standalone files
- Keep CLI flags minimal; prefer reusing existing flags over adding new ones
- Do not commit secrets, tokens, or real `.env` content; use GitHub Secrets / environment variables

---

## Testing Requirements / 测试要求

We use [pytest](https://docs.pytest.org/en/latest/). New features **must** come with unit tests.

Run the test suite:

```powershell
.venv\Scripts\python.exe -m pytest tests/ -q
```

Run specific Phase 6 tests:

```powershell
.venv\Scripts\python.exe -m pytest tests/test_streamlit_app.py -q
```

Guidelines:

- Every new public function or script should have corresponding unit tests
- Tests should run offline where possible (mark network-dependent tests with `network` or `openrouter` markers)
- Do not break Phase 1-5 existing tests (regression check)
- Mock external services (Mem0, Qdrant, GitHub API, judge API) in unit tests

---

## Commit Message Conventions / 提交信息规范

Use conventional commit style:

```
<type>(<scope>): <subject>
```

Examples:

- `feat(dashboard): add Streamlit model comparison page`
- `fix(memory): handle cold start in regression detection`
- `docs(readme): add Phase 6 section`
- `test(streamlit): add data-layer unit tests`

Types: `feat`, `fix`, `docs`, `test`, `refactor`, `chore`, `ci`, `build`

Scopes: `dashboard`, `memory`, `ci`, `cli`, `eval`, `readme`, `architecture`

---

## Pull Request Process / PR 流程

1. Fork the repository and create a feature branch from `main`
2. Implement your changes with unit tests and documentation updates
3. Run the test suite and ensure no regressions
4. Open a PR against `main` using the [PR template](.github/pull_request_template.md)
5. Address review comments; keep the PR focused and small
6. First-time contributors will receive a CLA confirmation request from `@CLAassistant`

1. Fork 仓库并从 `main` 创建功能分支
2. 实现更改，附带单元测试和文档更新
3. 运行测试套件，确保无回归
4. 使用 [PR 模板](.github/pull_request_template.md) 向 `main` 发起 PR
5. 回应审查意见；保持 PR 聚焦且精简
6. 首次贡献者会收到 `@CLAassistant` 的 CLA 确认请求

### PR Checklist / PR 检查清单

- [ ] Tests pass (`pytest tests/ -q` or targeted tests)
- [ ] New features include unit tests
- [ ] Documentation updated (README, docs, or plan files as appropriate)
- [ ] No secrets or tokens committed
- [ ] No top-level `src/` directory added
- [ ] `pyproject.toml` optional extras (if added) do not pollute core dependencies

---

## Contributor License Agreement / 贡献者许可协议

We ask that new contributors agree to a Contributor License Agreement affirming that the project has the rights to use your contribution. First-time pull requests will have a reply added by `@CLAassistant` containing instructions for how to confirm, and we require it before merging your PR.

我们要求新贡献者同意贡献者许可协议（CLA），确认项目有权使用你的贡献。首次 PR 会由 `@CLAassistant` 回复确认说明，合并前需要完成确认。

---

## Issue Templates / Issue 模板

The following issue templates are available under `.github/ISSUE_TEMPLATE/`:

| Template | Path | Purpose |
|----------|------|---------|
| Bug Report | `.github/ISSUE_TEMPLATE/bug_report.md` | Report bugs with reproduction steps |
| Feature Request | `.github/ISSUE_TEMPLATE/feature_request.md` | Propose new features |
| Task Proposal | `.github/ISSUE_TEMPLATE/task_proposal.md` | Propose new Agent tasks |

---

## Phase Roadmap / 阶段路线图

| Phase | Goal | Status |
|-------|------|--------|
| Phase 1 | Environment setup + original harness run | Done |
| Phase 2 | AgentTask base class + tool set + example tasks | Done |
| Phase 3 | LLM-as-Judge + trace JSONL | Done |
| Phase 4 | Mem0 long/short-term memory | Done |
| Phase 5 | GitHub Actions CI integration | Done |
| Phase 6 | Streamlit dashboard + docs + release v0.1.0 | In progress |

Detailed plans: `docs/PHASE*_PLAN.md`.

---

## Questions / 问题

Further questions can be directed to GitHub Issues or Discussions.

更多问题请通过 GitHub Issues 或 Discussions 提出。
