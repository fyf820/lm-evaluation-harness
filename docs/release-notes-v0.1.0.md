# Release v0.1.0 — GitHub Release Notes (Documentation Record)

> 本文档为 GitHub Release v0.1.0 的发布说明记录。由于本阶段不实际提交 GitHub Release（无网络/权限），此文件作为本地记录保留；如需发布，可将内容复制到 GitHub Releases 页面。

## 🚀 v0.1.0 — AI Agent 自动化评测平台首个正式版本

发布日期：2026-12-19

### 概述

本版本标志着 AI Agent 自动化评测与持续集成（CI）平台的首个正式发布。基于 `lm-evaluation-harness` (EleutherAI) 魔改，构建面向 AI Agent 的回归评测与 CI 平台，核心目标：让 AI Agent 不只是"能跑通"，更要"**可量化、可回溯、可阻断退步**"。

### 新增功能（按 Phase）

#### Phase 1: 环境准备 + 原版 harness 跑通
- Python 3.12 虚拟环境 + pip 镜像源配置
- 原版 `lm-evaluation-harness` 单轮评测任务本地跑通

#### Phase 2: 自定义 Agent 考题
- `AgentTask` 基类（状态机：pending → thinking → calling → observing → finished）
- 工具集：Calculator、CodeExec、WebSearch（离线 stub）
- 示例任务：`agent_math`、`agent_code_fix`、`agent_doc_qa`
- 任务单元测试

#### Phase 3: LLM-as-Judge + 轨迹系统
- `Trace` 数据结构（JSONL，schema v2），记录完整答题轨迹
- LLM-as-Judge 接入（OpenAI-compatible API，支持国内大模型）
- `judge_score` 数值指标（0~1，mean 聚合）
- Judge 阈值判定（默认 score < 0.7 判 fail）
- `--agent_trace_output` 可选 trace JSONL 落盘

#### Phase 4: Mem0 长短期记忆集成
- 短期记忆：SQLite 后端（`SqliteShortTermMemory`）
- 长期记忆：Mem0 library 模式 + 外部 Qdrant 向量库
- 评测前记忆注入（Few-shot，默认关闭）
- 评测后关键轨迹写回（best_effort/strict 策略）
- 指标：`memory_hit_rate`、`memory_write_count`
- `memory_scope` 隔离：task / model / run

#### Phase 5: GitHub Actions CI 集成
- 自定义 GitHub Action（`.github/actions/agent-eval/action.yml`）
- CI 工作流（`.github/workflows/agent-eval.yml`），`pull_request` 触发
- 基线对比逻辑（main vs PR 分支），可配置阈值
- 长期回归检测脚本（`scripts/check_longterm_regression.py`）：Z-Score + 连续下降趋势
- PR 自动注释评测报告（Markdown）
- 能力回归阻断逻辑（fail-closed）

#### Phase 6: 可视化看板 + 文档 + 发布
- **Streamlit 看板** (`streamlit_app.py`)：模型对比、记忆命中率、轨迹回放
  - 只读数据源，不写入 `outputs/` 或 Mem0
  - 可选 `[dashboard]` 依赖组（`streamlit`, `pandas`, `plotly`）
- **README.md**：项目定位、快速开始、阶段进展、模块说明、贡献与发布
- **`docs/architecture.md`**：系统架构、记忆架构、数据流（Mermaid 图表）
- **`CONTRIBUTING.md`**：行为准则、环境搭建、代码风格、测试要求、PR 流程
- **`.github/ISSUE_TEMPLATE/`**：bug_report、feature_request、task_proposal
- **`.github/pull_request_template.md`**
- **向上游 PR 准备（文档记录）**：新增中文 Agent 任务（`agent_math_zh`、`agent_doc_qa_zh`）的文件与提交规范说明已保留，本阶段不实际提交 PR

### 安装

```powershell
# 基础安装
git clone https://github.com/<your-org>/lm-evaluation-harness.git
cd lm-evaluation-harness
python3.12 -m venv .venv
.venv\Scripts\Activate.ps1
pip install -e .

# 启动看板（可选）
pip install -e ".[dashboard]"
.venv\Scripts\python.exe -m streamlit run streamlit_app.py --server.port 8501
```

### 向后兼容性

- 无破坏性变更；Phase 1-5 原有测试全部通过
- 不新增 `src/` 目录；新增代码放 `lm_eval/`、`scripts/`、根目录
- Streamlit 依赖仅在 `[dashboard]` extra 中，不污染核心依赖

### 已知问题

- Streamlit 依赖较重，国内环境若 PyPI 不可直连需配置 pip 镜像源
- 看板为只读数据源，不触发重新评测；如需在看板内触发评测，需单独设计写入路径与并发控制
- 向上游 PR 未实际提交，仅保留文档记录；如需提交，需遵循 `lm-evaluation-harness` 上游审核标准与 CLA

### 资产

本 Release 不附含任何敏感信息（无密钥、token 或 `.env` 真实内容）。

### 链接

- [CHANGELOG.md](../CHANGELOG.md) - 完整变更日志
- [docs/PHASE6_DASHBOARD_DOCS_PLAN.md](../PHASE6_DASHBOARD_DOCS_PLAN.md) - Phase 6 详细计划
- [docs/architecture.md](../architecture.md) - 系统架构文档
