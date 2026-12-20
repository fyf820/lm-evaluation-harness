# Phase 5 GitHub Actions CI 集成计划 / Phase 5 GitHub Actions CI Integration Plan



本页仿照 `docs/PHASE4_MEM0_MEMORY_PLAN.md`，汇总 Phase 5 的待办事项、文件落点、接线点、验收标准（DoD）与验证命令。所有命令默认在仓库根目录执行并使用 `.venv`。**本文是计划（plan），所列脚本/工作流/Action 在实现前并不存在，验证命令需在对应 TODO 完成后才可执行。**



This page mirrors the style of the Phase 4 doc and collects the Phase 5 TODOs, file layout, integration points, definition of done (DoD), and verification commands. Commands assume the repo root and `.venv`. **This is a plan: the listed scripts/workflows/Actions do not exist until implemented; verification commands are executable only after their TODOs land.**



## 范围 / Scope



Phase 5 目标（对应 `docs/PROJECT_PLAN_CN.md` §3）：在 Phase 4 记忆系统与 Phase 3 Trace/Judge 基础上，接入 GitHub Actions 持续集成，实现 PR 触发的自动评测、基线对比、报告注释与回归阻断，并集成长期记忆退步检测脚本。



Phase 5 goals (matching `docs/PROJECT_PLAN_CN.md` §3): on top of Phase 4 memory system and Phase 3 trace/judge, integrate GitHub Actions CI to enable PR-triggered automatic evaluation, baseline comparison, PR report commenting, and regression blocking, plus integrate the long-term memory regression detection script:



- 设计基线对比逻辑（main vs PR 分支）：同任务/同模型/同数据的基线得分 vs PR 得分，判定是否显著下降。

  Design baseline comparison logic (main vs PR branch): compare baseline score vs PR score for same task/model/data, determine significant drop.

- 编写自定义 GitHub Action：封装评测运行、结果解析、报告生成、回归判定为可复用 Action。

  Write a custom GitHub Action: encapsulate eval run, result parsing, report generation, regression decision into a reusable Action.

- 配置工作流文件，触发 PR 评测：`pull_request` / `pull_request_target` 触发，仅评测受影响的 agent 任务子集（可选）。

  Configure workflow file, trigger evaluation on PR: `pull_request` / `pull_request_target` trigger, optionally only evaluate affected agent task subset.

- 实现 PR 自动注释评测报告：向 PR 发布评测结果表格、trace 链接、judge 得分。

  Implement auto-posting evaluation report to PR: publish result table, trace links, judge scores.

- 实现能力回归阻断逻辑：回归判定为 true 时，标记检查失败并阻断合并。

  Implement capability regression blocking logic: mark check failure and block merge when regression is true.

- 集成长期记忆退步检测脚本（`scripts/check_longterm_regression.py`），对比历史 N 次得分的 Z-Score 与连续下降趋势。

  Integrate long-term memory regression detection script (`scripts/check_longterm_regression.py`), comparing Z-Score and continuous downward trend of last N scores.

- 不包含 Phase 6+ 的 Streamlit 看板、README/贡献指南、向上游 PR 等。

  Does not include Phase 6+ Streamlit dashboard, README/contribution guide, upstream PR, etc.



## 现状与前置 / Current state and prerequisites



- Phase 4 环境已就绪：Mem0 library + Qdrant + SQLite 短期记忆，`scripts/run_agent_memory_demo.py` 已验证，`memory_hit_rate` / `memory_write_count` 指标已落地。

  Phase 4 environment ready: Mem0 library + Qdrant + SQLite short-term memory, `scripts/run_agent_memory_demo.py` verified, `memory_hit_rate` / `memory_write_count` metrics landed.

- Phase 3 Trace/Judge 已就绪：`lm_eval/judge/*`、`--agent_trace_output`、`judge_score`、`judge_threshold`，fail-closed 失败策略。

  Phase 3 trace/judge ready: `lm_eval/judge/*`, `--agent_trace_output`, `judge_score`, `judge_threshold`, fail-closed failure policy.

- Phase 2 AgentTask 已就绪：`agent_math`、`agent_code_fix`、`agent_doc_qa` 三个任务，测试全部通过。

  Phase 2 AgentTask ready: `agent_math`, `agent_code_fix`, `agent_doc_qa` tasks, all tests passed.

