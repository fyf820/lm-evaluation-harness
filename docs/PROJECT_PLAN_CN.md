# AI Agent 自动化评测平台 — 项目计划 (中文版)

## 1. 项目概述

基于 `lm-evaluation-harness` (EleutherAI) 魔改，构建面向 AI Agent 的回归评测与持续集成 (CI) 平台。  
核心目标：让 AI Agent 不只是"能跑通"，更要"可量化、可回溯、可阻断退步"。

适用岗位方向：AI 工程师、Agent 工程师、LLM 应用工程师、算法工程师。

---

## 2. 核心功能模块

| 模块 | 功能说明 | 作用 |
|------|---------|------|
| **Agent 考题集 (Agent Task Set)** | 自定义多步 Agent 任务（如网页导航、代码修复、API 编排等） | 考查 Agent 是否真正"能干活"，而不仅是单轮问答 |
| **工具沙箱 (Tool Sandbox)** | 提供网页搜索、代码执行、计算器等工具供 Agent 调用 | 让 Agent 能与外部世界交互 |
| **答题录像机 (Trace Recorder)** | 记录 Agent 每一步思考 → 工具调用 → 观察结果 | 方便回溯，定位到底错在哪一步 |
| **AI 阅卷老师 (LLM-as-Judge)** | 强模型对答题轨迹打分（0~1）并写评语 | 解决"只知道对不对，不知道错在哪"的问题 |
| **长短期记忆 (Mem0 Memory)** | Mem0 开源版 + Qdrant/PostgreSQL，存储 Agent 做题经验与错题 | 下次类似任务可调用历史记忆，避免重复犯错 |
| **长期记忆退步检测 (Regression Detection)** | 基于历史得分序列的 Z-Score 与连续下降趋势检测，识别 Agent 能力缓慢退化 | 补充 PR 基线对比的盲点，发现长期能力漂移 |
| **上下文管理 (Context Management)** | 短期滑动窗口 Trace、长期 Top-K 检索、Prompt 动态 Token 预算 | 防止多步推理与历史记忆导致 Prompt 过长、模型上下文溢出 |
| **GitHub 自动考试机 (CI Integration)** | GitHub Actions 自动触发评测，PR 下自动贴报告，回归时阻断合并 | 代码改一次，自动考一次，防止能力偷偷退步 |
| **体检报告看板 (Dashboard)** | Streamlit 可视化：模型对比、成绩趋势、Token 成本 | 方便团队比较模型，做发布决策 |

---

## 3. 阶段划分与时间表

总工时：约 80–110 小时（每个 Phase 约 15–20 小时，预计 5–6 个 Phase；不绑定自然周）

> 说明：以下统一使用 Phase（阶段）作为推进单位，不再按自然周命名。

### Phase 1：环境准备 + 原版跑通
- 创建 GitHub 仓库，Fork `lm-evaluation-harness`
- 配置 Python 3.12 虚拟环境 + pip 镜像源
- 本地跑通原版单轮评测任务
- 理解 `Task` 基类与评测流程

### Phase 2：自定义 Agent 考题
- 实现 `AgentTask` 基类（状态机：pending → thinking → calling → observing → finished）
- 开发工具集（WebSearch、CodeExec、Calculator）
- 实现 2–3 个业务相关评测任务（如医疗文献搜索、代码修复、API 编排）
- 编写任务单元测试

### Phase 3：LLM-as-Judge + 轨迹系统
- 设计 `Trace` 数据结构，记录完整答题轨迹
- 接入国内大模型 API（阿里百炼/智谱/月之暗面等）做 LLM-as-Judge
- 集成 Judge 到评测流程，支持阈值判定（如 score < 0.7 判 fail）

### Phase 4：Mem0 长短期记忆集成
- 部署 Qdrant + PostgreSQL（Docker Compose）
- 初始化 Mem0 开源版（自建后端，不依赖其云 API）
- 集成短期记忆（SQLite 记录本次 Trace）
- 任务结束后将关键轨迹写入 Mem0 长期记忆
- 评测前从 Mem0 检索相关记忆注入 Prompt（Few-shot）

### Phase 5：GitHub Actions CI 集成
- 设计基线对比逻辑（main vs PR 分支）
- 编写自定义 GitHub Action
- 配置工作流文件，触发 PR 评测
- 实现 PR 自动注释评测报告
- 实现能力回归阻断逻辑
- 集成长期记忆退步检测脚本（`scripts/check_regression.py`），对比历史 N 次得分的 Z-Score 与连续下降趋势

### Phase 6：可视化看板 + 文档 + 开源运营
- Streamlit 看板：模型对比、记忆命中率、轨迹回放
- 编写 README + 架构图（含记忆架构）
- 贡献指南、Issue 模板、Release v0.1.0
- 向上游提 PR（新增中文 Agent 任务）

---

## 4. 推荐技术栈

| 层级 | 推荐选型 | 备注 |
|------|---------|------|
| 语言 | Python 3.12 | 3.13 部分依赖 wheel 缺失，3.12 最稳妥 |
| Agent 编排 | LangGraph / 自研有向图 | 多步推理编排 |
| 评测引擎 | lm-evaluation-harness 魔改 | 继承 `Task` 类扩展 |
| Judge | 国内大模型兼容 OpenAI 接口 | 不依赖 OpenAI 官方 API |
| 工具/沙箱 | Docker / 受限 subprocess | 不推荐 E2B/Daytona（国内直连不稳） |
| CI/CD | GitHub Actions | 自定义 Action |
| 向量数据库 | Qdrant / Chroma | 配合 Mem0 使用 |
| 关系型数据库 | PostgreSQL | Mem0 关系型后端 |
| 可视化 | Streamlit | 快速搭建看板 |

---

## 5. 上下文管理与上下文爆炸防控方案

AI Agent 评测涉及多步推理（Thought → Tool → Observation）和长期记忆检索，极易导致 Prompt 过长、模型上下文窗口溢出（Context Explosion）。本项目采用**三层防御**策略：

### 5.1 短期记忆层：滑动窗口 + 重要性压缩

