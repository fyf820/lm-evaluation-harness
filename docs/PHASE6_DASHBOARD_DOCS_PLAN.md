# Phase 6 可视化看板 + 文档 + 开源运营计划 / Phase 6 Visualization Dashboard + Documentation + Open Source Operations Plan


本页仿照 `docs/PHASE5_CI_INTEGRATION_PLAN.md`，汇总 Phase 6 的待办事项、文件落点、接线点、验收标准（DoD）与验证命令。所有命令默认在仓库根目录执行并使用 `.venv`。**本文是计划（plan），所列页面/脚本/文档在实现前并不存在，验证命令需在对应 TODO 完成后才可执行。**

This page mirrors the style of the Phase 5 doc and collects the Phase 6 TODOs, file layout, integration points, definition of done (DoD), and verification commands. Commands assume the repo root and `.venv`. **This is a plan: the listed pages/scripts/docs do not exist until implemented; verification commands are executable only after their TODOs land.**

## 范围 / Scope

Phase 6 目标（对应 `docs/PROJECT_PLAN_CN.md` §3）：在 Phase 1-5（环境、AgentTask、Trace/Judge、Mem0 长短期记忆、GitHub Actions CI 基线对比与回归阻断）全部落地的基础上，交付面向团队的可视化看板、完善项目文档与开源运营材料，并完成首个版本发布。向上游 PR（新增中文 Agent 任务）保留为文档记录，不在此阶段实际提交。

Phase 6 goals (matching `docs/PROJECT_PLAN_CN.md` §3): on top of Phase 1-5 (environment, AgentTask, Trace/Judge, Mem0 long/short-term memory, GitHub Actions CI baseline comparison & regression gating), deliver a team-facing visualization dashboard, complete project documentation and open-source operations materials, and complete the first release. The upstream PR (new Chinese Agent tasks) is kept as documentation record only; it is not actually submitted in this phase.

- Streamlit 看板：模型对比、记忆命中率、轨迹回放（只读数据源，不写入、不修改现有评测行为）。
  Streamlit dashboard: model comparison, memory hit rate, trace replay (read-only data sources; no writes, no change to existing evaluation behavior).
- 编写 README + 架构图（含记忆架构：短期 SQLite、长期 Mem0/Qdrant）。
  Write README + architecture diagrams (including memory architecture: short-term SQLite, long-term Mem0/Qdrant).
- 贡献指南、Issue 模板、PR 模板。
  Contribution guide, issue templates, PR template.
- Release v0.1.0（Git tag、changelog、GitHub Release notes、pyproject.toml 版本 bump）。
  Release v0.1.0 (Git tag, changelog, GitHub Release notes, pyproject.toml version bump).
- 向上游 PR（新增中文 Agent 任务）：保留文档记录，不在此阶段实际提交 PR。
  Upstream PR (new Chinese Agent tasks): kept as documentation record only; not actually submitted in this phase.
- 不包含 Phase 7+ 的多模态扩展、多租户、云端部署、E2B/Daytona 沙箱等。
  Does not include Phase 7+ multimodal extension, multi-tenancy, cloud deployment, E2B/Daytona sandbox, etc.

## 现状与前置 / Current state and prerequisites

- Phase 1 环境已就绪：Python 3.12 `.venv`、依赖已安装、`lm-eval --help` 可用。
  Phase 1 environment ready: Python 3.12 `.venv`, dependencies installed, `lm-eval --help` works.
- Phase 2 AgentTask 已就绪：`agent_math`、`agent_code_fix`、`agent_doc_qa` 三个任务，测试全部通过。
  Phase 2 AgentTask ready: `agent_math`, `agent_code_fix`, `agent_doc_qa` tasks, all tests passed.
- Phase 3 Trace/Judge 已就绪：`lm_eval/judge/*`、`--agent_trace_output`、`judge_score`、`judge_threshold`，fail-closed 失败策略。
  Phase 3 trace/judge ready: `lm_eval/judge/*`, `--agent_trace_output`, `judge_score`, `judge_threshold`, fail-closed failure policy.
- Phase 4 Mem0 长短期记忆已就绪：`lm_eval/memory/*`、`scripts/run_agent_memory_demo.py`、`memory_hit_rate` / `memory_write_count` 指标已落地。
  Phase 4 Mem0 long/short-term memory ready: `lm_eval/memory/*`, `scripts/run_agent_memory_demo.py`, `memory_hit_rate` / `memory_write_count` metrics landed.