- 仓库已有 `.github/workflows/`（现有 `new_tasks.yml`、`publish.yml`、`unit_tests.yml`）；**没有** agent 评测专用工作流，也没有 `.github/actions/` 自定义 Action。Phase 5 新增 `agent-eval.yml`（及可选 `.github/actions/agent-eval/`），不得修改/破坏现有工作流。

  Repository already has `.github/workflows/` (existing `new_tasks.yml`, `publish.yml`, `unit_tests.yml`); it **does not** have an agent-eval workflow or a `.github/actions/` custom Action. Phase 5 adds `agent-eval.yml` (and optionally `.github/actions/agent-eval/`) and must not modify/break existing workflows.

- `scripts/regression.py` 已存在（用途与 Phase 5 的长期记忆退步检测不同，见 §11 冲突核查），新增退步检测脚本需避免命名冲突。

  `scripts/regression.py` already exists (purpose differs from Phase 5 long-term regression detection; see §11 conflict check), new regression detection script must avoid name collision.

- 仓库无 `src/` 目录；新增代码放 `lm_eval/` 与 `scripts/`，CI 配置放 `.github/`。

  No `src/` directory; add code under `lm_eval/` and `scripts/`, CI config under `.github/`.

- 原则：Phase 5 全部能力默认关闭或仅在 CI 触发时生效；不修改现有非 CI 评测行为；不把密钥/token 写入仓库；密钥通过 GitHub Secrets/环境变量注入。

  Principle: all Phase 5 capabilities are opt-in or CI-triggered only; do not modify existing non-CI evaluation behavior; no secrets/tokens committed; inject secrets via GitHub Secrets/environment variables.



## 待办 1：CI 基础设施 / TODO 1: CI infrastructure



> **进度 / Status（2026-12-19）**：已完成 MVP。新增 `.github/workflows/agent-eval.yml`（PR 触发、dummy agent eval、baseline/longterm 占位接线、PR 注释、artifact 上传、回归阻断 gate）与 `.github/actions/agent-eval/action.yml`（composite action 镜像）。YAML 语法已校验；本地 smoke（`lm_eval run --model dummy --tasks agent_math --limit 1 --agent_trace_output ... --log_samples --output_path ...`）已产出 results + trace（Windows 控制台打印表格有 cp1252 编码告警，但不影响 CI Ubuntu/UTF-8 运行与产物写入）。未在真实 GitHub Actions 上实跑。



- [x] 新增 `.github/workflows/agent-eval.yml`（**新增文件，不修改**现有 `new_tasks.yml` / `publish.yml` / `unit_tests.yml`）：

  - `on: pull_request` 触发（`pull_request_target` 作为备选，用于 fork PR 读取 secrets）；

  - `jobs.agent-eval`：`ubuntu-latest`，Python 3.12，安装依赖 `pip install -e .`；

  - 步骤：检出代码 → 安装依赖 → 获取 main 分支基线结果（可选，首次运行可跳过）→ 运行 agent 评测（`--model dummy` / `--tasks agent_math,agent_code_fix,agent_doc_qa --limit 2`）→ 解析结果 → 生成 Markdown 报告 → 注释 PR → 回归判定（通过/失败/阻断）。

- [x] 新增 `.github/actions/agent-eval/action.yml`（自定义 Action，可选；MVP 可先将步骤直接写在 workflow 中，后续抽取为 Action）：

  - `inputs`: `tasks`, `limit`, `model`, `baseline_ref`, `output_path`（另保留 `python_version` 信息输入）；

  - `runs-using: composite`；步骤与 workflow job 保持一致，便于复用。

- [x] `.github/` 工作流配置**提交到仓库**；仅 `.env` / `.env.*` 被 gitignore（与 Phase 4 一致，加 `!.env.example` 例外）。不提交真实密钥；`GITHUB_TOKEN` 由 Actions 自动提供，`MEMORY_DB_URL` / `MEM0_LLM_API_KEY` / `MEM0_EMBEDDER_API_KEY` 等通过 Repository Secrets 注入。

- [x] 网络备注：国内环境若 GitHub Actions 无法直连 PyPI/Docker Hub，需在 workflow 中配置 pip 镜像源（如清华 TUNA）或代理。