- **滑动窗口**：只保留最近 N 步（默认 6~8 步）的 Trace，旧步骤压缩成一句摘要（如“已使用过工具：WebSearch、CodeExec，共执行 5 步”）。
- **关键步骤保留**：当前任务问题、System 指令、最后一步观察结果为最高优先级，绝对不截断。
- **实现类**：`ShortTermMemory`，提供 `add(step)`、`get_context(last_n)`、`summarize_old_steps()` 三个方法。

### 5.2 长期记忆层：Mem0 Top-K + 相似度阈值 + 领域过滤

- **Top-K 限制**：`memory.search()` 最多返回 3~5 条最相关记忆，不一次性返回全部。
- **相似度阈值**：丢弃相似度低于 0.7 的记忆，避免噪声干扰。
- **元数据过滤**：仅检索同领域（如 `domain="award_search"`）的记忆，减少跨领域冗余。
- **摘要压缩**：每条记忆只取核心句（前 150 字），不存储完整长 Trace。

### 5.3 Prompt 构建层：动态 Token 预算 + 优先级截断

- 为 Prompt 分配总 Token 预算（如 4000 Token）。
- 按优先级顺序加入内容：System 指令 > 当前任务问题 > 短期记忆 > 长期记忆。
- 超过预算时，从低优先级部分开始跳过/截断，确保关键指令不丢失。
- 可选：配合大上下文窗口模型（如 Qwen2.5 128K、GLM-4 128K）使用。

### 5.4 集成示例（在 `construct_requests` 中）

```python
def construct_requests(self, doc, ctx, **kwargs):
    short_ctx = self.short_term.get_context(last_n=6)
    old_summary = self.short_term.summarize_old_steps(keep_last=3)
    long_ctx = self.retrieve_memories(doc["question"], self.user_id)
    
    messages = build_agent_prompt(
        system_instruction="你是一个网页导航 Agent...",
        task_question=f"任务：{doc['question']}",
        short_term_ctx=f"{old_summary}\n{short_ctx}",
        long_term_memories=long_ctx,
        max_total_tokens=4000
    )
    return Instance(request_type="generate_until", doc=doc, arguments=(messages,), idx=0)
```

---

## 6. 基于长期记忆的 Agent 能力退步检测方案

### 6.1 为什么需要退步检测

现有 CI 基线对比只能发现「本次 PR vs main 分支快照」的突发退步，无法回答「**Agent 随着时间推移，能力是否在缓慢退化**」（如多次小改动累积导致性能漂移）。基于 Mem0 长期记忆的退步检测，可以把每次评测得分存入向量数据库，构建时间序列，识别缓慢退化信号。

### 6.2 核心原理

每次 Agent 完成一道题后，通过 `memory.add()` 将以下元数据写入 Mem0：

| 字段 | 示例 | 作用 |
|------|------|------|
| `task_name` | `web_nav_001` | 对齐同一类任务 |
| `task_version` | `v1` | 区分任务本身是否变难（版本变更时趋势中断重新积累） |
| `score` | `0.82` | LLM-as-Judge 打分，退步检测的核心指标 |
| `success` | `true` | 二级指标 |
| `timestamp` | `2026-12-15T10:00:00Z` | 构建时间序列 |
| `model_version` | `qwen-max-2026-12` | 排除模型端变量 |

### 6.3 检测算法（Z-Score + 连续下降）

在 `src/memory/regression_detector.py` 中实现：

1. **历史检索**：`memory.search()` 或 `memory.get_all()` 检索同 `task_name` + 同 `task_version` 的最近 N 次得分（默认 N=5）。
2. **冷启动保护**：历史样本 `< 2` 时直接返回 `is_regression = False`，跳过检测。
3. **Z-Score 检测**：计算历史均值 μ 和标准差 σ，若当前得分 `current_score` 满足 `z = (current_score - μ) / σ < -2.0`，判定为显著退步。
4. **连续下降检测**：若最近 3 次得分呈严格单调下降（`s1 > s2 > s3`），也判定为退步。
5. **方差为 0 情况**：若历史得分完全一致，任何下降均视为退步。

### 6.4 与现有基线对比的区别（两个维度互补）

| 检测维度 | 原有 CI 基线对比 | 新方案：长期记忆趋势检测 |
|---------|-----------------|----------------------|
| 比较对象 | 本次 PR vs main 分支快照 | 本次 vs 历史 N 次运行的自身得分 |
| 发现什么 | 单次代码改动导致的突发退步 | 长期缓慢漂移、累积退化 |
| 适用场景 | 代码合并前的闸口 | 定期健康体检（如每天/每周自动跑） |
| 误报风险 | 低（同任务同数据） | 中（需通过 `task_version` 排除任务变难因素） |

**建议**：两者并行使用。基线对比负责 PR 级闸口，长期记忆趋势负责能力健康体检。

### 6.5 集成到 GitHub Actions

在 `.github/workflows/agent-eval.yml` 中增加一个步骤：

```yaml
- name: 检测能力退步（基于长期记忆）
  run: |
    python scripts/check_regression.py \
      --task ${{ steps.eval.outputs.task_name }} \
      --score ${{ steps.eval.outputs.score }} \
      --task-version v1
  env:
    MEMORY_DB_URL: ${{ secrets.MEMORY_DB_URL }}
- name: 如果退步则阻断
  if: steps.regression.outputs.is_regression == 'true'
  run: |
    echo "检测到 Agent 能力退步，拒绝合并"
    exit 1
```

### 6.6 必须解决的三个坑

| 坑 | 解决方案 |
|----|---------|
| 任务本身变难，分数下降不代表 Agent 退步 | 元数据记录 `task_version`，仅同版本任务历史可比较；任务改动时重新版本号 |
| 冷启动（首次无历史） | 历史样本 `< 2` 时跳过检测，等积累足够数据后再启用 |
| 被测模型本身变了（如换 API 版本） | 元数据加 `model_version`，仅同模型版本历史可比较，或在报告里标注「模型已变更」 |

---

## 7. 环境配置步骤（Windows + Python 3.12）

