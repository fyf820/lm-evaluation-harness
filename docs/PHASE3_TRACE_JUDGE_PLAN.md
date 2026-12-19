# Phase 3 Trace 与 Judge 计划 / Phase 3 Trace and Judge Plan

本页仿照 `docs/PHASE4_MEM0_MEMORY_PLAN.md`，汇总 Phase 3 的待办事项、文件落点、验证命令与验收标准（DoD）。所有命令默认在仓库根目录执行并使用 `.venv`。

This page mirrors `docs/PHASE4_MEM0_MEMORY_PLAN.md`, collecting Phase 3 TODOs, file layout, verification commands, and definition of done (DoD). Commands assume the repo root and `.venv`.

## 范围 / Scope

Phase 3 目标（对应 `docs/PROJECT_PLAN_CN.md` §3）：在 Phase 2 AgentTask 脚手架基础上，接入 LLM-as-Judge 过程打分与可选的 agent trace JSONL 自动落盘，默认关闭、仅 agent 任务生效，不破坏现有任务评测。

Phase 3 goals (matching `docs/PROJECT_PLAN_CN.md` §3): on top of Phase 2 AgentTask scaffold, integrate LLM-as-Judge process scoring and optional agent trace JSONL auto-persistence, default off, agent tasks only, not breaking existing task evaluation:

- 设计 `Trace` 数据结构，记录完整答题轨迹。
  Design `Trace` data structure to record the full answer trajectory.
- 接入国内大模型 API（阿里百炼/智谱/月之暗面等）做 LLM-as-Judge。
  Connect domestic LLM APIs (Alibaba Bailian, Zhipu, Moonshot, etc.) as LLM-as-Judge.
- 集成 Judge 到评测流程，支持阈值判定（如 score < 0.7 判 fail）。
  Integrate Judge into evaluation flow, support threshold judgment (e.g., score < 0.7 = fail).
- Trace/Judge 默认关闭、agent 任务才生效、`judge_score` 为数值指标、`comment` 不进入聚合、失败策略为 fail-closed。
  Trace/Judge default off, agent tasks only, `judge_score` is numeric metric, `comment` not aggregated, failure policy fail-closed.
- 不包含 Phase 4+ 的 Mem0/Qdrant、长期记忆、CI 回归阻断等。
  Does not include Phase 4+ Mem0/Qdrant, long-term memory, CI regression blocking, etc.

## 现状与前置 / Current state and prerequisites

- Phase 2 环境已就绪：`AgentTask` 基类、3 个示例任务、工具集、测试均已通过。
  Phase 2 environment ready: `AgentTask` base class, 3 example tasks, tool set, tests all passed.
- `lm_eval/judge/` 已存在：`__init__.py`、`base.py`（`JudgeResult`、`Judge` 接口）、`openai_compatible.py`（OpenAI-compatible Chat Completions 客户端）、`mock.py`（`MockJudge` 离线测试）。
  `lm_eval/judge/` already exists: `__init__.py`, `base.py` (`JudgeResult`, `Judge` interface), `openai_compatible.py` (OpenAI-compatible Chat Completions client), `mock.py` (`MockJudge` for offline tests).
- `lm_eval/memory/trace_recorder.py` 已存在 JSONL trace 记录器，兼容 Phase 2 字段（`schema_version`、`task_score` 规范字段 + `score` legacy alias、`doc_id`、`judge`）。
  `lm_eval/memory/trace_recorder.py` already exists as JSONL trace recorder, compatible with Phase 2 fields (`schema_version`, canonical `task_score` + legacy `score` alias, `doc_id`, `judge`).
- `lm_eval/memory/trace_schema.py` 已存在 trace schema v2 和字段校验。
  `lm_eval/memory/trace_schema.py` already exists with trace schema v2 and field validation.
- `lm_eval/evaluator.py` 已接入 `agent_trace_output`、`judge`、`judge_threshold`、`model_name` 参数；`agent_trace_output` 独立于 `log_samples`。
  `lm_eval/evaluator.py` already integrated `agent_trace_output`, `judge`, `judge_threshold`, `model_name` parameters; `agent_trace_output` independent of `log_samples`.
- `lm_eval/api/agent_task.py`：`aggregation()` 已声明 `judge_score`（mean，higher_is_better=True）。
  `lm_eval/api/agent_task.py`: `aggregation()` already declares `judge_score` (mean, higher_is_better=True).
