# Phase 2 自定义 Agent 考题计划 / Phase 2 Custom Agent Tasks Plan

本页仿照 `docs/PHASE4_MEM0_MEMORY_PLAN.md`，汇总 Phase 2 的待办事项、文件落点、验证命令与验收标准（DoD）。所有命令默认在仓库根目录执行并使用 `.venv`。

This page mirrors `docs/PHASE4_MEM0_MEMORY_PLAN.md`, collecting Phase 2 TODOs, file layout, verification commands, and definition of done (DoD). Commands assume the repo root and `.venv`.

## 范围 / Scope

Phase 2 目标（对应 `docs/PROJECT_PLAN_CN.md` §3）：在 Phase 1 环境基础上，实现可复用的 AgentTask 基类与结构化轨迹接口，开发最小工具集，并落地 2–3 个可离线运行的示例 Agent 任务与单元测试。

Phase 2 goals (matching `docs/PROJECT_PLAN_CN.md` §3): on top of Phase 1 environment, implement a reusable AgentTask base class with structured trajectory interface, develop a minimal tool set, and land 2–3 offline-runnable example Agent tasks with unit tests:

- 实现 `AgentTask` 基类（状态机：pending → thinking → calling → observing → finished）。
  Implement `AgentTask` base class (state machine: pending → thinking → calling → observing → finished).
- 开发工具集（WebSearch、CodeExec、Calculator）。
  Develop tool set (WebSearch, CodeExec, Calculator).
- 实现 2–3 个业务相关评测任务（如算术、代码修复、离线文档问答）。
  Implement 2–3 business-relevant evaluation tasks (e.g., arithmetic, code fix, offline doc QA).
- 编写任务单元测试。
  Write unit tests for tasks.
- 不包含 Phase 3+ 的完整 ReAct 调度、LLM-as-Judge、Mem0/Qdrant、CI 回归阻断等。
  Does not include Phase 3+ full ReAct scheduling, LLM-as-Judge, Mem0/Qdrant, CI regression blocking, etc.

## 现状与前置 / Current state and prerequisites

- Phase 1 环境已就绪：Python 3.12 `.venv`、依赖已安装、`lm-eval --help` 可用。
  Phase 1 environment ready: Python 3.12 `.venv`, dependencies installed, `lm-eval --help` works.
- `lm_eval/api/agent_task.py` 已存在 `AgentTask` / `AgentTaskMixin` / `AgentStep` / `ConfigurableAgentTask`。
  `lm_eval/api/agent_task.py` already has `AgentTask` / `AgentTaskMixin` / `AgentStep` / `ConfigurableAgentTask`.
- `lm_eval/tools/` 已存在 `base.py`、`calculator.py`、`code_exec.py`、`web_search.py`。
  `lm_eval/tools/` already has `base.py`, `calculator.py`, `code_exec.py`, `web_search.py`.
- 已有 3 个离线 Agent 示例任务：`agent_math`、`agent_code_fix`、`agent_doc_qa`。
  3 offline Agent example tasks already exist: `agent_math`, `agent_code_fix`, `agent_doc_qa`.
- 已有测试：`tests/test_agent_task_scaffold.py`、`tests/test_agent_tools.py`、`tests/test_agent_code_fix_task.py`、`tests/test_agent_doc_qa_task.py`、`tests/test_trace_recorder.py`。
  Tests already exist: `tests/test_agent_task_scaffold.py`, `tests/test_agent_tools.py`, `tests/test_agent_code_fix_task.py`, `tests/test_agent_doc_qa_task.py`, `tests/test_trace_recorder.py`.
- `lm_eval/memory/trace_recorder.py` 已有 JSONL trace 记录器（Phase 2 预适配 Phase 3）。
  `lm_eval/memory/trace_recorder.py` already has JSONL trace recorder (Phase 2 pre-adaptation for Phase 3).
- `scripts/export_agent_traces.py`、`scripts/demo_agent_multistep_trace.py` 已存在。
  `scripts/export_agent_traces.py`, `scripts/demo_agent_multistep_trace.py` already exist.
- 仓库无 `src/` 目录；新增代码放 `lm_eval/` 与 `scripts/`。
  No `src/` directory; add code under `lm_eval/` and `scripts/`.
- 原则：Phase 2 不修改现有非 agent 任务逻辑；AgentTask 默认行为与现有 Task 生命周期一致；不破坏 Phase 1 任何测试。
  Principle: Phase 2 does not modify existing non-agent task logic; AgentTask default behavior is consistent with existing Task lifecycle; does not break any Phase 1 tests.