```powershell
# 1. 进入项目目录
cd C:\Users\fyf08\OneDrive\Desktop\CODE\lm-evaluation-harness

# 2. 创建 Python 3.12 虚拟环境
python3.12 -m venv .venv

# 3. 激活虚拟环境
.venv\Scripts\Activate.ps1

# 4. 配置 pip 镜像源（国内加速）
# 创建 C:\Users\fyf08\pip\pip.ini
[global]
index-url = https://pypi.tuna.tsinghua.edu.cn/simple
trusted-host = pypi.tuna.tsinghua.edu.cn

# 5. 安装依赖
pip install -e .

# 6. 验证
lm-eval --help
```

---

## 8. 简历写法（建议）

> **AI Agent 持续评测平台（开源，GitHub: github.com/yourname/agent-eval-harness）**  
> 魔改 EleutherAI lm-evaluation-harness，构建面向 AI Agent 的回归评测与 CI 平台。支持多步工具调用任务、LLM-as-Judge 过程打分、答题轨迹录制、Mem0 长期记忆与上下文防爆炸管理、基于长期记忆的能力退步检测，集成 GitHub Actions 实现 PR 级自动评测与回归阻断。  
> 技术栈：Python、lm-evaluation-harness、GitHub Actions、Docker、PostgreSQL、LLM API、Mem0、Qdrant。

---

## 9. 风险与应对

| 风险 | 应对 |
|------|------|
| 国内无法直连 GitHub / PyPI | 配置 pip 镜像源，使用代理访问 GitHub |
| OpenAI / Claude API 不可直连 | 改用国内大模型兼容接口（阿里百炼、智谱等） |
| Python 3.13 依赖缺失 | 主开发环境使用 Python 3.12 |
| Docker Hub 镜像拉取慢 | 配置 Docker 镜像加速器（阿里云等） |
| E2B/Daytona 等海外 SaaS 不可用 | 自建 Docker 代码沙箱，或使用国内云函数 |

---

## 10. 注意事项（已跑通与调试中总结）

以下为在环境准备与本地端到端跑通（`scripts/local_demo_eval.py`）时验证到的关键点，后续实现请务必遵守：

1. **`Instance.metadata` 的 `repeats` 不能为 `None`**  
   `evaluator.evaluate()` 会执行 `[req] * req.repeats`。若 `repeats` 为 `None` 会抛 `TypeError: can't multiply sequence by non-int of type 'NoneType'`。构造 `Instance` 时请显式传入 `metadata=(task_name, doc_id, repeats)` 且 `repeats` 设为整数（通常 `1`）。

2. **`process_results` 仅返回数值型指标**  
   evaluator 会对各文档返回的指标值做聚合（如 `mean`）。若混入字符串（如 `prediction`、`target`），聚合时会报 `TypeError: unsupported operand type(s) for +: 'int' and 'str'`。需要保留“预测/目标文本”供日志或调试时，应分离到 `log_samples`/结果输出中，不要放进返回的指标字典里。

3. **网络/下载限制与离线验证**  
   原版 `hf + gpt2 + hellaswag` 依赖 Hugging Face Hub 下载模型与数据集。若无法联网，可先用自定义本地 `Task` + `DummyLM` 打通 `simple_evaluate` 全流程；待网络或镜像可用后再跑原版。注意部分 HF 镜像（如部分高校镜像）可能不代理模型文件下载。

4. **`num_fewshot` 默认覆盖行为**  
   日志中可能出现 `Overwriting default num_fewshot of ... from None to 0`，这是 evaluator 的常见行为；若需 fewshot，请显式传 `num_fewshot` 并实现 `fewshot_docs()`/`fewshot_context()` 逻辑。

5. **缓存机制**  
   `Task.build_all_requests()` 支持 `cache_requests`。首次构建较慢时可开启缓存加速后续运行；缓存 key 与 `num_fewshot`、`chat_template` 等参数有关，调试 prompt/模板时注意清理或重建缓存。

6. **日志中文编码（Windows PowerShell）**  
   直接 `python scripts/xxx.py` 在部分 PowerShell/控制台编码下可能出现 Unicode 打印异常。建议在脚本中避免打印非 ASCII（或设置标准输出编码），或在管道中重定向时注意编码；本项目现阶段更推荐英文日志/打印，减少兼容问题。

---

## 11. 与现有代码/目录的冲突与重叠核查（结论）

基于当前仓库扫描（不含 `.venv`、`.git`）：

| 计划中提到的项 | 当前代码库现状 | 结论 |
|---|---|---|
| `src/memory/regression_detector.py`（第 6.3 节示例路径） | 无 `src/` 顶层目录；无 `regression_detector.py`、无 `check_regression.py`（`lm_eval/memory/*` 已在 Phase 2 落地，见 13.8） | **无冲突、尚未实现**。建议将实现放在现有结构中，例如：`scripts/check_regression.py`（与现有 `scripts/` 风格一致）或 `lm_eval/eval/recent_regression.py`/`lm_eval/utils/regression.py` 等模块（命名可按需调整）。 |
| `scripts/check_regression.py`（Phase 5/6 示例） | `scripts/` 下无该文件（现有有 `regression.py`、`build_benchmark.py` 等） | **无冲突、尚未实现**。若新增，命名避免与现有 `scripts/regression.py` 混淆（可命名为 `scripts/check_longterm_regression.py` 或直接沿用计划名并在文档中说明用途）。 |
| `AgentTask` 基类（第 3 节、Phase 2） | 已实现于 `lm_eval/api/agent_task.py`（见 13.8） | **Phase 2 已落地**；后续沿用现有路径，不再新建 `src/`。 |
| `ShortTermMemory`、滑动窗口/压缩（第 5.1） | 已有最小实现 `lm_eval/memory/short_term.py`（见 13.8） | **Phase 2 已落地最小版本**；Mem0/Qdrant 接入仍属 Phase 4。 |
| Mem0 + Qdrant/PostgreSQL 集成（Phase 4/5） | 依赖未见于 `pyproject.toml`，无相关代码 | **无冲突、尚未实现**。引入时需在 `pyproject.toml` 中添加可选依赖（如 `[mem0]` extras），并避免与现有 `datasets/huggingface_hub` 版本约束冲突。 |
| `scripts/local_demo_eval.py`（本次新增的本地演示） | 已存在，用于离线验证评测流程 | **与计划无直接冲突**，可作为 Phase 1 验证产物保留；后续可迁移到 `examples/` 或 `tests/` 以符合仓库结构偏好。 |