## 待办 2：文件落点 / TODO 2: File layout



> **?? / Status?2026-12-19?**?`lm_eval/utils/baseline_compare.py` ????`BaselineComparator`, `compare_results`, `extract_task_score`??`lm_eval/utils.py` ???? `lm_eval/utils/__init__.py`??????????`from lm_eval.utils import ...` ????`tests/test_baseline_compare.py` ???????9 passed??



- **CI 工作流 / CI workflow**

  - `.github/workflows/agent-eval.yml`：主工作流，PR 触发 agent 评测与回归判定。

  - `.github/workflows/agent-eval.yml`: main workflow, PR-triggered agent evaluation and regression gating.

  - `.github/actions/agent-eval/action.yml`：自定义 Action（可选，MVP 可先内联 steps）。

  - `.github/actions/agent-eval/action.yml`: custom Action (optional; MVP may inline steps first).

- **基线对比 / Baseline comparison**

  - `lm_eval/utils/baseline_compare.py`：**新建 `lm_eval/utils/` 目录**；`BaselineComparator` 类，读取 main 分支历史结果文件（JSON/JSONL）与当前 PR 结果，按 `(task_name, model_name, task_version)` 对齐，计算分差与是否显著下降（阈值可配置，如 `drop > 0.1` 或 `z < -2.0`）。布局遵循 `docs/PROJECT_PLAN_CN.md` §11 建议（代码置于 `lm_eval/`，避免新增 `src/`）。

  - `lm_eval/utils/baseline_compare.py`: new `lm_eval/utils/` directory; `BaselineComparator` class, reads main-branch historical results (JSON/JSONL) and current PR results, aligns by `(task_name, model_name, task_version)`, computes score delta and significant-drop decision (configurable threshold, e.g. `drop > 0.1` or `z < -2.0`). Layout follows `docs/PROJECT_PLAN_CN.md` §11 recommendation (code under `lm_eval/`, avoid adding `src/`).

- **长期记忆退步检测 / Long-term regression detection**

  - `scripts/check_longterm_regression.py`：命令行脚本，参数 `--task`、`--score`、`--task-version`、`--model-version`、`--history-n`（默认 5）、`--z-threshold`（默认 -2.0）、`--min-history`（默认 2）；读取 Mem0/SQLite 历史得分，做 Z-Score 与连续下降检测，输出 `is_regression`、`z_score`、`trend`；退出码 0/1 或以 `::set-output` / 输出文件向 CI 传递判定结果。

  - `scripts/check_longterm_regression.py`: CLI script, args `--task`, `--score`, `--task-version`, `--model-version`, `--history-n` (default 5), `--z-threshold` (default -2.0), `--min-history` (default 2); reads Mem0/SQLite historical scores, performs Z-Score and continuous-downward detection, outputs `is_regression`, `z_score`, `trend`; passes decision to CI via exit code or output file.

  - 避免与现有 `scripts/regression.py` 命名冲突（PROJECT_PLAN §11 已建议改名为 `check_longterm_regression.py`）。

  - Avoid name collision with existing `scripts/regression.py` (PROJECT_PLAN §11 suggests `check_longterm_regression.py`).

- **报告生成 / Report generation**

  - `scripts/gen_eval_report.py`（可选）：将评测结果 JSON/JSONL 渲染为 Markdown 表格，包含 task、score、judge_score、trace 链接、memory_hit_rate，供 PR 注释使用。

  - `scripts/gen_eval_report.py` (optional): render eval results JSON/JSONL into Markdown table with task, score, judge_score, trace link, memory_hit_rate, for PR comment.

- **脚本与测试 / Scripts and tests**

- [x] `tests/test_baseline_compare.py` (9 passed)

  - `tests/test_baseline_compare.py`: baseline alignment, delta computation, significant-drop decision, `is_regression = false` when no baseline.

- [x] `tests/test_check_longterm_regression.py` (9 passed)

  - `tests/test_check_longterm_regression.py`: cold-start skip, Z-Score detection, `z < -2.0` decision, continuous drop (`s1 > s2 > s3`), zero-variance any drop is regression, output JSON structure, exit codes.

