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
- 详细计划：[Phase 1 环境准备与原版跑通计划](./PHASE1_ENV_SETUP_PLAN.md)

### Phase 2：自定义 Agent 考题
- 实现 `AgentTask` 基类（状态机：pending → thinking → calling → observing → finished）
- 开发工具集（WebSearch、CodeExec、Calculator）
- 实现 2–3 个业务相关评测任务（如医疗文献搜索、代码修复、API 编排）
- 编写任务单元测试
- 详细计划：[Phase 2 自定义 Agent 考题计划](./PHASE2_AGENT_EVAL_PLAN.md)

### Phase 3：LLM-as-Judge + 轨迹系统
- 设计 `Trace` 数据结构，记录完整答题轨迹
- 接入国内大模型 API（阿里百炼/智谱/月之暗面等）做 LLM-as-Judge
- 集成 Judge 到评测流程，支持阈值判定（如 score < 0.7 判 fail）
- 详细计划：[Phase 3 Trace 与 Judge 计划](./PHASE3_TRACE_JUDGE_PLAN.md)

### Phase 4：Mem0 长短期记忆集成
- 部署 Qdrant + PostgreSQL（Docker Compose）
- 初始化 Mem0 开源版（自建后端，不依赖其云 API）
- 集成短期记忆（SQLite 记录本次 Trace）
- 任务结束后将关键轨迹写入 Mem0 长期记忆
- 评测前从 Mem0 检索相关记忆注入 Prompt（Few-shot）
- 详细计划：[Phase 4 Mem0 长短期记忆集成计划](./PHASE4_MEM0_MEMORY_PLAN.md)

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

Phase 2 的详细开工清单、文件落点、验证命令与验收标准已迁移至独立文档：

- **[Phase 2 自定义 Agent 考题计划](./PHASE2_AGENT_EVAL_PLAN.md)**：包含 Scope、Current state、TODO、File layout、CLI/config、Tests、DoD、Risks。

本章节在总计划中不再重复 Phase 2 的详细实施内容，请参阅上述独立 plan 文档。

---

## 14. Phase 3 开工清单（可直接照着做）

Phase 3 的详细开工清单、文件落点、验证命令与验收标准已迁移至独立文档：

- **[Phase 3 Trace 与 Judge 计划](./PHASE3_TRACE_JUDGE_PLAN.md)**：包含 Scope、Current state、TODO、File layout、CLI/config、Tests、DoD、Risks。

本章节在总计划中不再重复 Phase 3 的详细实施内容，请参阅上述独立 plan 文档。