**目录结构建议（与现有仓库对齐，避免“计划写 `src/` 但仓库无 `src/`”的割裂）：**
- 评测引擎扩展：优先放在 `lm_eval/` 包内（如 `lm_eval/tasks/agent_*`、`lm_eval/memory/*`）。
- 独立脚本：放在 `scripts/`（如 `scripts/check_regression.py`、数据生成脚本等）。
- 文档：`docs/`（本计划已在此）。
- 若确需 `src/` 布局，应在仓库重构（修改 `pyproject.toml` 的 `tool.setuptools.packages.find`）后再引入，当前不建议一边写计划一边强行新建 `src/` 而不改构建配置。

---

## 12. 下一步（更新后）

1. Phase 1 收尾（可选）：在可联网/有代理或可用 HF 镜像时，补跑 `lm-eval run --model hf --model_args pretrained=gpt2 --tasks hellaswag --limit 10`，并记录结果（与本地 `scripts/local_demo_eval.py` 的流程对比）。  
2. Phase 2 已完成：`AgentTask` 落在 `lm_eval/api/agent_task.py`，并遵守第 10 节注意事项（尤其是 `Instance.repeats` 与 `process_results` 只返回数值指标）；当前状态见 13.8。  
3. Phase 3：14.1（Judge/Trace schema 脚手架）、14.2/14.4（Trace 主流程可选落盘、CLI/config 透传、Judge 接入）、14.8（回归测试、云端 smoke、使用文档）均已提交并推送（`9ac05bb7`、`10f3c489`、`4f53368d`）。长期记忆退步检测仍按计划放在 Phase 5。

---

## 13. Phase 2 开工清单（可直接照着做）

### 13.1 目录与文件落点（与现有仓库对齐）
- **Agent 基类**（建议其一，择一并保持风格一致）：
  - `lm_eval/api/agent_task.py`（推荐：靠近 `Task` 抽象层，便于复用 `Instance`/`Task` 能力）
  - 或 `lm_eval/tasks/agent_task_base.py`（更偏“任务实现层”）
- **工具沙箱/工具集**：
  - `lm_eval/tools/__init__.py`
  - `lm_eval/tools/calculator.py`（安全的算术/表达式计算，避免 `eval` 不受控）
  - `lm_eval/tools/code_exec.py`（受限 `subprocess`/临时目录执行，**不要**直接 `exec` 任意代码；必要时加超时与输出截断）
  - `lm_eval/tools/web_search.py`（可先做“假搜索/离线语料检索”接口，Phase 2 先不强依赖真实网络）
  - （可选）`lm_eval/tools/base.py`：定义统一接口如 `Tool.run(input: dict|str) -> dict`、错误格式、超时约定
- **示例 Agent 任务**（放在 `lm_eval/tasks/` 下新建目录，例如）：
  - `lm_eval/tasks/agent_demo/` 或 `lm_eval/tasks/agent_medsearch/`、`lm_eval/tasks/agent_codefix/`、`lm_eval/tasks/agent_apiorch/`
  - 每个任务至少包含：`*.yaml`（如使用 config-based 方式）与对应 Python（如需自定义逻辑）
- **单元测试**：
  - `tests/test_agent_task_base.py`（状态机、`construct_requests` 产出 `Instance`、`repeats` 默认值等）
  - `tests/test_tools_*.py`（工具输入输出、超时、异常处理）
  - `tests/test_agent_tasks_*.py`（对 2–3 个示例任务做小样本/离线断言）

> 注意：仓库当前**无** `src/` 目录；请勿新增 `src/`，除非同步修改 `pyproject.toml` 的 `tool.setuptools.packages.find`。

### 13.2 `AgentTask` 最小设计（建议）
- **继承关系**：`class AgentTask(Task)`（保持与现有 `Task` 生命周期一致：`download/build_all_requests/construct_requests/process_results/aggregation`）。
- **状态机（概念层）**：在文档/注释中约定轨迹阶段：`pending → thinking → calling(tool) → observing → ... → finished`。  
  Phase 2 先做“**结构化轨迹数据**”与“**可复现的多步输入拼装**”，不必强求一次性实现完整 ReAct 执行引擎；但要把状态字段预留好。
- **建议的核心字段/方法**（可按需调整命名）：
  - 配置：`tool_names: list[str]`、`max_steps: int`、`stop_keywords: list[str]` 等（通过 `TaskConfig`/YAML 注入）
  - 轨迹结构（Python dataclass 或 dict，建议统一）：  
    `{ "step": int, "state": "pending|thinking|calling|observing|finished", "thought": str, "tool_call": {...}|None, "observation": str|None, "final": str|None }`
  - 方法建议：
    - `def init_trace(self, doc) -> list[dict]`：初始化轨迹
    - `def render_prompt(self, doc, trace, step_budget_info=None) -> str|list[dict]`：把“任务 + 当前轨迹摘要/最近步”渲染为模型输入（为 Phase 5 的上下文预算留钩子）
    - `def parse_model_output(self, text: str) -> dict`：解析出 `thought` / `tool_call` / `final`（容错：允许 JSON 或约定格式；解析失败要有兜底）
    - `def step_once(self, doc, trace, lm_or_tool_router) -> list[dict]`：执行一轮（模型产出 → 若为工具调用则执行工具 → 追加 observation → 更新 state）。**注意**：在 `lm-evaluation-harness` 的标准评测循环里，`construct_requests` 通常一次性产出请求；Phase 2 可先采用“**离线回放式轨迹**”或“**单轮生成 + 规则化工具模拟**”两种路径之一（写清楚取舍），避免与现有 `generate_until/loglikelihood` 调度模型冲突。
    - `def is_finished(self, trace) -> bool`：达到 `final` 或 `max_steps` 或错误终止
- **与现有 Task 的兼容要点（必须遵守第 10 节）**：
  - `construct_requests` 返回的每个 `Instance` 必须带 `metadata=(task_name, doc_id, repeats)`，且 `repeats` 为 `int`（默认 `1`）。
  - `process_results` **只返回数值指标**（如 `success_rate`、`score`、`steps_used` 可作为数值）；轨迹文本、工具日志放在 `log_samples` 或单独输出文件，不要塞进聚合指标字典。
  - 若使用多选/打分式中间判定，也要把最终聚合所需的标量写清楚。