- Phase 5 GitHub Actions CI 已就绪：`.github/workflows/agent-eval.yml`、`.github/actions/agent-eval/action.yml`、`scripts/check_longterm_regression.py`、PR 注释与回归阻断。
  Phase 5 GitHub Actions CI ready: `.github/workflows/agent-eval.yml`, `.github/actions/agent-eval/action.yml`, `scripts/check_longterm_regression.py`, PR comment and regression gating.
- 仓库已有根目录 `README.md` 与 `docs/CONTRIBUTING.md`，但均简略，缺少架构图、阶段进展、模块详细说明。
  Root `README.md` and `docs/CONTRIBUTING.md` exist but are brief; missing architecture diagram, phase progress, detailed module docs.
- 仓库无 `src/` 目录；新增代码放 `lm_eval/`、`scripts/`、根目录独立页面文件，CI/文档配置放 `.github/`、`docs/`。
  No `src/` directory; add code under `lm_eval/`, `scripts/`, standalone page files at repo root; CI/doc config under `.github/`, `docs/`.
- 原则：Phase 6 全部能力默认只读，不修改现有非看板/文档行为；不把密钥/token 写入仓库；Streamlit 依赖作为可选 extras（`[dashboard]`），不污染核心依赖。
  Principle: all Phase 6 capabilities are read-only by default; do not modify existing non-dashboard/doc behavior; no secrets/tokens committed; Streamlit deps as optional `[dashboard]` extras, do not pollute core deps.

## 待办 1：Streamlit 可视化看板 / TODO 1: Streamlit dashboard

> 预计状态（实现前）：未开始。看板页面与依赖在实现前不存在；验证命令在 TODO 1 完成后才可执行。

- **看板入口 / Dashboard entry**
  - 新增 `streamlit_app.py`（仓库根目录），`streamlit run streamlit_app.py` 启动，本地 `http://localhost:8501` 访问。
  - 新增 `pyproject.toml` 可选依赖组：
    ```toml
    dashboard = ["streamlit>=1.30", "pandas>=2.2", "plotly>=5.20"]
    ```
    不安装 `streamlit` 到核心依赖，避免影响 Phase 1-5 无 UI 环境。
  - `streamlit_app.py`: new file at repo root, start via `streamlit run streamlit_app.py`, access `http://localhost:8501` locally.
  - Add optional extra group to `pyproject.toml`:
    ```toml
    dashboard = ["streamlit>=1.30", "pandas>=2.2", "plotly>=5.20"]
    ```
    `streamlit` not added to core deps, to avoid affecting headless Phase 1-5 environments.
- **数据源 / Data sources（只读）**
  - `outputs/` 目录下的评测结果 JSON/JSONL（`--output_path` 产物）、trace JSONL（`--agent_trace_output`）、CI 报告 JSON/Markdown（`outputs/ci_baseline_compare.json`、`scripts/gen_eval_report.py` 产物）。
  - Mem0/SQLite 历史得分（Phase 4 写入的 `task_name`、`score`、`timestamp` 等 metadata），用于绘制记忆命中率与长期得分趋势；Mem0 不可用时回退到本地 JSONL/CSV 历史文件，不阻断看板启动。
  - Read-only sources under `outputs/` (eval results JSON/JSONL from `--output_path`, trace JSONL from `--agent_trace_output`, CI report JSON/Markdown from `outputs/ci_baseline_compare.json` and `scripts/gen_eval_report.py` output).
  - Mem0/SQLite historical scores (Phase 4 written `task_name`, `score`, `timestamp` metadata, etc.) for memory hit rate and long-term score trend charts; fall back to local JSONL/CSV history when Mem0 unavailable, does not block dashboard startup.
- **页面 1：模型对比 / Page 1: Model comparison**
  - 输入：选择任务（`task_name`）、数据集版本（`task_version`）、模型（`model_name`）。
  - 图表：不同模型在同一任务上的 `exact_match` / `judge_score` / `memory_hit_rate` 对比柱状图/折线图；表格列出每个模型的得分、样本数、耗时。
  - Inputs: select task (`task_name`), dataset version (`task_version`), model (`model_name`).
  - Charts: bar/line chart comparing `exact_match` / `judge_score` / `memory_hit_rate` across models on the same task; table listing each model's score, sample count, duration.