## 文件落点 / File layout

- **Agent 基类 / Agent base class**
  - `lm_eval/api/agent_task.py`：保留现有 `AgentTask` / `AgentTaskMixin` / `AgentStep` / `ConfigurableAgentTask`；不做破坏性改动。
  - `lm_eval/api/agent_task.py`: keep existing `AgentTask` / `AgentTaskMixin` / `AgentStep` / `ConfigurableAgentTask`; no breaking changes.
- **工具集 / Tool set**
  - `lm_eval/tools/base.py`：`Tool` / `ToolResult` 统一接口。
  - `lm_eval/tools/base.py`: unified `Tool` / `ToolResult` interface.
  - `lm_eval/tools/calculator.py`：AST 白名单计算器。
  - `lm_eval/tools/calculator.py`: AST allowlist calculator.
  - `lm_eval/tools/code_exec.py`：子进程 + 超时 + 输出截断 + 基础危险 token 拦截（受限执行器，非强沙箱）。
  - `lm_eval/tools/code_exec.py`: subprocess + timeout + output truncation + basic dangerous-token denylist (restricted runner, not strong sandbox).
  - `lm_eval/tools/web_search.py`：离线 corpus stub，token 打分，不访问外网。
  - `lm_eval/tools/web_search.py`: offline corpus stub with token scoring, no network access.
- **示例 Agent 任务 / Example Agent tasks**
  - `lm_eval/tasks/agent_math/`：算术题 + `FINAL:` 答案。
  - `lm_eval/tasks/agent_math/`: arithmetic questions + `FINAL:` answers.
  - `lm_eval/tasks/agent_code_fix/`：代码修复 + 本地 stdout 校验。
  - `lm_eval/tasks/agent_code_fix/`: code fix + local stdout verification.
  - `lm_eval/tasks/agent_doc_qa/`：离线 corpus + `web_search` stub 证据注入。
  - `lm_eval/tasks/agent_doc_qa/`: offline corpus + `web_search` stub evidence injection.
- **测试 / Tests**
  - `tests/test_agent_task_scaffold.py`：基类、状态机、边界用例。
  - `tests/test_agent_task_scaffold.py`: base class, state machine, boundary cases.
  - `tests/test_agent_tools.py`：工具 I/O、超时、异常处理。
  - `tests/test_agent_tools.py`: tool I/O, timeouts, error handling.
  - `tests/test_agent_code_fix_task.py`：任务 smoke 测试。
  - `tests/test_agent_code_fix_task.py`: task smoke test.
  - `tests/test_agent_doc_qa_task.py`：任务 smoke 测试。
  - `tests/test_agent_doc_qa_task.py`: task smoke test.
  - `tests/test_trace_recorder.py`：JSONL trace 记录器。
  - `tests/test_trace_recorder.py`: JSONL trace recorder.
- **脚本 / Scripts**
  - `scripts/export_agent_traces.py`：基于 `log_samples` 导出简化 trace JSONL。
  - `scripts/export_agent_traces.py`: export simplified trace JSONL based on `log_samples`.
  - `scripts/demo_agent_multistep_trace.py`：离线多步演示（`tool_call -> observation -> FINAL`）。
  - `scripts/demo_agent_multistep_trace.py`: offline multi-step demo (`tool_call -> observation -> FINAL`).

## CLI / Config / CLI 和配置

Phase 2 通过现有 `simple_evaluate()` / CLI 驱动，不新增专用 CLI 参数。相关入口：

Phase 2 is driven by existing `simple_evaluate()` / CLI, with no new dedicated CLI parameters. Related entry points:

- `lm_eval/evaluator.py`：`simple_evaluate()`、`evaluate()` 主流程入口，不做改动。
  `lm_eval/evaluator.py`: `simple_evaluate()` / `evaluate()` main flow entrypoints, no changes.
- `lm_eval/_cli/run.py`：CLI 入口，不新增 Phase 2 专用 flag。
  `lm_eval/_cli/run.py`: CLI entrypoint, no new Phase 2-specific flags.
- `lm_eval/config/evaluate_config.py`：配置字段，不新增 Phase 2 专用字段。
  `lm_eval/config/evaluate_config.py`: config fields, no new Phase 2-specific fields.

## 测试清单 / Test checklist

- [ ] `tests/test_agent_task_scaffold.py`：8 passed（含边界用例）。
  `tests/test_agent_task_scaffold.py`: 8 passed (including boundary cases).