- `lm_eval/config/evaluate_config.py` 已有 `judge_model`、`judge_base_url`、`judge_timeout`、`judge_threshold` 字段。
  `lm_eval/config/evaluate_config.py` already has `judge_model`, `judge_base_url`, `judge_timeout`, `judge_threshold` fields.
- `lm_eval/_cli/run.py` 已有 `--agent_trace_output`、`--judge_model`、`--judge_base_url`、`--judge_timeout`、`--judge_threshold` 旗标。
  `lm_eval/_cli/run.py` already has `--agent_trace_output`, `--judge_model`, `--judge_base_url`, `--judge_timeout`, `--judge_threshold` flags.
- 已有测试：`tests/test_trace_recorder.py`、`tests/test_trace_schema_or_recorder.py`、`tests/test_judge_mock.py`、`tests/test_judge_openai_compatible.py`、`tests/test_agent_trace_integration.py`、`tests/test_cli_subcommands.py`（memory/agent_trace/judge 相关）。
  Tests already exist: `tests/test_trace_recorder.py`, `tests/test_trace_schema_or_recorder.py`, `tests/test_judge_mock.py`, `tests/test_judge_openai_compatible.py`, `tests/test_agent_trace_integration.py`, `tests/test_cli_subcommands.py` (memory/agent_trace/judge related).
- 已有脚本：`scripts/run_agent_judge_demo.py`（用 MockJudge/可配置 API 对 agent trace 做打分演示）。
  Script already exists: `scripts/run_agent_judge_demo.py` (score agent traces with MockJudge or configurable API).
- 仓库无 `src/` 目录；新增代码放 `lm_eval/` 与 `scripts/`。
  No `src/` directory; add code under `lm_eval/` and `scripts/`.
- 原则：Trace/Judge 默认关闭，仅 agent 任务生效；`judge_score` 为数值指标；`comment` 不进入聚合；失败策略为 fail-closed；不修改现有非 agent 任务逻辑。
  Principle: Trace/Judge default off, agent tasks only; `judge_score` is numeric metric; `comment` not aggregated; failure policy fail-closed; do not modify existing non-agent task logic.

## 文件落点 / File layout

- **Trace 系统 / Trace system**
  - `lm_eval/memory/trace_recorder.py`：保留现有 JSONL 记录能力，兼容 Phase 2 字段，`load_traces()` 读取旧 Phase 2 记录时自动补齐 alias。
  - `lm_eval/memory/trace_recorder.py`: keep existing JSONL recording capability, compatible with Phase 2 fields; `load_traces()` auto-completes alias when reading old Phase 2 records.
  - `lm_eval/memory/trace_schema.py`：trace schema v2 和字段校验。
  - `lm_eval/memory/trace_schema.py`: trace schema v2 and field validation.
- **Judge / Judge**
  - `lm_eval/judge/__init__.py`：导出 `Judge`、`JudgeResult`。
  - `lm_eval/judge/__init__.py`: export `Judge`, `JudgeResult`.
  - `lm_eval/judge/base.py`：`JudgeResult`（`score` 0~1、`passed`、`comment`、`meta`）与统一接口。
  - `lm_eval/judge/base.py`: `JudgeResult` (`score` 0~1, `passed`, `comment`, `meta`) and unified interface.
  - `lm_eval/judge/openai_compatible.py`：OpenAI-compatible Chat Completions 调用（支持 `base_url` / `api_key` / `model` / `timeout`）。
  - `lm_eval/judge/openai_compatible.py`: OpenAI-compatible Chat Completions call (supports `base_url` / `api_key` / `model` / `timeout`).
  - `lm_eval/judge/mock.py`：`MockJudge`，离线测试用。
  - `lm_eval/judge/mock.py`: `MockJudge`, for offline tests.
- **评测主流程接入 / Evaluator flow integration**
  - `lm_eval/evaluator.py`：`simple_evaluate()` / `evaluate()` 增加可选 `agent_trace_output`、`judge`、`judge_threshold`、`model_name` 参数（默认关闭）；`agent_trace_output` 独立于 `log_samples`；仅 agent 样本写 trace；trace 在 rank 0 汇总后落盘。
  - `lm_eval/evaluator.py`: `simple_evaluate()` / `evaluate()` add optional `agent_trace_output`, `judge`, `judge_threshold`, `model_name` parameters (default off); `agent_trace_output` independent of `log_samples`; only agent samples write trace; traces gathered and written on rank 0.
  - `lm_eval/api/agent_task.py`：`aggregation()` / `higher_is_better()` 声明 `judge_score`（mean，higher_is_better=True）。
  - `lm_eval/api/agent_task.py`: `aggregation()` / `higher_is_better()` declare `judge_score` (mean, higher_is_better=True).
  - `lm_eval/config/evaluate_config.py`：`judge_model`、`judge_base_url`、`judge_timeout`、`judge_threshold` 字段与 `_validate_arguments()` 校验。
  - `lm_eval/config/evaluate_config.py`: `judge_model`, `judge_base_url`, `judge_timeout`, `judge_threshold` fields and `_validate_arguments()` validation.
  - `lm_eval/_cli/run.py`：CLI flag 透传；`lm_eval/__main__.py` 不做改动。
  - `lm_eval/_cli/run.py`: CLI flag pass-through; `lm_eval/__main__.py` no changes.
