# Phase 2 Agent 评测使用说明

本页汇总 Phase 2 已落地的离线 Agent 评测脚手架用法。所有命令均在仓库根目录执行，并使用项目虚拟环境 `.venv`。

## 范围

Phase 2 的交付形态是：

- `AgentTask` 基类 + 结构化轨迹接口（`lm_eval/api/agent_task.py`）
- 3 个离线示例任务（`agent_math` / `agent_code_fix` / `agent_doc_qa`）
- 最小工具集（`calculator` / `code_exec` / 离线 `web_search` stub）
- JSONL trace 记录器与离线导出/演示脚本

不包含 Phase 3+ 的完整 ReAct 调度、LLM-as-Judge、Mem0/Qdrant、CI 回归阻断等。

## 1. 运行测试

推荐一次性运行 Phase 2 相关测试：

```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_agent_task_scaffold.py tests/test_agent_tools.py tests/test_trace_recorder.py tests/test_agent_code_fix_task.py tests/test_agent_doc_qa_task.py -q
```

本机结果参考：`15 passed`。`TaskManager` 首次全量扫描任务目录较慢，属于已知现象。

只跑某个文件示例：

```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_agent_task_scaffold.py -q
```

## 2. 离线跑通 3 个 Agent 任务

`scripts/export_agent_traces.py` 使用固定 dummy LM 调 `simple_evaluate(..., log_samples=True)`，并把样本转成简化 trace JSONL。支持三个任务：

```powershell
.\.venv\Scripts\python.exe scripts/export_agent_traces.py --task agent_math --limit 3 --run-id local-agent-demo --output outputs/agent_math_traces.jsonl
.\.venv\Scripts\python.exe scripts/export_agent_traces.py --task agent_code_fix --limit 3 --run-id local-agent-demo --output outputs/agent_code_fix_traces.jsonl
.\.venv\Scripts\python.exe scripts/export_agent_traces.py --task agent_doc_qa --limit 3 --run-id local-agent-demo --output outputs/agent_doc_qa_traces.jsonl
```

输出为标准 JSONL，每行一条 trace 记录，字段包含：

- `run_id` / `task_id` / `task_name` / `model_name`
- `trace`（步骤列表）
- `final_answer` / `score`
- `extra`（`doc_id` / `target` / 指标等）

说明：该脚本导出的 trace 是基于 `log_samples` 的简化轨迹，不是 harness 主流程自动落盘的真实多步轨迹；主流程 trace 集成计划放在 Phase 3。

## 3. 运行离线多步 trace 演示

`scripts/demo_agent_multistep_trace.py` 不调用 `simple_evaluate`，而是直接用 `AgentMathTask + CalculatorTool + TraceRecorder` 演示真实工具调用链：

```powershell
.\.venv\Scripts\python.exe scripts/demo_agent_multistep_trace.py --limit 3 --run-id demo-multistep --output outputs/agent_math_multistep_traces.jsonl
```

示例汇总输出：

```json
{
  "task": "agent_math",
  "run_id": "demo-multistep",
  "samples_exported": 3,
  "output": "outputs\\agent_math_multistep_traces.jsonl",
  "mean_exact_match": 0.6666666666666666
}
```

每条 trace 的状态链为：

```text
pending -> calling -> observing -> finished
```

其中 `calling` 步包含 `tool_call`（`calculator`），`observing` 步包含工具返回的 `observation`，最后由模型规则输出 `FINAL: ...`。

限制：演示用的“假模型”用启发式规则抽取数学表达式，前两类纯算术题稳定，文字应用题可能抽取不准。这是演示规则限制，不是 `AgentTask` / `Tool` / `TraceRecorder` 框架问题。

## 4. `CodeExecTool` 安全边界

`lm_eval/tools/code_exec.py` 是一个**受限执行器**，不是强沙箱：

- 当前保护：独立子进程、`python -I`、执行超时、临时工作目录、stdout/stderr 截断、少量危险 token 拦截。
- 当前不保证：系统调用级隔离、网络隔离、文件系统白名单、资源配额、绕过黑名单检测。
- 因此只适合**可信本地离线评测 fixture**，不要用它执行不可信或用户提交的任意代码。
- 容器/系统调用级隔离不在 Phase 2 范围；如需更强隔离，应在后续阶段单独设计。

使用示例（在已有任务/测试中）：

```python
from lm_eval.tools.code_exec import CodeExecTool

tool = CodeExecTool(timeout_seconds=5.0, max_output_chars=4000)
result = tool.run("print(1 + 1)")
```

`ToolResult` 中 `output` 包含 `stdout` / `stderr` / `exit_code` / `timed_out`。

## 5. 相关文件

- 基类：`lm_eval/api/agent_task.py`
- 工具：`lm_eval/tools/`
- 记忆/轨迹：`lm_eval/memory/`
- 示例任务：`lm_eval/tasks/agent_math/`、`lm_eval/tasks/agent_code_fix/`、`lm_eval/tasks/agent_doc_qa/`
- 测试：`tests/test_agent_task_scaffold.py`、`tests/test_agent_tools.py`、`tests/test_trace_recorder.py`、`tests/test_agent_code_fix_task.py`、`tests/test_agent_doc_qa_task.py`
- 脚本：`scripts/export_agent_traces.py`、`scripts/demo_agent_multistep_trace.py`
- 计划与进度：`docs/PROJECT_PLAN_CN.md`（13.8）
