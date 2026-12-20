# 系统架构 / System Architecture

本文档使用 Mermaid 图表描述 AI Agent 自动化评测平台（Phase 1-6）的系统架构、记忆架构与数据流。

This document uses Mermaid diagrams to describe the AI Agent automated evaluation platform (Phase 1-6) system architecture, memory architecture, and data flow.

## 1. 总体架构 / Overall Architecture

```mermaid
flowchart TB
    subgraph UI["用户界面 / User Interface"]
        CLI["CLI: lm-eval run"]
        Dashboard["Streamlit 看板<br/>streamlit_app.py"]
    end

    subgraph EVAL["评测引擎 / Evaluation Engine"]
        SimpleEval["simple_evaluate() / evaluate()"]
        AgentTask["AgentTask 基类<br/>lm_eval/api/agent_task.py"]
        Tasks["Agent 考题集<br/>lm_eval/tasks/agent_*"]
        Tools["工具沙箱<br/>lm_eval/tools/*"]
    end

    subgraph TRACE["轨迹与评分 / Trace & Judge"]
        TraceRecorder["Trace Recorder<br/>lm_eval/memory/trace_recorder.py"]
        Judge["LLM-as-Judge<br/>lm_eval/judge/*"]
    end

    subgraph MEMORY["记忆系统 / Memory System (Phase 4)"]
        ShortTerm["短期记忆 SQLite<br/>lm_eval/memory/short_term_sqlite.py"]
        LongTerm["长期记忆 Mem0 + Qdrant<br/>lm_eval/memory/mem0_store.py"]
    end

    subgraph CI["持续集成 / CI (Phase 5)"]
        Workflow["GitHub Actions<br/>.github/workflows/agent-eval.yml"]
        Baseline["基线对比<br/>lm_eval/utils/baseline_compare.py"]
        Regression["长期回归检测<br/>scripts/check_longterm_regression.py"]
        Report["PR 报告注释<br/>scripts/gen_eval_report.py"]
    end

    subgraph DATA["数据产物 / Data Outputs"]
        Outputs["outputs/ 目录<br/>JSON/JSONL 结果与 trace"]
    end

    CLI --> SimpleEval
    Dashboard --> Outputs
    SimpleEval --> AgentTask
    AgentTask --> Tasks
    AgentTask --> Tools
    SimpleEval --> TraceRecorder
    SimpleEval --> Judge
    SimpleEval --> ShortTerm
    SimpleEval --> LongTerm
    TraceRecorder --> Outputs
    Judge --> Outputs
    ShortTerm --> LongTerm
    Workflow --> SimpleEval
    Workflow --> Baseline
    Workflow --> Regression
    Workflow --> Report
    Baseline --> Outputs
    Regression --> Outputs
    Report --> Outputs
    Dashboard --> Outputs

    classDef default fill:#f9f9f9,stroke:#333,stroke-width:2px;
    classDef phase5 fill:#e1f5fe,stroke:#0277bd,stroke-width:2px;
    classDef phase4 fill:#e8f5e9,stroke:#2e7d32,stroke-width:2px;
    classDef phase3 fill:#fff3e0,stroke:#ef6c00,stroke-width:2px;
    class Workflow,Baseline,Regression,Report phase5;
    class ShortTerm,LongTerm phase4;
    class TraceRecorder,Judge phase3;
```

### 图例 / Legend

| 颜色 | 对应阶段 |
|------|---------|
| 默认 | Phase 1-2（环境、AgentTask、任务、工具） |
| 深蓝 | Phase 3（Trace + LLM-as-Judge） |
| 绿色 | Phase 4（Mem0 长短期记忆） |
| 浅蓝 | Phase 5（GitHub Actions CI 集成） |

## 2. 记忆架构 / Memory Architecture

```mermaid
flowchart LR
    subgraph Pre["评测前 / Before Evaluation"]
        Retrieve["检索相关记忆<br/>memory.search()"]
        Inject["注入 Prompt<br/>Few-shot / build_memory_context"]
    end

    subgraph Run["评测运行 / During Evaluation"]
        Agent["Agent 运行<br/>construct_requests() → 模型输出"]
        Trace["记录轨迹<br/>Trace Recorder → JSONL"]
        JudgeScore["Judge 打分<br/>judge_score (0~1)"]
    end

    subgraph Post["评测后 / After Evaluation"]
        WriteBack["写回关键轨迹<br/>memory.add() best_effort/strict"]
        Store["持久化<br/>Mem0 + Qdrant / SQLite 历史"]
    end

    subgraph Detect["退步检测 / Regression Detection (Phase 5)"]
        ZScore["Z-Score 检测"]
        Trend["连续下降检测"]
        Block["回归阻断<br/>CI check 失败"]
    end

    Retrieve --> Inject
    Inject --> Agent
    Agent --> Trace
    Trace --> JudgeScore
    JudgeScore --> WriteBack
    WriteBack --> Store
    Store --> ZScore
    ZScore --> Trend
    Trend --> Block
```

### 关键设计点 / Key Design Points