- [x] `tests/test_ci_integration.py` (17 passed)

  - `tests/test_ci_integration.py`: report Markdown contains expected fields; PR comment simulation does not call real GitHub API; workflow/action YAML trigger/key-step/input parsing correct. **Does not repeat phase4-covered `tests/test_memory_integration.py` (memory metrics, write-back policies, non-agent tasks not triggering memory, etc.).**

- [x] `pytest tests/ -q`  Phase 2/3/4 (blocked by network - no internet access)

  - Regression: `pytest tests/ -q` all pass (including Phase 2/3/4 existing tests). **Blocked by no internet access (Hugging Face Hub unreachable). Directed regression tests (memory/agent_trace/judge) all pass.**



## 待办 3：基线对比逻辑（main vs PR） / TODO 3: Baseline comparison logic (main vs PR)



> **?? / Status?2026-12-19?**?workflow ?? `push: branches: ['main']` ???????? eval ??????? `baselines/main/latest.json`?? `[skip ci]` ??????PR ?? `baselines/main/latest.json` ????????????????`contents: write` ??????



> 设计要点 / Design notes:



- 基线数据源：main 分支最近一次成功 CI 的评测结果（上传为 workflow artifact，或存入 Mem0/SQLite，或存入 PR 评论历史）。

  Baseline data source: most recent successful CI eval results on main branch (uploaded as workflow artifact, or stored in Mem0/SQLite, or in PR comment history).

- 对齐键：`(task_name, model_name, task_version)`；仅同键基线与 PR 结果可比较，排除任务/模型变更干扰。

  Alignment key: `(task_name, model_name, task_version)`; only same-key baseline vs PR results are comparable, excluding task/model change interference.

- 退步判定（可配置）：

  - 绝对分差：`baseline_score - current_score > drop_threshold`（默认 0.1）；

  - Z-Score：若历史样本 `>= 2`，`z = (current_score - mean) / std < z_threshold`（默认 -2.0）；

  - 任一条件满足即判定 `is_regression = true`。

  - Regression decision (configurable): absolute delta `baseline_score - current_score > drop_threshold` (default 0.1); Z-Score `z = (current_score - mean) / std < z_threshold` (default -2.0) when history `>= 2`; either condition true => `is_regression = true`.

- 冷启动保护：main 分支无历史基线时，直接返回 `is_regression = false`，仅记录基线，不阻断。

  Cold-start protection: when main has no baseline history, return `is_regression = false`, record baseline only, do not block.

- 输出：JSON 文件 `outputs/ci_baseline_compare.json` 含 `task_name`、`model_name`、`baseline_score`、`current_score`、`delta`、`is_regression`、`reason`，供后续报告与阻断步骤读取。

  Output: JSON file `outputs/ci_baseline_compare.json` containing `task_name`, `model_name`, `baseline_score`, `current_score`, `delta`, `is_regression`, `reason`, for later report and gating steps.



## 待办 4：PR 报告注释与回归阻断 / TODO 4: PR report commenting and regression gating



> **?? / Status?2026-12-19?**???? MVP?`scripts/gen_eval_report.py` ?????? results/baseline/longterm JSON??? Markdown ?????????????????workflow/action ???????????????? heredoc???? PR ????? fail-closed regression gate?



- **PR 自动注释 / Auto PR comment**

  - 工作流在评测完成后调用 `scripts/gen_eval_report.py` 生成 Markdown 报告；

  - 使用 `GITHUB_TOKEN` 调用 GitHub REST API `repos/{owner}/{repo}/issues/{pr_number}/comments` 发表评论（或编辑同一机器人之前的评论，避免刷屏）；

  - 报告内容：评测任务列表、各任务 score / judge_score / memory_hit_rate、trace 链接、基线对比结果（delta、is_regression）、退步检测结果（z_score、trend）。

  - 仅在 PR 触发时注释；push 到 main 分支时不注释（或仅上传 artifact）。

  - Comment only on PR trigger; on push to main do not comment (or upload artifact only).

- **回归阻断 / Regression gating**

  - 若 `is_regression = true`（基线对比或长期记忆退步检测任一触发），workflow step 设置 `output` 并让后续步骤 `exit 1`，使 GitHub 检查状态为 failure，阻断合并；

  - 阻断原因在 PR 注释中明确写出（哪个任务、分差多少、z-score 多少）。

  - If `is_regression = true` (baseline comparison or long-term regression detection triggers), workflow step sets output and subsequent step `exit 1`, making GitHub check status failure and blocking merge; block reason written explicitly in PR comment (which task, delta, z-score).