### 13.3 工具集（Phase 2 最小可用）
- **Calculator**：纯函数实现，支持基本四则与括号（或使用安全解析器）；禁止 `eval(__import__)` 等不安全路径；单测覆盖非法输入。
- **CodeExec**：限制工作目录、设置超时（如 2–10 秒可配置）、限制输出长度；返回结构建议 `{ "stdout": str, "stderr": str, "exit_code": int, "timed_out": bool }`。Windows 与 Linux 行为差异要在注释/文档中说明。
- **WebSearch**：Phase 2 可先实现为“可注入的假数据源”（例如根据查询词从本地 JSON/CSV 返回结果），接口与真实搜索对齐，便于 Phase 3+ 替换实现；避免在 CI 中依赖外网。

### 13.4 示例任务（建议 2–3 个，先从可离线做起）
1. **简易问答 + Calculator**：问题需要计算中间结果，模型需调用 `calculator`（或在轨迹中模拟调用）后给出最终答案。  
2. **本地文档检索问答（模拟 WebSearch/本地搜索）**：从给定语料中检索片段，再回答，便于离线测试。  
3. **（可选）代码修复小任务**：输入含 bug 的短代码片段与错误描述，模型输出修复后代码；用 `code_exec` 跑简单断言（需谨慎沙箱）。

每个任务至少提供：少量样例文档（可放在任务目录或 YAML 内联）、明确的 `doc_to_text`/标准答案字段、`process_results` 打分规则（数值）。

### 13.5 单元测试清单（建议）
- `AgentTask`：能实例化、`init_trace` 结构正确、`parse_model_output` 对合法/非法输出的容错、达到 `max_steps` 强制结束。
- 工具：正常调用、非法参数、超时/异常分支（mock 时间或小输入）。
- 端到端（轻量）：用 `DummyLM` 或固定返回文本的伪 LM，跑 1 个示例任务的 `simple_evaluate`（`bootstrap_iters=0`），断言返回结构中包含预期数值指标且 **无字符串指标被聚合**。

### 13.6 本地验证命令（示例）
```powershell
# 在仓库根目录，使用项目 venv
.venv\Scripts\python.exe -m pytest tests\test_agent_task_base.py -v
.venv\Scripts\python.exe -m pytest tests\test_tools_calculator.py -v  # 文件名按实际调整
```

### 13.7 Phase 2 产出“完成定义”（DoD）
- 至少 1 个可运行的 `AgentTask` 子类 + 1 个示例任务 YAML/实现，可在离线环境用伪 LM 跑通 `simple_evaluate`。
- 工具集至少实现 `Calculator` 与 `CodeExec`（可带严格限制）的可测试版本；`WebSearch` 有可注入的离线实现。
- 新增测试可通过；文档中若有新增目录/约定，在 `docs/PROJECT_PLAN_CN.md` 与 `docs/PROJECT_PLAN_EN.md` 中保持同步更新。

### 13.8 Phase 2 实际进度记录（2026-12-16，补充）

> 以下记录 Phase 2 收尾时的实际交付物，以及相对 13.7 DoD 的对照。

- **已完成/已验证**
  - `AgentTask` 脚手架：`lm_eval/api/agent_task.py`
    - `AgentStep` / `AgentTaskMixin` / `AgentTask(Task)` / `ConfigurableAgentTask(ConfigurableTask)`
    - 包含 `init_trace` / `render_prompt` / `parse_model_output` / `step_once` / `is_finished` / `construct_requests` / `process_results` 等接口
    - `construct_requests` 使用 `metadata=(task_name, doc_id, repeats)`，`repeats` 为 `int`
    - `process_results` 只返回数值指标（`exact_match`）+ `mean` 聚合，trace 不进入聚合指标
  - 工具集：`lm_eval/tools/`
    - `base.py`：`Tool` / `ToolResult` 统一接口
    - `calculator.py`：AST 白名单计算器
    - `code_exec.py`：子进程 + 超时 + 输出截断 + 基础危险 token 拦截；明确标注为“受限执行器，不是强沙箱”
    - `web_search.py`：离线 corpus stub，token 打分，不访问外网
  - 3 个离线 Agent 示例任务，可被 `TaskManager` 发现并用 dummy LM 跑通 `simple_evaluate`
    - `lm_eval/tasks/agent_math/`：算术题 + `FINAL:` 答案
    - `lm_eval/tasks/agent_code_fix/`：代码修复 + 本地 stdout 校验
    - `lm_eval/tasks/agent_doc_qa/`：离线 corpus + `web_search` stub 证据注入
  - 测试（`.venv` 已通过）
    - `tests/test_agent_task_scaffold.py`：`8 passed`（含边界用例）
    - `tests/test_agent_tools.py`：`5 passed`
    - `tests/test_agent_code_fix_task.py`：`2 passed`
    - `tests/test_agent_doc_qa_task.py`：`2 passed`
    - `tests/test_trace_recorder.py`：`1 passed`
    - 合并运行 `15 passed`（本机 `TaskManager` 扫描较慢）

- **Phase 3 预适配（不算 Phase 3 完整交付）**
  - `lm_eval/memory/trace_recorder.py`：JSONL trace 记录器（字段包含 `timestamp/run_id/task_id/model_name/task_name/trace/final_answer/score`）
  - `tests/test_trace_recorder.py`：`1 passed`
  - `scripts/export_agent_traces.py`：从 `log_samples` 导出简化 trace JSONL；不修改 evaluator 主流程
  - `scripts/demo_agent_multistep_trace.py`：离线多步演示（`tool_call -> observation -> FINAL`），由 `step_once(..., tools=...)` 产生真实工具观察并落盘

- **DoD 对照（13.7）**
  - ✅ 可复用 `AgentTask` 基类 + 3 个离线示例任务（YAML/实现），registry 可发现且 dummy LM 可跑通 `simple_evaluate`
  - ✅ 工具集包含 `Calculator` / `CodeExec`，并额外提供离线 `WebSearch` stub
  - ✅ 本地离线可测，无外网依赖（`TaskManager` 首次扫描较慢，但评测可完成）
  - ✅ Phase 2 测试已补齐并通过，包含基类/工具/任务 smoke 与边界用例