- **页面 2：记忆命中率 / Page 2: Memory hit rate**
  - 展示 `memory_hit_rate`、`memory_write_count` 随 run 的趋势；命中/未命中分布；不同 `memory_scope`（task/model/run）下的命中率对比。
  - Show `memory_hit_rate` / `memory_write_count` trend across runs; hit/miss distribution; hit rate comparison under different `memory_scope` (task/model/run).
- **页面 3：轨迹回放 / Page 3: Trace replay**
  - 选择 trace JSONL 文件与某条 `doc_id`，回放该条的 agent 轨迹：thought → tool call → observation → final_answer，并展示关联的 `judge`（score/comment）与 `memory_hits`。
  - Select trace JSONL file and a `doc_id`, replay the agent trajectory: thought → tool call → observation → final_answer, and show associated `judge` (score/comment) and `memory_hits`.
- **脚本与测试 / Scripts and tests**
  - `tests/test_streamlit_app.py`：看板启动不报错、空数据下不崩溃、读取示例 JSONL 并渲染（可用 `streamlit.testing.v1.AppTest` 或 mock streamlit）。
  - `tests/test_streamlit_app.py`: dashboard starts without error, does not crash on empty data, reads example JSONL and renders (use `streamlit.testing.v1.AppTest` or mock streamlit).

## 待办 2：README + 架构图 / TODO 2: README and architecture diagrams

- **README（根目录 `README.md`）完善 / README (root `README.md`) improvement**
  - 项目一句定位（面向 AI Agent 的回归评测与持续集成平台）、适用岗位、核心功能模块列表（对照 `docs/PROJECT_PLAN_CN.md` §2 表格）。
  - 快速开始：环境准备（Python 3.12 + `.venv` + pip 镜像）、离线跑通 3 个 agent 任务命令、启动 Streamlit 看板命令。
  - 阶段进展：Phase 1-6 各自目标与当前状态（已完成/进行中/计划中），指向各 `docs/PHASE*_PLAN.md`。
  - 模块说明：Agent 考题集、工具沙箱、Trace Recorder、LLM-as-Judge、Mem0 记忆、CI 集成、Streamlit 看板，各对应代码路径。
  - 贡献与发布：如何提 Issue/PR、Release 规范、向上游 PR 的说明（保留为文档记录，不实际提交）。
  - One-sentence positioning (regression eval + CI platform for AI Agents), applicable roles, core module list (per `docs/PROJECT_PLAN_CN.md` §2 table).
  - Quick start: env setup (Python 3.12 + `.venv` + pip mirror), offline run of 3 agent tasks commands, launch Streamlit dashboard command.
  - Phase progress: Phase 1-6 goals and current status (done/in-progress/planned), links to each `docs/PHASE*_PLAN.md`.
  - Module docs: Agent task set, tool sandbox, Trace Recorder, LLM-as-Judge, Mem0 memory, CI integration, Streamlit dashboard, with code paths.
  - Contributing & release: how to file Issue/PR, release conventions, upstream PR notes (kept as documentation record; not actually submitted).
- **架构图 / Architecture diagrams**
  - 新增 `docs/architecture.md`，使用 Mermaid 图表：
    - 总体架构：评测引擎 → AgentTask → Trace Recorder → LLM-as-Judge → Mem0（短期 SQLite + 长期 Qdrant） → CI 基线对比/回归阻断 → Streamlit 看板。
    - 记忆架构：评测前检索注入（Few-shot）→ 评测后写回关键轨迹 → 退步检测（Z-Score + 连续下降）。
    - 数据流：doc → construct_requests → 模型输出 → trace 记录 → judge 打分 → 结果聚合 → 输出 JSON/JSONL → 看板读取。
  - 图表以 Mermaid 代码块形式保存在 `.md` 中，方便版本控制与 diff；不新增二进制图片（如可选，可再补 `docs/assets/architecture.png`）。
  - New `docs/architecture.md` with Mermaid diagrams:
    - Overall architecture: eval engine → AgentTask → Trace Recorder → LLM-as-Judge → Mem0 (short-term SQLite + long-term Qdrant) → CI baseline comparison/regression gating → Streamlit dashboard.
    - Memory architecture: pre-eval retrieval & injection (few-shot) → post-eval write-back of key trajectories → regression detection (Z-Score + continuous drop).
    - Data flow: doc → construct_requests → model output → trace record → judge scoring → result aggregation → JSON/JSONL output → dashboard reads.
  - Diagrams kept as Mermaid code blocks in `.md` for version control/diff friendliness; optionally add `docs/assets/architecture.png` later.