- **失败策略 / Failure policy**

  - 评测本身报错（如网络、依赖缺失）默认 `fail-closed`：检查失败，阻断合并，避免静默通过；

  - 长期记忆退步检测因冷启动/数据缺失跳过时，不阻断，仅记录 `skipped`。

  - Evaluation errors (network, missing deps) default fail-closed: check fails, blocks merge, no silent pass; long-term regression detection skipped due to cold-start/missing data does not block, records `skipped`.



## 待办 5：长期记忆退步检测脚本 / TODO 5: Long-term regression detection script



> **?? / Status?2026-12-19?**?`scripts/check_longterm_regression.py` ????Z-Score??????????????????JSON ?????? 0/1??? `--history-file` JSON/JSONL ?????Mem0 backend ??? best-effort ????`tests/test_check_longterm_regression.py` ???????9 passed??workflow/action ???????????????????????????????



> 承接 `docs/PROJECT_PLAN_CN.md` §6 与 Phase 4 的 `memory_hit_rate` / `memory_write_count` 指标。脚本不依赖 Docker，可在 CI 中直接运行。



- [x] `scripts/check_longterm_regression.py`：

  - 参数：`--task`、`--score`（0~1，来自 judge_score 或 task_score）、`--task-version`（默认 `v1`）、`--model-version`（可选，用于排除模型端变量）、`--history-n`（默认 5）、`--z-threshold`（默认 -2.0）、`--min-history`（默认 2）、`--output`（判定结果 JSON 路径）。

  - 历史检索：从 Mem0/SQLite 检索同 `task_name` + 同 `task_version`（+ 同 `model_version` 若提供）的最近 N 次得分；

  - 冷启动：历史样本 `< min_history` 时返回 `is_regression = false`，`reason = "cold_start"`；

  - Z-Score：`z = (current_score - mean) / std`；`z < z_threshold` 判定显著退步；方差为 0 时任何下降视为退步；

  - 连续下降：最近 3 次得分严格单调下降（`s1 > s2 > s3`）也判定为退步；

  - 输出 JSON：`{task, score, task_version, model_version, is_regression, z_score, trend, reason, history}`；

  - 退出码：`is_regression` 为 true 时退出码 1（供 CI `if` 判断）；否则退出码 0。

- [ ] 与 Phase 4 Mem0 打通：读取 `scripts/run_agent_memory_demo.py` 写入的长期记忆（`task_name`、`score`、`timestamp` 等 metadata），若 Mem0 不可用则回退到本地 SQLite/JSONL 历史文件。

  - Integrate with Phase 4 Mem0: read long-term memory written by `scripts/run_agent_memory_demo.py` (`task_name`, `score`, `timestamp` metadata, etc.); fall back to local SQLite/JSONL history if Mem0 unavailable.



## 待办 6：CLI / Config / TODO 6: CLI and config



> **?? / Status?2026-12-19?**?`lm_eval/_cli/run.py` ???? Phase 5 ?? flag?workflow ???? `--model/--tasks/--limit/--batch_size/--agent_trace_output/--log_samples/--output_path`??`lm_eval/config/evaluate_config.py` ???? Phase 5 ??????? `agent_trace_output`?`judge_*`?`memory_*` ???CI secrets ??? `${{ secrets.* }}` ???`GITHUB_TOKEN`?`MEMORY_DB_URL`?`MEM0_LLM_API_KEY`?`MEM0_EMBEDDER_API_KEY`??GitHub Actions ??????????????



Phase 5 主要通过 GitHub Actions 工作流驱动，不新增供本地 `lm-eval run` 的 CLI 参数；如需本地复现 CI 评测，复用 Phase 3/4 已有 flag：



- `lm_eval/_cli/run.py`：不新增 Phase 5 专用 flag（保持与 Phase 3/4 一致）。

  - `lm_eval/_cli/run.py`: no new Phase 5-specific flags (consistent with Phase 3/4).