- **本次收尾补齐**
  - 优先级 1：新增 `scripts/demo_agent_multistep_trace.py`，离线展示 `pending -> calling -> observing -> finished` 的多步轨迹；已跑通 3 条样本。
  - 优先级 2：`tests/test_agent_task_scaffold.py` 增加 `parse_model_output` 空/坏 JSON/非 dict/非法 `tool_call` 与 `step_once` 缺字段/工具异常的边界测试。
  - 优先级 3：新增 `docs/PHASE2_AGENT_EVAL_USAGE.md`，汇总测试、任务 smoke、trace 导出与多步 demo 命令，并在 `docs/README.md` 增加入口。
  - 优先级 4：在 `lm_eval/tools/code_exec.py` 明确“受限执行器、非强沙箱”的安全边界；使用说明文档同步威胁模型说明。

- **行为补齐说明**
  - `AgentTask` 读取 metadata 中的 `stop_keywords`；`is_finished()` 按模型步数（而非 trace 总长度）判断 `max_steps` 边界。
  - `step_once()` 支持传入 `tools` 映射时执行工具调用并写入 `observation`，同时记录 `raw_output`；未知工具记录错误 observation 而不崩溃。
  - `construct_requests()` 在 metadata 缺省时补齐 `doc_id/repeats`，并对非法 metadata 形状做显式校验。

- **当前边界 / 后续待做（不属于本次 DoD 阻塞）**
  - 当前仍是 Phase 2 脚手架形态：单轮 `generate_until` + 结构化轨迹/解析接口 + 离线评分闭环；尚未把完整多轮 ReAct 编排接入 harness 调度。
  - Trace 已有记录器与导出脚本，但尚未接入 evaluator 主流程自动落盘（计划 Phase 3 推进）。
  - `CodeExecTool` 只适合可信本地离线评测 fixture，不适合执行不可信代码；容器/系统调用级隔离不在 Phase 2 范围。

## 14. Phase 3 开工清单（可直接照着做）

### 14.1 目录与文件落点（与现有仓库对齐）
- **Trace（在 Phase 2 预适配基础上扩展）**：
  - `lm_eval/memory/trace_recorder.py`：保留现有 JSONL 记录能力，补齐 schema/version 字段与写入选项
  - （可选）`lm_eval/memory/trace_schema.py`：统一 trace record / step 字段定义与轻量校验（不引入重依赖）
- **Judge**：
  - `lm_eval/judge/__init__.py`
  - `lm_eval/judge/base.py`：定义 `JudgeResult`（`score` 0~1、`passed`、`comment`、`meta`）与统一接口
  - `lm_eval/judge/openai_compatible.py`：OpenAI-compatible Chat Completions 调用（支持 `base_url` / `api_key` / `model` / `timeout`）
  - （可选）`lm_eval/judge/mock.py`：离线测试用 MockJudge
- **评测主流程接入点（谨慎改动，默认行为不变）**：
  - `lm_eval/evaluator.py`：在 `simple_evaluate` / `evaluate` 增加可选 trace/judge 参数与落盘逻辑（默认关闭）
  - `lm_eval/_cli/run.py`：CLI 参数透传（trace 输出路径、judge 开关/阈值等）；`lm_eval/__main__.py` 仅是入口，不作为主要改动点
  - （可选）`lm_eval/loggers/evaluation_tracker.py`：仅当需要与现有结果目录/命名体系对齐时再接入；不把 trace 文本混入结果聚合
  - 原则：不破坏现有任务评测；Trace/Judge 默认关闭，仅 agent 任务/显式开启时生效
- **脚本/示例**：
  - 复用 `scripts/export_agent_traces.py`（保留离线导出）
  - 新增 `scripts/run_agent_judge_demo.py`（或同类命名）：用 MockJudge/可配置 API 对 agent trace 做打分演示
- **测试**：
  - `tests/test_trace_schema_or_recorder.py`（可扩展现有 recorder 测试）
  - `tests/test_judge_mock.py` / `tests/test_judge_openai_compatible.py`（HTTP mock，不走真实网络）
  - `tests/test_agent_trace_integration.py`（dummy LM + mock judge，验证可选落盘/打分）

> 注意：继续沿用 `lm_eval/` 包内扩展与 `scripts/` 脚本结构；不要新增 `src/`。

### 14.2 Trace 系统（Phase 3 目标：从“脚本导出”到“主流程可选落盘”）
- **Schema 标准化（向后兼容 Phase 2）**：
  - record 级字段建议：`schema_version`、`timestamp`、`run_id`、`task_name`、`task_id`、`doc_id`、`model_name`、`trace`、`final_answer`、`task_score`、`judge`（可空）、`extra`
  - step 级字段建议复用 Phase 2：`step`、`state`、`thought`、`tool_call`、`observation`、`final`、`raw_output`（可选）
  - 兼容要求：Phase 2 已有 `score` 字段保留为 alias（读取兼容；新写入时 `task_score` 为规范字段，同时写 `score` 以兼容旧读取逻辑），不得破坏现有 `TraceRecorder.load_traces()` / 导出脚本
- **主流程自动落盘（默认关闭）**：
  - 在 `simple_evaluate`/`evaluate` 增加可选参数（例如 `agent_trace_output`），开启后自动写 JSONL；CLI 通过 `lm_eval/_cli/run.py` 透传
  - **`log_samples=False` 时也允许单独写 agent trace**：trace 落盘由 `agent_trace_output`（或等价开关）独立控制，不依赖 `log_samples`；两者可同时开启，也可只开其一
  - 仅对 agent 任务或存在 trace 的样本写入；普通任务不受影响
  - 写盘失败策略要明确（默认报错，避免静默丢 trace）；如支持 warning 模式需在文档/参数中标注
- **边界**：
  - trace 文本/工具日志/Judge 评语 **不得**进入 `process_results` 聚合指标
  - 主流程集成优先做“可观测 + 可导出”，不在 Phase 3 强行引入完整多轮 ReAct 调度
  - 不修改现有任务语义，不改变 `simple_evaluate` 默认返回结构（除显式开启的新字段/文件）