## 待办 3：贡献指南 + Issue 模板 / TODO 3: Contributing guide and issue templates

- **贡献指南 / Contribution guide**
  - 根目录新增/同步 `CONTRIBUTING.md`（可基于现有 `docs/CONTRIBUTING.md` 扩展）：行为准则、开发环境搭建、代码风格（ruff/black 或项目已有约定）、提交信息规范、测试要求（新增功能必须配单元测试）、PR 流程。
  - Add/sync root `CONTRIBUTING.md` (extend existing `docs/CONTRIBUTING.md`): code of conduct, dev environment setup, code style (project conventions), commit message conventions, testing requirements (new features must come with unit tests), PR flow.
- **Issue 模板 / Issue templates**
  - 新增 `.github/ISSUE_TEMPLATE/bug_report.md`：Bug 复现步骤、环境信息、预期 vs 实际行为。
  - 新增 `.github/ISSUE_TEMPLATE/feature_request.md`：功能动机、设计草案、优先级。
  - 新增 `.github/ISSUE_TEMPLATE/task_proposal.md`：新 Agent 任务提议（任务名、题型、评分方式、离线可运行性）。
  - Add `.github/ISSUE_TEMPLATE/bug_report.md`: reproduction steps, env info, expected vs actual behavior.
  - Add `.github/ISSUE_TEMPLATE/feature_request.md`: feature motivation, design draft, priority.
  - Add `.github/ISSUE_TEMPLATE/task_proposal.md`: new Agent task proposal (task name, question type, scoring method, offline-runnable).
- **PR 模板 / PR template**
  - 新增 `.github/pull_request_template.md`：关联 Issue、变更摘要、测试覆盖、文档同步、破坏性变更说明。
  - Add `.github/pull_request_template.md`: linked issue, change summary, test coverage, doc sync, breaking changes.

## 待办 4：Release v0.1.0 / TODO 4: Release v0.1.0

- **版本 bump / Version bump**
  - `pyproject.toml` 版本从当前版本 bump 至 `0.1.0`；保持与现有构建配置一致（不新增 `src/` 布局，无需改 `tool.setuptools.packages.find`）。
  - Bump `pyproject.toml` version to `0.1.0`; keep consistent with existing build config (no `src/` layout, no change to `tool.setuptools.packages.find`).
- **Changelog / Changelog**
  - 新增/同步 `CHANGELOG.md`（或在 GitHub Release notes 中）：按 Phase 列出 v0.1.0 含的功能（Phase 1-6 各模块），突变更与向下兼容性说明。
  - Add/sync `CHANGELOG.md` (or GitHub Release notes): list v0.1.0 features by Phase (Phase 1-6 modules), breaking changes & backward-compatibility notes.
- **Git tag 与 GitHub Release / Git tag & GitHub Release**
  - 打 tag `v0.1.0`，发布 GitHub Release，附 Release notes（新增功能、已知问题、升级提示）；不附含敏感信息的 asset。
  - Tag `v0.1.0`, publish GitHub Release with Release notes (new features, known issues, upgrade hints); no asset containing sensitive info.

## 待办 5：向上游 PR 准备（文档记录，不实际提交） / TODO 5: Upstream PR preparation (documentation record, not submitted)

- **选题与实现 / Topic and implementation**
  - 基于现有 `agent_math` / `agent_doc_qa` 脚手架，新增中文版本（如 `agent_math_zh`、`agent_doc_qa_zh`），使用中文题目与中文评分提示，保持离线可运行（不依赖外网 API）。相关任务文件及提交规范说明保留在仓库中，作为向上游贡献的文档记录。
  - Based on existing `agent_math` / `agent_doc_qa` scaffold, add Chinese versions (e.g. `agent_math_zh`, `agent_doc_qa_zh`), using Chinese questions and Chinese scoring prompts, keeping offline-runnable (no external API dependency). Related task files and submission convention notes are kept in the repository as documentation record for future upstream contribution.
- **上游贡献说明 / Upstream contribution notes（不实际提交 PR / not actually submitted）**
  - 记录遵循 `lm-evaluation-harness` 上游贡献规范（YAML 任务定义或 Python 实现、单元测试、README、LICENSE 兼容性），向上游提 PR 的流程说明；PR 描述中说明任务来源、适用场景、评分方式。本阶段不发起真实 PR。
  - Document `lm-evaluation-harness` upstream contribution conventions (YAML task definition or Python impl, unit tests, README, license compatibility) and the PR submission flow; PR description explains task origin, use cases, scoring method. No actual PR is initiated in this phase.