- **脚本与测试 / Scripts and tests**
  - `scripts/run_agent_judge_demo.py`：用 MockJudge/可配置 API 对 agent trace 做打分演示，不依赖 Docker。
  - `scripts/run_agent_judge_demo.py`: score agent traces with MockJudge or configurable API, no Docker dependency.
  - `tests/test_trace_recorder.py`、`tests/test_trace_schema_or_recorder.py`、`tests/test_judge_mock.py`、`tests/test_judge_openai_compatible.py`、`tests/test_agent_trace_integration.py`。
  - `tests/test_trace_recorder.py`, `tests/test_trace_schema_or_recorder.py`, `tests/test_judge_mock.py`, `tests/test_judge_openai_compatible.py`, `tests/test_agent_trace_integration.py`.
  - `tests/test_cli_subcommands.py`：CLI 参数解析与透传（agent_trace/judge 相关）。
  - `tests/test_cli_subcommands.py`: CLI parameter parsing and pass-through (agent_trace/judge related).

## CLI / Config / CLI 和配置

建议字段（默认值均表示关闭）：

Suggested fields (defaults keep it off):

- `--agent_trace_output <path>`：agent trace JSONL 输出路径，独立于 `--log_samples`。
  `--agent_trace_output <path>`: agent trace JSONL output path, independent of `--log_samples`.
- `--judge_model <model>`：OpenAI-compatible judge 模型名，启用 `judge_score`。
  `--judge_model <model>`: OpenAI-compatible judge model name, enables `judge_score`.
- `--judge_base_url <url>`：OpenAI-compatible judge API 的 base URL。
  `--judge_base_url <url>`: base URL for OpenAI-compatible judge API.
- `--judge_timeout <seconds>`：judge API 超时秒数（默认 30）。
  `--judge_timeout <seconds>`: judge API timeout in seconds (default 30).
- `--judge_threshold <0-1>`：judge pass 阈值（默认 0.7，`score >= threshold` 为 pass）。
  `--judge_threshold <0-1>`: judge pass threshold (default 0.7, `score >= threshold` is pass).

- `EvaluatorConfig._validate_arguments()`：
  - `judge_threshold` 必须在 0~1 之间；`judge_timeout` 必须为正数。
  - `judge_threshold` must be between 0 and 1; `judge_timeout` must be positive.
  - 非 agent 任务不调用 judge、不写 agent trace。
  - Non-agent tasks do not call judge or write agent trace.

## 测试清单 / Test checklist

- [ ] `tests/test_trace_recorder.py`：JSONL 写入/读取；新增字段不破坏 Phase 2 旧记录（含旧 `score` 字段兼容）。
  `tests/test_trace_recorder.py`: JSONL write/read; new fields do not break old Phase 2 records (including legacy `score` compatibility).
- [ ] `tests/test_trace_schema_or_recorder.py`：trace schema v2 字段校验。
  `tests/test_trace_schema_or_recorder.py`: trace schema v2 field validation.
- [ ] `tests/test_judge_mock.py`：`MockJudge` 返回稳定分数与评语。
  `tests/test_judge_mock.py`: `MockJudge` returns stable score and comment.
- [ ] `tests/test_judge_openai_compatible.py`：HTTP mock，验证请求构造、超时/非 200/坏 JSON/分数越界处理。
  `tests/test_judge_openai_compatible.py`: HTTP mock, verify request construction, timeout/non-200/bad JSON/out-of-range score handling.
- [ ] `tests/test_agent_trace_integration.py`：dummy LM + mock judge，验证可选落盘/打分；非 agent 任务不触发 judge、不写 agent trace。
  `tests/test_agent_trace_integration.py`: dummy LM + mock judge, verify optional persistence/scoring; non-agent tasks do not trigger judge or write agent trace.