### 14.3 LLM-as-Judge（可离线测试，真实 API 可配置）
- **接口设计**：
  - 输入：`question` / `model_answer` / `reference`（可选）/ `trace`（可选）/ rubric
  - 输出：`score`（0~1 浮点）、`passed`（bool，可按阈值计算）、`comment`（简短评语）、`raw_response` 或 `meta`
- **实现策略**：
  - 优先做 OpenAI-compatible 通用实现，覆盖国内兼容接口（如阿里百炼/智谱/月之暗面等），MVP 不绑定单一厂商 SDK
  - 通过环境变量或 CLI 参数传入 `api_key`/`base_url`/`model`；代码中不写死密钥，不在日志中打印密钥
  - 超时、HTTP 错误、非 JSON/坏 JSON、分数越界要有清晰异常或可配置降级策略
- **测试策略**：
  - 单测使用 MockJudge / HTTP mock，保证 CI/本地无网可跑
  - 真实 API 仅作为手工 smoke（可选），不进入默认测试

### 14.4 评测流程集成（阈值判定）
- **接入方式（建议最小侵入）**：
  - 在样本结果可用的位置调用 Judge（例如 agent 任务样本构建后、写 trace 前），生成 `judge.score` 与 `judge.comment`
  - 聚合指标固定使用 **`judge_score`**（0~1 浮点，mean 聚合）；`passed` 由阈值派生，不单独作为默认聚合指标（后续如需可扩展 `judge_pass_rate`）
- **阈值与指标**：
  - 配置项示例：`judge_threshold=0.7`（CLI 参数优先；任务 metadata 可作为后续扩展）
  - 阈值比较规则需在代码/文档中写明（建议 `score >= threshold` 为 pass）
  - `comment` 仅写入 trace JSONL / 样本 `judge` 字段，不参与聚合
- **samples / trace 字段建议（明确约定）**：
  - **Trace JSONL（`agent_trace_output`）**：顶层保留 Phase 2 字段；`task_score` 为规范任务分数字段，同时写 `score` 作为 legacy alias。新增嵌套对象 `judge`：
    - `judge.score`：judge 分数（0~1）
    - `judge.passed`：是否通过阈值
    - `judge.threshold`：实际使用阈值（如 0.7）
    - `judge.comment`：简短评语
    - `judge.model` / `judge.meta`（可选）：judge 模型与元信息
  - **Harness `log_samples` 样本（`results["samples"]`）**：仅把 `judge_score` 作为数值 metric（进入聚合）；完整 judge 信息放在样本对象的 `judge` 字段（非 metric），例如 `judge.comment/passed/threshold`，避免把文本混入 metrics
  - 两处的 `judge.score` / `judge_score` 数值应一致；`comment` 不进入 `process_results` / aggregation
- **失败策略（需在实现中明确）**：
  - 默认建议 fail-closed（配置了 judge 但调用失败则报错），避免误报通过
  - 可选 fail-open 仅用于调试，并在输出中明确标记（不作为默认）

### 14.5 测试清单（Phase 3）
- **Trace**：
  - 记录器写入/读取 JSONL；新增字段不破坏 Phase 2 旧记录（含旧 `score` 字段兼容）
  - 开启 trace 输出时，agent 任务评测会生成 JSONL 文件（dummy LM，无网）
  - `log_samples=False` 且 `agent_trace_output` 开启时，仍能生成 agent trace JSONL
- **Judge**：
  - MockJudge 返回稳定分数与评语
  - OpenAI-compatible 客户端请求构造正确（HTTP mock）
  - 超时/非 200/坏 JSON/分数越界的错误处理
- **集成**：
  - dummy LM + mock judge 跑通一个 agent 任务，断言数值指标包含 `exact_match` 与 `judge_score`
  - 阈值边界：`0.69 fail / 0.7 pass`（比较规则在文档/代码中写明）
  - 断言 `judge.comment` 不进入聚合指标
- **回归**：
  - 现有 Phase 2 测试保持通过
  - 默认不启用 trace/judge 时，现有非 agent 任务行为不变

### 14.6 Phase 3 产出“完成定义”（DoD）
- Trace 系统可在评测主流程中按开关自动落盘（JSONL），并与 Phase 2 trace 结构兼容（含旧 `score` 字段）。
- `log_samples=False` 时仍可通过独立 trace 开关写出 agent trace。
- LLM-as-Judge 有统一接口与 OpenAI-compatible 实现；无网环境可用 MockJudge 完成测试。
- 评测流程支持 judge 阈值判定（默认 `score < 0.7` 为 fail），并输出数值指标 `judge_score`。
- Judge 评语/trace 文本不进入聚合指标；失败策略明确且可测试。
- 新增测试通过，`docs/PROJECT_PLAN_CN.md` 与 `docs/PROJECT_PLAN_EN.md` 同步更新。


### 14.7 Phase 3 实际进度记录（2026-12-17，2026-12-18 更新）

- **14.1（已完成并推送）**
  - commit `9ac05bb7`（`origin/main` 已验证）：新增 `lm_eval/judge/*`、`lm_eval/memory/trace_schema.py`、`scripts/run_agent_judge_demo.py` 及 3 个测试文件；`docs/PROJECT_PLAN_CN/EN.md` 补充了 Phase 3 14.1-14.6 规划。

- **14.2 Trace 主流程接入（已完成并推送：`10f3c489`）**
  - `lm_eval/memory/trace_recorder.py`：兼容 Phase 3 字段（`schema_version`、`task_score` 规范字段 + `score` legacy alias、`doc_id`、`judge`）；`load_traces()` 读取旧 Phase 2 记录时自动补齐 alias。
  - `lm_eval/evaluator.py` / `simple_evaluate` / `evaluate`：新增可选参数 `agent_trace_output`、`judge`、`judge_threshold`、`model_name`（默认关闭）；`agent_trace_output` 独立于 `log_samples`，`log_samples=False` 时也可写 agent trace JSONL；仅 agent 样本写 trace；trace 在 rank 0 汇总后落盘。
  - `lm_eval/config/evaluate_config.py` + `lm_eval/_cli/run.py`：新增并透传 `--agent_trace_output`、`--judge_model`、`--judge_base_url`、`--judge_timeout`、`--judge_threshold`。
  - `lm_eval/api/agent_task.py`：聚合声明补充 `judge_score`（mean，higher_is_better=True），供启用 judge 时输出数值聚合指标。