- [ ] `tests/test_agent_tools.py`：5 passed。
  `tests/test_agent_tools.py`: 5 passed.
- [ ] `tests/test_agent_code_fix_task.py`：2 passed。
  `tests/test_agent_code_fix_task.py`: 2 passed.
- [ ] `tests/test_agent_doc_qa_task.py`：2 passed。
  `tests/test_agent_doc_qa_task.py`: 2 passed.
- [ ] `tests/test_trace_recorder.py`：1 passed。
  `tests/test_trace_recorder.py`: 1 passed.
- [ ] 合并运行 15 passed（`TaskManager` 首次全量扫描较慢，属于已知现象）。
  Combined run: 15 passed (`TaskManager` first full scan is slow, known phenomenon).
- [ ] Phase 1 现有测试全部通过（回归）。
  Phase 1 existing tests all pass (regression).

## 验证命令 / Verification commands

运行 Phase 2 测试 / Run Phase 2 tests:

```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_agent_task_scaffold.py tests/test_agent_tools.py tests/test_trace_recorder.py tests/test_agent_code_fix_task.py tests/test_agent_doc_qa_task.py -q
```

离线跑通 3 个 Agent 任务 / Run 3 Agent tasks offline:

```powershell
.\.venv\Scripts\python.exe scripts/export_agent_traces.py --task agent_math --limit 3 --run-id local-agent-demo --output outputs/agent_math_traces.jsonl
.\.venv\Scripts\python.exe scripts/export_agent_traces.py --task agent_code_fix --limit 3 --run-id local-agent-demo --output outputs/agent_code_fix_traces.jsonl
.\.venv\Scripts\python.exe scripts/export_agent_traces.py --task agent_doc_qa --limit 3 --run-id local-agent-demo --output outputs/agent_doc_qa_traces.jsonl
```

运行离线多步 trace 演示 / Run offline multi-step trace demo:

```powershell
.\.venv\Scripts\python.exe scripts/demo_agent_multistep_trace.py --limit 3 --run-id demo-multistep --output outputs/agent_math_multistep_traces.jsonl
```

## 完成定义 / Definition of done (DoD)

- [ ] 至少 1 个可运行的 `AgentTask` 子类 + 1 个示例任务（YAML/实现），可在离线环境用伪 LM 跑通 `simple_evaluate`。
  At least one runnable `AgentTask` subclass + one example task (YAML/implementation), runnable through `simple_evaluate` offline with a pseudo LM.
- [ ] 工具集至少实现 `Calculator` 与 `CodeExec`（可带严格限制）的可测试版本；`WebSearch` 有可注入的离线实现。
  Tool set includes a testable `Calculator` and `CodeExec` (with strict restrictions); `WebSearch` has an offline/injectable implementation.
- [ ] 新增测试通过；Phase 1 现有测试通过。
  New tests pass; Phase 1 existing tests pass.
- [ ] 不新增 `src/`，不把密钥写入仓库。
  No `src/` added; no secrets committed to repo.
- [ ] 文档中若有新增目录/约定，在 `docs/PROJECT_PLAN_CN.md` 与 `docs/PROJECT_PLAN_EN.md` 中保持同步更新。
  If docs have new dirs/conventions, keep `docs/PROJECT_PLAN_CN.md` and `docs/PROJECT_PLAN_EN.md` in sync.

## 已知风险与约束 / Known risks and constraints

- 当前仍是 Phase 2 脚手架形态：单轮 `generate_until` + 结构化轨迹/解析接口 + 离线评分闭环；尚未把完整多轮 ReAct 编排接入 harness 调度。
  Still Phase 2 scaffold form: single-turn `generate_until` + structured trace/parsing interface + offline scoring loop; full multi-step ReAct orchestration not yet wired into harness scheduling.
- Trace 已有记录器与导出脚本，但尚未接入 evaluator 主流程自动落盘（计划 Phase 3 推进）。
  Trace recorder and export scripts exist, but not yet wired into evaluator main flow for automatic persistence (planned for Phase 3).
- `CodeExecTool` 只适合可信本地离线评测 fixture，不适合执行不可信代码；容器/系统调用级隔离不在 Phase 2 范围。
  `CodeExecTool` is only for trusted local offline evaluation fixtures, not for executing untrusted code; container/system-call isolation is out of Phase 2 scope.
- Windows 下 `TaskManager` 首次全量扫描任务目录较慢，属于已知现象，不影响评测完成。
  `TaskManager` first full task directory scan on Windows is slow, known phenomenon; does not affect evaluation completion.