- [ ] `tests/test_cli_subcommands.py -k "agent_trace or judge"`：CLI 字段解析与透传。
  `tests/test_cli_subcommands.py -k "agent_trace or judge"`: CLI field parsing and pass-through.
- [ ] Phase 2 现有测试全部通过（回归）。
  Phase 2 existing tests all pass (regression).

## 验证命令 / Verification commands

CLI smoke（dummy model，无真实 judge API）/ CLI smoke (dummy model, no real judge API):

```powershell
.\.venv\Scripts\python.exe -m lm_eval run `
  --model dummy `
  --tasks agent_math `
  --limit 2 `
  --batch_size 1 `
  --agent_trace_output outputs/phase3_trace_smoke.jsonl
```

CLI smoke（真实 OpenAI-compatible judge）/ CLI smoke (real OpenAI-compatible judge):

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

运行测试 / Run tests:

```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_trace_recorder.py tests/test_trace_schema_or_recorder.py tests/test_judge_mock.py tests/test_judge_openai_compatible.py tests/test_agent_trace_integration.py -q
.\.venv\Scripts\python.exe -m pytest tests/test_cli_subcommands.py -k "agent_trace or judge" -q
.\.venv\Scripts\python.exe -m pytest tests/test_agent_task_scaffold.py tests/test_agent_code_fix_task.py tests/test_agent_doc_qa_task.py tests/test_agent_tools.py -q
```

离线 demo（无需 Docker）/ Offline demo (no Docker):

```powershell
.\.venv\Scripts\python.exe scripts/run_agent_judge_demo.py --limit 2 --run-id phase3-judge-demo --output outputs/phase3_judge_demo.jsonl
```

## 完成定义 / Definition of done (DoD)

- [ ] Trace 系统可在评测主流程中按开关自动落盘（JSONL），并与 Phase 2 trace 结构兼容（含旧 `score` 字段）。
  Trace system can auto-persist JSONL in main evaluation flow behind a flag, compatible with Phase 2 trace structure (including legacy `score` field).
- [ ] `log_samples=False` 时仍可通过独立 trace 开关写出 agent trace。
  Agent trace can be written independently when `log_samples=False` (controlled by trace output flag).
- [ ] LLM-as-Judge 有统一接口与 OpenAI-compatible 实现；无网环境可用 MockJudge 完成测试。
  LLM-as-Judge has unified interface and OpenAI-compatible implementation; MockJudge supports offline tests.
- [ ] 评测流程支持 judge 阈值判定（默认 `score < 0.7` 为 fail），并输出数值指标 `judge_score`。
  Evaluation flow supports judge thresholding (default fail when `score < 0.7`), emits numeric metric `judge_score`.
- [ ] Judge 评语/trace 文本不进入聚合指标；失败策略明确且可测试（fail-closed）。
  Judge comments/trace text not aggregated; failure policy explicit and tested (fail-closed).
- [ ] 新增测试通过；Phase 2 现有测试通过；`docs/PROJECT_PLAN_CN.md` 与 `docs/PROJECT_PLAN_EN.md` 同步更新。
  New tests pass; Phase 2 existing tests pass; `docs/PROJECT_PLAN_CN.md` and `docs/PROJECT_PLAN_EN.md` kept in sync.
- [ ] 不新增 `src/`，不把密钥写入仓库。
  No `src/` added; no secrets committed to repo.

## 已知风险与约束 / Known risks and constraints

- Judge 错误直接抛出（fail-closed），Phase 3 不提供 fail-open 开关；如后续支持需文档/参数明确标记。
  Judge errors propagate directly (fail-closed); Phase 3 does not provide fail-open mode; if supported later, it must be explicitly documented/flagged.
- `passed` 不单独作为默认聚合指标；仅 `judge_score` 进入聚合。
  `passed` is not a default aggregate metric; only `judge_score` enters aggregation.
- `comment` 仅写入 trace JSONL / 样本 `judge` 字段，不进入 `process_results` / aggregation。
  `comment` only written to trace JSONL / sample `judge` field, not entering `process_results` / aggregation.
- 真实云端 smoke/集成测试需 OpenRouter API key；无 key 时自动 skip，不阻塞 CI。
  Real cloud smoke/integration tests need OpenRouter API key; auto-skip when key missing, does not block CI.
- 完整多轮 ReAct 调度、Mem0/Qdrant、CI 回归阻断与 dashboard 不在 Phase 3 范围。
  Full multi-turn ReAct scheduling, Mem0/Qdrant, CI regression gating and dashboards are out of Phase 3 scope.