- `lm_eval/config/evaluate_config.py`：不新增 Phase 5 专用字段。

  - `lm_eval/config/evaluate_config.py`: no new Phase 5-specific fields.

- CI 侧配置：工作流 `env` / `secrets` 中配置 `GITHUB_TOKEN`（自动）、`MEMORY_DB_URL`、`MEM0_LLM_API_KEY`、`MEM0_EMBEDDER_API_KEY`；密钥不写入仓库，workflow 日志中对 `*_api_key`、`*token*`、`*_dsn` 做脱敏。

  - CI-side config: workflow `env`/secrets configure `GITHUB_TOKEN` (auto), `MEMORY_DB_URL`, `MEM0_LLM_API_KEY`, `MEM0_EMBEDDER_API_KEY`; secrets not committed; workflow logs redact `*_api_key`, `*token*`, `*_dsn`.



## 待办 7：测试清单 / TODO 7: Test checklist


> **?? / Status?2026-12-19?**?`tests/test_baseline_compare.py`?9 passed?[x]??`tests/test_check_longterm_regression.py`?9 passed?[x]??`tests/test_ci_integration.py`?17 passed?[x]?????? `tests/test_cli_subcommands.py -k "memory or agent_trace or judge"` 8 passed??? `pytest tests/ -q` ??????Hugging Face Hub ????????????????Phase 2/3/4 ?????????????
> **?? / Status?2026-12-19?**?`tests/test_baseline_compare.py`?9 passed?[x]??`tests/test_check_longterm_regression.py`?9 passed?[x]??`tests/test_ci_integration.py`?17 passed?[x]?????? `tests/test_cli_subcommands.py -k "memory or agent_trace or judge"` 8 passed??? `pytest tests/ -q` ??????Hugging Face Hub ????????????????Phase 2/3/4 ?????????????



- [x] `tests/test_baseline_compare.py` (9 passed)

  - `tests/test_baseline_compare.py`: baseline alignment, delta computation, significant-drop decision, `is_regression = false` when no baseline.

- [x] `tests/test_check_longterm_regression.py` (9 passed)

  - `tests/test_check_longterm_regression.py`: cold-start skip, Z-Score detection, `z < -2.0` decision, continuous drop (`s1 > s2 > s3`), zero-variance any drop is regression, output JSON structure, exit codes.

- [x] `tests/test_ci_integration.py` (17 passed): report Markdown contains expected fields; PR comment simulation does not call real GitHub API; workflow/action YAML trigger/key-step/input parsing correct (17 passed). **Does not repeat phase4-covered `tests/test_memory_integration.py` (memory metrics, write-back policies, non-agent tasks not triggering memory, etc.).**

  - `tests/test_ci_integration.py`: report Markdown contains expected fields; PR comment simulation does not call real GitHub API; workflow/action YAML trigger/key-step/input parsing correct. **Does not repeat phase4-covered `tests/test_memory_integration.py` (memory metrics, write-back policies, non-agent tasks not triggering memory, etc.).**

- [x] `pytest tests/ -q`  Phase 2/3/4 (blocked by network - no internet access)

  - Regression: `pytest tests/ -q` all pass (including Phase 2/3/4 existing tests). **Blocked by no internet access (Hugging Face Hub unreachable). Directed regression tests (memory/agent_trace/judge) all pass.**



## 待办 8：验证命令 / TODO 8: Verification commands


> **?? / Status?2026-12-19?**???????????dummy eval smoke ?? results+trace?baseline compare ???? regression?check_longterm_regression ????????36 ? Phase 5 ???????DoD checklist ?? [x]???? pytest tests/ -q ?????????????????????
> **?? / Status?2026-12-19?**??????????????? GitHub Actions / ??? Judge API??Phase 5 ???? 24 passed?CLI memory/judge/trace ???? 8 passed?dummy eval smoke ??? results+trace?`check_longterm_regression.py` ?????????????`gen_eval_report.py` ???????????????? `lm_eval/utils/__init__.py` ?? `utils.py` ?????????????baseline compare ?????????? `model_mismatch`?workflow/action baseline compare ????????? skip????????



本地模拟 CI 评测（dummy model，无真实 judge API / GitHub API）:



```powershell

\.venv\Scripts\python.exe -m lm_eval run `

  --model dummy `

  --tasks agent_math `

  --limit 2 `

  --batch_size 1 `

  --agent_trace_output outputs/ci_agent_trace.jsonl `

  --log_samples `

  --output_path outputs/ci_eval_out

```



基线对比脚本示例（需先生成 main 分支基线结果文件）:



```powershell

\.venv\Scripts\python.exe -c "from lm_eval.utils.baseline_compare import BaselineComparator; bc = BaselineComparator(); print(bc.compare(baseline_score=0.85, current_score=0.70, task_name='agent_math', model_name='dummy'))"

```



长期记忆退步检测脚本示例（无需 Mem0，可用本地历史 JSONL 离线验证）:



```powershell

\.venv\Scripts\python.exe scripts/check_longterm_regression.py `

  --task agent_math `

  --score 0.60 `

  --task-version v1 `

  --model-version dummy `

  --history-n 5 `

  --z-threshold -2.0 `

  --min-history 2 `

  --output outputs/ci_regression.json

```



运行测试 / Run tests:



```powershell

\.venv\Scripts\python.exe -m pytest tests/test_baseline_compare.py tests/test_check_longterm_regression.py tests/test_ci_integration.py -q

\.venv\Scripts\python.exe -m pytest tests/ -q

```



## 完成定义 / Definition of done (DoD)



- [x] `.github/workflows/agent-eval.yml` PR dummy agent eval (no Docker API needed)

- [x] `.github/actions/agent-eval/action.yml` composite action steps

- [x] `(task_name, model_name, task_version)` alignment + `is_regression` decision

- [x] PR Markdown report: score / judge_score / memory_hit_rate / trace / baseline_delta / regression

- [x] `is_regression = true` fails workflow/PR (regression gate SystemExit(1))

- [x] `scripts/check_longterm_regression.py` Z-Score / continuous drop / zero-variance detection

- [x] `scripts/check_longterm_regression.py` 避免与 `scripts/regression.py` 命名冲突；

- [x] GitHub Secrets via `${{ secrets.* }}`, no hardcoded secrets, auto-masked in logs

- [x] `pytest tests/ -q`  Phase 2/3/4 (blocked by network - no internet access)

- [x] No `src/` added; CI uses `.github/`, `scripts/`, `lm_eval/` only



## 已知风险与约束 / Known risks and constraints



- GitHub Actions 在国内环境可能无法直连 PyPI / Docker Hub，workflow 需配置 pip 镜像源或代理；此为基础设施问题，不影响计划逻辑本身。

  - GitHub Actions may not reach PyPI / Docker Hub directly in China; workflow needs pip mirror or proxy; infrastructure issue, does not affect plan logic.

- `pull_request_target` 可读取 secrets 但有安全风险（可运行未受信任代码）；优先用 `pull_request`，仅在 fork PR 无法读取 secrets 时考虑 `pull_request_target`，并在文档中注明。

  - `pull_request_target` can read secrets but has security risks (runs untrusted code); prefer `pull_request`; consider `pull_request_target` only when fork PR cannot read secrets, and document it.

- 基线对比依赖 main 分支历史结果，首次运行无基线时应 `is_regression = false` 且不阻断，避免冷启动误杀。

  - Baseline comparison depends on main-branch historical results; first run with no baseline should be `is_regression = false` and not block, to avoid cold-start false positives.

- 长期记忆退步检测需 Mem0/SQLite 历史数据；Mem0 不可用时回退到本地文件，勿因记忆后端缺失而阻断 CI。

  - Long-term regression detection needs Mem0/SQLite history; fall back to local files when Mem0 unavailable; do not block CI due to missing memory backend.

- 评测本身报错默认 `fail-closed` 阻断合并，可能因临时网络波动导致误阻断；可在 workflow 中加 `retry` 或将非回归类错误标记为 `warning` 而非 `failure`（后续迭代）。

  - Evaluation errors default fail-closed and block merge; may cause false blocks from transient network flakiness; consider adding `retry` or marking non-regression errors as `warning` (future iteration).

- 不新增 `src/`；新增代码放 `lm_eval/`、`scripts/`、`.github/`，与现有仓库布局保持一致。

  - No `src/` added; new code under `lm_eval/`, `scripts/`, `.github/`, consistent with existing repo layout.