- **只读看板**：Streamlit 看板仅读取 `outputs/` 下的 JSON/JSONL 产物，不写入任何数据，避免与 Phase 4/5 的写回逻辑冲突。
- **冷启动保护**：首次运行无历史基线时，`is_regression = false`，不阻断合并。
- **作用域隔离**：支持 `--memory_scope {task,model,run}`，避免不同任务/模型/运行之间的记忆污染。
- **写回策略**：默认 `best_effort`（写入失败仅记录 warning，不中断评测）；`strict` 需显式开启。

## 3. 数据流 / Data Flow

```mermaid
sequenceDiagram
    participant User as 用户 / CI
    participant CLI as CLI / 工作流
    participant Eval as 评测引擎<br/>simple_evaluate()
    participant Agent as AgentTask<br/>+ 工具沙箱
    participant Trace as Trace Recorder<br/>JSONL
    participant Judge as LLM-as-Judge
    participant Mem as 记忆系统<br/>Mem0 + Qdrant / SQLite
    participant Out as outputs/<br/>JSON / JSONL
    participant Dash as Streamlit 看板

    User->>CLI: 触发评测<br/>(--model --tasks --agent_trace_output<br/>--memory_inject --memory_write)
    CLI->>Eval: simple_evaluate()
    Eval->>Agent: construct_requests()
    Agent->>Mem: 检索记忆 (search)
    Mem-->>Agent: 返回相关记忆 (top-K)
    Agent->>Eval: 模型输出
    Eval->>Trace: 写入轨迹 JSONL
    Eval->>Judge: 请求打分
    Judge-->>Eval: judge_score / comment
    Eval->>Mem: 写回关键轨迹 (add)
    Eval->>Out: 输出结果 JSON + trace JSONL
    CI->>CI: 基线对比 + 回归检测
    CI->>CI: PR 注释报告 / 阻断合并
    Dash->>Out: 只读读取结果与 trace
    Dash-->>User: 模型对比 / 记忆命中率 / 轨迹回放
```

## 4. 目录布局 / Directory Layout

```
lm-evaluation-harness/
├── README.md                      # 项目定位、快速开始、阶段进展、模块说明、贡献与发布
├── streamlit_app.py               # Phase 6 Streamlit 看板（模型对比、记忆命中率、轨迹回放）
├── pyproject.toml                 # 项目元数据 + [dashboard] 可选依赖
├── .github/
│   ├── workflows/agent-eval.yml   # Phase 5 CI 工作流
│   └── actions/agent-eval/        # Phase 5 自定义 Action
├── lm_eval/
│   ├── api/agent_task.py          # AgentTask 基类 (Phase 2)
│   ├── judge/                     # LLM-as-Judge (Phase 3)
│   ├── memory/                    # 记忆系统 (Phase 4)
│   │   ├── trace_recorder.py
│   │   ├── short_term.py
│   │   ├── short_term_sqlite.py
│   │   ├── long_term.py
│   │   ├── mem0_store.py
│   │   └── mock_store.py
│   ├── utils/baseline_compare.py  # 基线对比 (Phase 5)
│   └── tasks/agent_*              # Agent 示例任务 (Phase 2)
├── scripts/
│   ├── check_longterm_regression.py   # Phase 5 长期回归检测
│   ├── gen_eval_report.py             # Phase 5 PR 报告生成
│   ├── run_agent_memory_demo.py       # Phase 4 离线演示
│   └── run_agent_judge_demo.py        # Phase 3 离线演示
├── outputs/                       # 评测结果、trace、CI 报告产物（看板只读数据源）
├── tests/
│   ├── test_streamlit_app.py      # Phase 6 看板数据层测试
│   ├── test_check_longterm_regression.py
│   ├── test_baseline_compare.py
│   └── ...                        # Phase 1-5 原有测试
├── docs/
    ├── PHASE*_PLAN.md             # 各阶段详细计划
    ├── architecture.md            # 本文档：系统架构、记忆架构、数据流
    └── CONTRIBUTING.md            # 贡献指南（副本，主文件在根目录）
```

## 5. 技术栈 / Tech Stack

| 层级 | 选型 | 说明 |
|------|------|------|
| 语言 | Python 3.12 | 核心运行环境 |
| 评测引擎 | lm-evaluation-harness (魔改) | 继承 `Task` 类扩展 |
| Agent 编排 | 自研 `AgentTask` 基类 | 状态机：pending → thinking → calling → observing → finished |
| Judge | OpenAI-compatible LLM API | 国内大模型兼容接口，MockJudge 离线测试 |
| 向量数据库 | Qdrant | Mem0 长期记忆后端 (Docker Compose) |
| 关系型/短期存储 | SQLite | 短期 trace 轨迹 + 历史得分 |
| 记忆库 | Mem0 (library 模式) | 事实抽取 + 向量检索 |
| CI/CD | GitHub Actions | 自定义 Action，PR 触发评测与回归阻断 |
| 可视化 | Streamlit + Plotly + Pandas | `[dashboard]` 可选依赖，只读看板 |

> 注：Streamlit 依赖作为可选 extra `[dashboard]`，不污染核心依赖，Phase 1-5 无 UI 环境不受影响。