- **不在本仓库合并上游代码 / No upstream merge into this repo**
  - Phase 6 不自动拉取/合并上游主干代码到本仓库（避免版本分叉混乱），后续手动同步。
  - Phase 6 does not auto-fetch/merge upstream main into this repo (avoid version-fork confusion), manual sync later.

## CLI / Config / CLI 和配置

Phase 6 主要交付看板页面与文档，不新增供 `lm-eval run` 的 CLI 参数；如需本地启动看板，直接使用 `streamlit run`：

Phase 6 mainly delivers dashboard pages and docs, with no new CLI parameters for `lm-eval run`; to launch the dashboard locally, use `streamlit run` directly:

- `streamlit_app.py`：不新增 Phase 6 专用 CLI flag（保持 Streamlit 原生参数，如 `--server.port`、`--server.headless`）。
  `streamlit_app.py`: no new Phase 6-specific CLI flags (keep Streamlit native params, e.g. `--server.port`, `--server.headless`).
- `pyproject.toml`：新增 `[dashboard]` 可选依赖组（见 TODO 1）；不修改核心依赖。
  `pyproject.toml`: add `[dashboard]` optional extra group (see TODO 1); do not modify core deps.
- `lm_eval/_cli/run.py`、`lm_eval/config/evaluate_config.py`：不做改动。
  `lm_eval/_cli/run.py`, `lm_eval/config/evaluate_config.py`: no changes.

## 测试清单 / Test checklist

- [ ] `tests/test_streamlit_app.py`：看板启动不报错、空数据下不崩溃、读取示例 JSONL 并渲染三个页面（模型对比、记忆命中率、轨迹回放）。
  `tests/test_streamlit_app.py`: dashboard starts without error, does not crash on empty data, reads example JSONL and renders three pages (model comparison, memory hit rate, trace replay).
- [ ] `README.md` 包含快速开始、阶段进展、模块说明、贡献与发布章节；无占位符或 "TODO" 未填写。
  `README.md` contains quick start, phase progress, module docs, contributing & release sections; no placeholders or unfilled "TODO".
- [ ] `docs/architecture.md` 包含总体架构、记忆架构、数据流三个 Mermaid 图表。
  `docs/architecture.md` contains overall architecture, memory architecture, data flow Mermaid diagrams.
- [ ] `.github/ISSUE_TEMPLATE/{bug_report,feature_request,task_proposal}.md` 与 `.github/pull_request_template.md` 均存在且可被 GitHub 识别。
  `.github/ISSUE_TEMPLATE/{bug_report,feature_request,task_proposal}.md` and `.github/pull_request_template.md` exist and are recognized by GitHub.
- [ ] `CONTRIBUTING.md`（根目录）存在并涵盖行为准则、环境搭建、代码风格、提交信息、测试要求、PR 流程。
  Root `CONTRIBUTING.md` exists and covers code of conduct, env setup, code style, commit messages, testing requirements, PR flow.
- [ ] Git tag `v0.1.0` 已打，GitHub Release notes 已发布，`pyproject.toml` 版本为 `0.1.0`。
  Git tag `v0.1.0` created, GitHub Release notes published, `pyproject.toml` version is `0.1.0`.
- [ ] 向上游 PR 文档记录：中文 Agent 任务文件及提交规范说明保留在仓库中，作为向上游贡献的文档记录；本阶段不实际提交 PR。
  Upstream PR documentation record: Chinese Agent task files and submission convention notes kept in the repository as documentation record for future upstream contribution; no actual PR submitted in this phase.
- [ ] 回归：Phase 1-5 原有测试全部通过；`pytest tests/ -q` 无新增失败（受网络限制时可仅运行定向测试）。
  Regression: Phase 1-5 existing tests all pass; `pytest tests/ -q` no new failures (under network limits, run targeted tests only).
- [ ] 不新增 `src/`，不把密钥/token 写入仓库；Streamlit 依赖仅在 `[dashboard]` extra 中。
  No `src/` added; no secrets/tokens committed; Streamlit deps only in `[dashboard]` extra.

## 验证命令 / Verification commands

安装看板可选依赖 / Install dashboard optional deps:

```powershell
\.venv\Scripts\python.exe -m pip install -e ".[dashboard]"
```