- **14.4 Judge 接入（已完成并推送：`10f3c489`；边界测试见 14.8）**
  - evaluator 在 agent 样本上可选调用 judge，写入数值 metric `judge_score`（mean 聚合）；完整 judge 信息写入样本 `judge` 字段与 trace JSONL `judge` 对象；`comment` 不进入聚合指标。
  - 阈值边界按 `score >= threshold` 判定（默认 `0.7`）；`judge_score` 数值与 trace 中 `judge.score` 一致。
  - 失败策略当前为 fail-closed（judge 调用异常直接向上抛出，不静默吞掉）；尚未提供显式 fail-open 开关（如后续支持需文档/参数明确标记）。

- **测试（本地验证）**
  - `tests/test_trace_recorder.py tests/test_trace_schema_or_recorder.py tests/test_judge_mock.py tests/test_judge_openai_compatible.py`：`12 passed`
  - `tests/test_agent_task_scaffold.py tests/test_agent_code_fix_task.py tests/test_agent_doc_qa_task.py tests/test_agent_tools.py`：`17 passed`（TaskManager 扫描较慢）
  - `tests/test_agent_trace_integration.py`：`8 passed`（含 14.8 新增回归，详见 14.8）
  - `tests/test_cli_subcommands.py -k "agent_trace or judge"`：`5 passed`

- **当前状态 / 下一步（2026-12-18 更新）**
  - 14.2/14.4 代码与测试已提交并推送：`10f3c489`（`origin/main` 已验证）。
  - CLI 端到端 smoke 已完成：`--agent_trace_output` 独立落盘、真实 OpenAI-compatible judge 调用（本地 mock HTTP + OpenRouter 免费模型）均已跑通。
  - fail-open 明确不在 Phase 3 范围：保持 fail-closed，judge 异常直接向上抛出。
  - 14.8 的补齐测试/文档已提交并推送：`4f53368d`（`origin/main` 已验证）。


### 14.8 Phase 3 验收补齐记录（2026-12-18，本地）

- **14.4/14.5 补齐项（已做）**
  - 新增回归测试：启用 `agent_trace_output`/judge 时，**非 agent 任务不触发 judge**、不写 agent trace 记录（`tests/test_agent_trace_integration.py`，含真实非 agent `Task` 回归）。
  - 新增 CLI wiring 测试：`run` 子命令构造 `OpenAICompatibleJudge`，并将 `agent_trace_output/judge/judge_threshold` 透传给 `simple_evaluate`（`tests/test_cli_subcommands.py`）。
  - 新增本地 OpenAI-compatible **端到端 smoke 测试**（本地 HTTP server + `OpenAICompatibleJudge` + `simple_evaluate`），验证聚合 `judge_score` 与 trace JSONL 的 `judge` 字段一致。
  - 补齐 judge 超时异常单测与 trace 写盘失败不静默吞掉的单测。

- **云端 smoke（OpenRouter 免费模型，实测通过）**
  - 同一个免费模型同时作为被测模型与 judge，跑通 Phase 2（agent 任务）+ Phase 3（judge）完整链路。
  - 可用模型：`nvidia/nemotron-3.5-super-vl:free`（`agent_math`，`exact_match`/`judge_score` 均 0.6667）、`nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free`（`agent_doc_qa`，均 1.0）、`recursive/flint-v1.1:free`（`agent_math`，均 0.5，需 `--judge_timeout 120`）。
  - Phase 2 被测模型走 `openai-completions` + `tokenizer_backend=None`（OpenRouter 支持 `/v1/completions`）；judge 走 `OpenAICompatibleJudge` + `/v1/chat/completions`。
  - 排除项：`google/gemma-4-*:free`（地区限制/限流）、`~z-ai/glm-latest:free`（上游 429）、`nvidia/nemotron-3-ultra-550b-a55b:free`（超时后返回非 choices 负载）、`nvidia/nemotron-3.5-lightning:free`（推理模型，`max_gen_toks=128` 内 `text` 为空）。
  - 汇总文件：`outputs/cloud_llm_smoke_summary.md`；详细用法见 `docs/PHASE3_TRACE_JUDGE_USAGE.md`。

- **本次验证（通过）**
  - `pytest tests/test_trace_recorder.py tests/test_trace_schema_or_recorder.py tests/test_judge_mock.py tests/test_judge_openai_compatible.py -q`（12 passed）
  - `pytest tests/test_agent_trace_integration.py tests/test_cli_subcommands.py -k "agent_trace or judge or wires_judge_and_agent_trace" -q`（13 passed, 86 deselected）
  - `pytest tests/test_judge_openai_compatible.py tests/test_agent_trace_integration.py tests/test_trace_recorder.py tests/test_trace_schema_or_recorder.py tests/test_judge_mock.py -q`（20 passed）
  - `pytest tests/test_agent_task_scaffold.py tests/test_agent_code_fix_task.py tests/test_agent_doc_qa_task.py tests/test_agent_tools.py -q`（17 passed，Phase 2 回归）
  - `pytest tests/test_openrouter_integration.py -q`（2 passed，真实 OpenRouter；读取 `.env`/环境变量 `OPENAI_API_KEY`；无 key/占位值或限流/超时等瞬时错误时自动 skip）

- **仍保留的边界（明确）**
  - Judge **fail-closed**（异常直接抛出），Phase 3 不提供 fail-open 开关；`passed` 不单独作为默认聚合指标。
  - 真实云端 smoke/集成测试可通过 `.env` 中的 OpenRouter 配置运行（`tests/test_openrouter_integration.py`，`network/openrouter` 标记）；缺少 key/占位值或遇到限流/超时等瞬时错误时自动 skip，CI 无 key 时不阻塞。本地 mock HTTP 单测仍保留。
  - 完整多轮 ReAct 调度、Mem0/Qdrant、CI 回归阻断与 dashboard 不在 Phase 3 范围。