启动看板 / Launch dashboard:

```powershell
\.venv\Scripts\python.exe -m streamlit run streamlit_app.py --server.port 8501 --server.headless true
```

运行看板测试 / Run dashboard tests:

```powershell
\.venv\Scripts\python.exe -m pytest tests/test_streamlit_app.py -q
\.venv\Scripts\python.exe -m pytest tests/ -q
```

本地离线评测产出看板数据（供看板读取）/ Local offline eval to produce dashboard data:

```powershell
\.venv\Scripts\python.exe -m lm_eval run `
  --model dummy `
  --tasks agent_math,agent_code_fix,agent_doc_qa `
  --limit 3 `
  --batch_size 1 `
  --agent_trace_output outputs/phase6_trace_demo.jsonl `
  --log_samples `
  --output_path outputs/phase6_eval_out
```

## 完成定义 / Definition of done (DoD)

- [ ] `streamlit_app.py` 可启动，三个页面（模型对比、记忆命中率、轨迹回放）均可渲染，读取 `outputs/` 下示例数据不崩溃。
- [ ] `pyproject.toml` 新增 `[dashboard]` 可选依赖组，核心依赖未污染。
- [ ] 根目录 `README.md` 完善：定位、快速开始、阶段进展、模块说明、贡献与发布。
- [ ] `docs/architecture.md` 包含总体架构、记忆架构、数据流三个 Mermaid 图表。
- [ ] `.github/ISSUE_TEMPLATE/{bug_report,feature_request,task_proposal}.md` 与 `.github/pull_request_template.md` 存在。
- [ ] 根目录 `CONTRIBUTING.md` 存在并完整。
- [ ] Git tag `v0.1.0` 已打，GitHub Release v0.1.0 已发布，`pyproject.toml` 版本为 `0.1.0`，`CHANGELOG.md` 已同步。
- [ ] 向上游 PR 文档记录：中文 Agent 任务文件及提交规范说明保留在仓库中，作为向上游贡献的文档记录；本阶段不实际提交 PR。
- [ ] `tests/test_streamlit_app.py` 通过；Phase 1-5 原有测试通过（回归）。
- [ ] 不新增 `src/`，不把密钥/token 写入仓库；`docs/PROJECT_PLAN_CN.md` 与 `docs/PROJECT_PLAN_EN.md` 同步更新 Phase 6 状态。

## 已知风险与约束 / Known risks and constraints

- Streamlit 依赖较重（`streamlit`、`pandas`、`plotly`），国内环境若 PyPI 不可直连需配置 pip 镜像源；此为基础设施问题，不影响计划逻辑本身。
  Streamlit deps are heavy (`streamlit`, `pandas`, `plotly`); in China if PyPI is unreachable, configure pip mirror; infrastructure issue, does not affect plan logic itself.
- 看板为只读数据源，不写入 `outputs/` 或 Mem0，避免与 Phase 4/5 的写回逻辑冲突；如未来需在看板内触发重新评测，需单独设计写入路径与并发控制。
  Dashboard is read-only data source, does not write to `outputs/` or Mem0, to avoid conflicts with Phase 4/5 write-back logic; if future need to trigger re-eval from dashboard, design write path and concurrency control separately.
- 向上游 PR（保留为文档记录，不实际提交）：如未来决定向 `lm-evaluation-harness` 提交新增中文 Agent 任务，需遵循上游审核标准与 CLA（如有），合并时间不受本仓库控制；本阶段仅保留相关文档记录，不发起真实 PR，也不自动合并上游主干。
  Upstream PR (kept as documentation record; not actually submitted): if decided later to submit new Chinese Agent tasks to `lm-evaluation-harness`, follow upstream review standards and CLA (if any); merge timeline not controlled by this repo. This phase only keeps documentation records, does not initiate a real PR, and does not auto-merge upstream main.
- Release v0.1.0 的 tag/Release 不得包含任何密钥、token 或 `.env` 真实内容；检查 asset 与 Release notes。
  Release v0.1.0 tag/Release must not contain any secrets, tokens, or real `.env` content; check assets and Release notes.
- Mermaid 渲染依赖查看平台（GitHub 支持 Mermaid，本地 VS Code 需扩展），若平台不渲染则退化为可读的文本描述。
  Mermaid rendering depends on viewer platform (GitHub supports Mermaid, local VS Code needs extension); if not rendered, falls back to readable text description.
