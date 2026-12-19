# Phase 4 Mem0 长短期记忆集成计划 / Phase 4 Mem0 Memory Integration Plan

本页仿照 `docs/PHASE2_AGENT_EVAL_USAGE.md` 与 `docs/PHASE3_TRACE_JUDGE_USAGE.md`，汇总 Phase 4 的待办事项、文件落点、接线点、验收标准（DoD）与验证命令。所有命令默认在仓库根目录执行并使用 `.venv`。**本文是计划（plan），所列脚本/测试/服务在实现前并不存在，验证命令需在对应 TODO 完成后才可执行。**

This page mirrors the style of the Phase 2/3 docs and collects the Phase 4 TODOs, file layout, integration points, definition of done (DoD), and verification commands. Commands assume the repo root and `.venv`. **This is a plan: the listed scripts/tests/services do not exist until implemented; verification commands are executable only after their TODOs land.**

## 范围 / Scope

Phase 4 目标（对应 `docs/PROJECT_PLAN_CN.md` 第 3 节）：把 Phase 2 的 Agent trace 与 Phase 3 的 Trace/Judge 主流程扩展为“可复用的记忆系统”。

Phase 4 goals (matching `docs/PROJECT_PLAN_CN.md` §3): extend Phase 2 agent traces and the Phase 3 trace/judge flow into a reusable memory system:

- 用 Docker Compose 自建向量库，不依赖 Mem0 云 API。
  Self-host the vector store via Docker Compose; no Mem0 cloud API.
- 接入 Mem0 开源库（library 模式）作为长期记忆后端（事实抽取 + 向量检索）。
  Integrate Mem0 OSS **as a Python library** for long-term memory (fact extraction + vector search).
- 用 SQLite 记录“本次评测/本次任务”的短期轨迹，作为可回放上下文。
  Use SQLite for per-run/per-task short-term trajectories as replayable context.
- 任务结束后把关键轨迹写入 Mem0 长期记忆。
  After task completion, write key trajectories into Mem0 long-term memory.
- 评测前从 Mem0 检索相关记忆并注入 Prompt（Few-shot），且默认关闭、不改变现有评测行为。
  Before evaluation, retrieve relevant memories and inject them into prompts (few-shot), default off, no behavior change.

### 架构选型 / Architecture decision (MVP)

审核后确定 **MVP 采用 Mem0 library + 外部 Qdrant + SQLite history**，与当前 harness 的“进程内 Python 调用”模型最贴合、依赖最少。三种可行方案如下，MVP 只实现方案 1：

We choose **Mem0 library + external Qdrant + SQLite history** for the MVP; it matches the harness's in-process Python calling model and has the fewest dependencies. Three viable options exist; the MVP implements only option 1:

| 方案 / Option | 组成 / Stack | 用途 / When |
|---|---|---|
| **1（MVP）library + Qdrant** | `mem0ai` 进程内调用；`vector_store.provider=qdrant`；history 默认 SQLite | 默认推荐；Docker 只需 Qdrant |
| 2 library + pgvector | `vector_store.provider=pgvector`；**不启用 Qdrant**；镜像用 `pgvector/pgvector:pg16` | 必须用 PostgreSQL 时 |
| 3 self-hosted server | Mem0 REST server + Postgres/pgvector + Dashboard + API key/JWT | 需要多用户/审计/仪表盘时；MVP 不做 |

要点 / Notes:

- Mem0 library 模式默认 Qdrant（本地向量库）+ SQLite history，**不需要 PostgreSQL**；把 PostgreSQL 当作“结构化存储”是旧版描述，已不准确。
  Mem0 library defaults to Qdrant + SQLite history; **PostgreSQL is not required**. Treating Postgres as a mandatory "structured store" is outdated.
- 若选方案 2，配置键是 `vector_store.config.connection_string`（或 `user/password/host/port`），不是顶层 `postgres_dsn`；普通 `postgres:16` 镜像无 pgvector 扩展。
  For option 2 the config key is `vector_store.config.connection_string`, not a top-level `postgres_dsn`; plain `postgres:16` lacks the pgvector extension.
- 若未来做方案 3，需补 8888/3000 端口、`JWT_SECRET`、API key、Dashboard 初始化与审计日志。
  Option 3 would additionally need ports 8888/3000, `JWT_SECRET`, API keys, dashboard setup, and audit logging.

## 现状与前置 / Current state and prerequisites

- 已有：`lm_eval/memory/short_term.py`（纯内存滑窗）、`trace_recorder.py` / `trace_schema.py`（JSONL，schema v2）。
  Already present: in-memory `ShortTermMemory`, `TraceRecorder` / `trace_schema.py` (JSONL, schema v2).
- 已有：`lm_eval/judge/*`、`--agent_trace_output`、Judge 阈值与 `judge_score`；Judge 失败策略为 fail-closed。
  Already present: `lm_eval/judge/*`, `--agent_trace_output`, judge threshold and `judge_score`; judge errors are fail-closed.
- `sqlitedict` 已是核心依赖（当前 `2.1.0`）；`pyproject.toml` 目前**没有** `mem0` / `qdrant-client` 可选依赖组。
  `sqlitedict` is already a core dependency (`2.1.0`); `pyproject.toml` has **no** `mem0` / `qdrant-client` extra yet.
- Agent prompt 现状：
  - `AgentTaskMixin.render_prompt(doc, trace=None)` 位于 `lm_eval/api/agent_task.py:77`。
  - `agent_math` / `agent_code_fix` 在 `construct_requests()` 调用 `render_prompt()`；**`agent_doc_qa` 自建 prompt，不调用 `render_prompt()`**。
  - 因此记忆注入不能只改 `render_prompt()`，必须同时覆盖三个 task（见 TODO 5）。
- `AgentTaskMixin.aggregation()` / `higher_is_better()` 当前只有 `exact_match`、`judge_score`（`agent_task.py:263-274`），新指标必须显式补入（见 TODO 5）。
- `Task.build_all_requests()` 有 request cache，key 不含 memory 状态；启用注入时必须禁用缓存或把 memory 快照 hash 纳入 key（见 TODO 5）。
- CLI 配置合并逻辑 `EvaluatorConfig.from_cli()` 只合并 truthy 或 `0`（`evaluate_config.py:248-254`）：默认值不能用 `"none"` 覆盖 YAML；`False` 会被过滤，无法覆盖 YAML 的 `True`（见 TODO 6）。
- 仓库无 `src/` 目录；新增代码放 `lm_eval/` 与 `scripts/`。
  There is no `src/` directory; add code under `lm_eval/` and `scripts/`.
- 原则：Phase 4 全部能力默认关闭（显式 flag/config 才开启），不破坏 Phase 1-3 的任何测试与 CLI 行为。
  Principle: all Phase 4 capabilities are opt-in; do not break Phase 1-3 tests or CLI behavior.

## 待办 1：基础设施 / TODO 1: Infrastructure

- [x] 新增 `deploy/docker-compose.yml`（MVP 只含 Qdrant）：
  - `qdrant/qdrant:v1.20.4`：端口 `6333`（HTTP）/ `6334`（gRPC），named volume 持久化，`restart: unless-stopped`，健康检查。
  - 健康检查用 `bash /dev/tcp` 探测 `6333`（镜像基于 debian-slim，无 curl/wget）。
  - 使用 named volume 规避 Qdrant 官方所述的 Windows Docker/WSL bind mount 数据丢失风险。
  - （方案 2/3 才需要）`pgvector/pgvector:pg16`，端口 `5432`，volume 持久化；MVP 不启用。
- [x] 新增 `deploy/.env.example`：`QDRANT_URL`、`QDRANT_API_KEY`（本地留空）、`MEM0_LLM_API_KEY`、`MEM0_EMBEDDER_API_KEY`；密钥通过环境变量注入，不写入文件。
- [x] `.env` / `.env.*` 继续 gitignore，并加 `!.env.example` 例外（已用临时 git 仓库验证：`.env`/`.env.local` 被忽略，`.env.example` 可追踪）；不把真实密钥写入仓库。
- [x] Docker Compose 已验证可用（`v5.3.0`）；`docker compose config` 解析通过；`up -d` 已实际启动，`docker compose ps` 显示 `(healthy)`，`http://localhost:6333/healthz` 返回 `200 healthz check passed`。
- 网络备注：当前环境 Docker Hub 不可达，镜像经 daoCloud 加速源 `docker.m.daocloud.io` 拉取后在本地 tag 为官方名 `qdrant/qdrant:v1.20.4`，compose 文件仍使用官方镜像名，无需改动。

## 待办 2：文件落点 / TODO 2: File layout

> **进度 / Status（2026-12-19）**：记忆模块文件（`long_term.py`、`mock_store.py`、`short_term_sqlite.py`、`mem0_store.py`、`__init__.py`）与对应测试已创建并通过（8 passed），导入 smoke 正常；Phase 2/3 回归 24 passed，现有行为未受影响。主流程接线（`evaluator.py` / `agent_task.py` / 三个 task / `evaluate_config.py` / `_cli/run.py`）、demo 脚本与集成测试属于 TODO 5/6，本阶段不改动现有行为。

- **短期记忆 / Short-term memory**
  - `lm_eval/memory/short_term.py`：保留现有 `ShortTermMemory`；新增可选 SQLite 后端，不破坏原接口。
  - 新增 `lm_eval/memory/short_term_sqlite.py`：`SqliteShortTermMemory`，按 `run_id + task_id + doc_id` 存/取 trace steps；基于 `sqlitedict`。
  - 新增 `tests/test_short_term_sqlite.py`。
- **长期记忆 / Long-term memory**
  - `lm_eval/memory/long_term.py`：`LongTermMemory` 协议/基类（`add`、`search`、`clear` 可选）。
  - `lm_eval/memory/mem0_store.py`：`Mem0LongTermMemory`，**library 模式**懒加载 `mem0`，连接外部 Qdrant + SQLite history（方案 1）。
  - `lm_eval/memory/mock_store.py`：`InMemoryLongTermMemory`，离线测试用。
  - 更新 `lm_eval/memory/__init__.py` 导出新符号；Mem0 依赖只在实例化时 import，缺依赖抛清晰错误。
  - 新增 `tests/test_long_term_memory.py`、`tests/test_mem0_store.py`（mock，不连真实服务）。
- **主流程接线 / Evaluator wiring**
  - `lm_eval/evaluator.py`：`simple_evaluate()` / `evaluate()` 增加可选 `memory` 相关参数（默认关闭）。
  - `lm_eval/api/agent_task.py`：新增 `build_memory_context()` helper、`render_prompt(..., memory_context=...)`；补齐 aggregation / higher_is_better。
  - `lm_eval/tasks/agent_math/utils.py`、`agent_code_fix/utils.py`、`agent_doc_qa/utils.py`：三个 `construct_requests()` 都接入 memory context（尤其 `agent_doc_qa` 自建 prompt）。
  - `lm_eval/config/evaluate_config.py`：增加 memory 配置字段、校验与密钥脱敏。
  - `lm_eval/_cli/run.py`：CLI flag 透传；`lm_eval/__main__.py` 不改。
  - `tests/test_api_task.py`（或现有 agent task 测试）、`tests/test_memory_integration.py`、`tests/test_cli_subcommands.py`。
- **脚本与文档 / Scripts and docs**
  - `scripts/run_agent_memory_demo.py`：用 mock memory 演示“检索注入 → agent 运行 → 写回长期记忆”，不依赖 Docker。
  - `docs/PHASE4_MEM0_MEMORY_PLAN.md` 保持为唯一 Phase 4 使用说明；不追加到 `PROJECT_PLAN_*`（仅在完成状态处简单同步进度）。

## 待办 3：短期记忆（SQLite）/ TODO 3: Short-term memory (SQLite)

> **进度 / Status（2026-12-19）**：`SqliteShortTermMemory` 已实现并补上 `append_trace()` / `get_trace()` 便利入口（每 doc 生成完成后整条 trace 落盘），保留 `add_step` / `get_steps` / `clear` / `all_keys`。默认路径 `outputs/memory/short_term.sqlite3` 已测试；无效路径异常向上抛出。SQLite 测试 5 passed，memory 模块合计 11 passed。

设计要点 / Design notes:

- `SqliteShortTermMemory(db_path, namespace="agent_trace")`：底层 `sqlitedict.SqliteDict(autocommit=True)`。
- key 用 JSON tuple 避免分隔符冲突：`json.dumps([run_id, task_id, doc_id], ensure_ascii=False)`；value 为 `list[dict]`（与 Phase 2/3 trace step 同结构）。
- 方法：`add_step(key, step)`、`get_steps(key)`、`clear(key)`、`all_keys()`。
- **写入时机（重要）**：当前 evaluator 是在模型输出后通过 `_build_agent_trace()`（`lm_eval/evaluator.py:104`）一次性构造 trace。因此 MVP 的 SQLite 写入是**每个 doc 生成完成后追加整条 trace**，不是真实的逐步实时持久化。不新增 ReAct step engine。
  **Write timing (important):** the evaluator builds the trace once via `_build_agent_trace()` after model output; MVP therefore writes the full per-doc trace after generation, not step-by-step in real time. No new ReAct step engine.
- 与现有 `ShortTermMemory` 的关系：SQLite 版本持久化、可跨进程；内存版本继续用于轻量演示。
- 默认写入路径：`outputs/memory/short_term.sqlite3`，可用 CLI/config 覆盖。
- 失败策略：写盘异常向上抛出（与 Phase 3 trace 写盘一致）。

## 待办 4：长期记忆（Mem0）/ TODO 4: Long-term memory (Mem0)

> **进度 / Status（2026-12-19）**：`Mem0LongTermMemory` 已实现：懒加载 mem0、`build_config()` 输出 Qdrant + LLM/embedder 配置（不含 PostgreSQL）、`embedding_dims` / `history_db_path` 可选、`memory_scope` 支持 task/model/run 并自动映射为 Mem0 `user_id`/`agent_id`/`run_id`（`memory_scope` 本身不转发给 Mem0）。`resolve_memory_scope` 和 `resolve_scope` 均有单元测试（18 passed）。pyproject.toml 已新增 `[memory] = ["mem0ai>=2.2,<3", "qdrant-client>=1.12"]`。

设计要点 / Design notes:

- `LongTermMemory` 最小接口：
  - `add(messages: list[dict], *, metadata: dict) -> list[str]`：写入长期记忆，返回 mem0 item id。
  - `search(query: str, *, top_k: int, filters: dict | None) -> list[dict]`：检索相关记忆。
  - （可选）`delete(memory_id: str)`、`clear()`。
- `Mem0LongTermMemory` 配置（方案 1 / MVP）：
  - `qdrant_url` / `qdrant_api_key`（`Memory.from_config` 的 `vector_store.config`）、`collection_name`（默认 `agent_eval_memory`）。
  - history 用 Mem0 默认 SQLite（可选 `history_store` 路径配置）。**不配置 `postgres_dsn`**。
  - Qdrant collection 维度必须与 embedder 维度一致（例：`text-embedding-3-small` = 1536）；首次建库时校验/记录维度。
- LLM / Embedder 必须显式配置，不能简单复用 Judge：
  - `memory_llm_provider` / `memory_llm_model` / `memory_llm_base_url` / `memory_llm_api_key`（事实抽取，chat/completions）。
  - `memory_embedder_provider` / `memory_embedder_model` / `memory_embedder_base_url` / `memory_embedder_api_key`（向量化，**embeddings 端点**）。
  - 可选本地组合：Ollama（`llm`/`embedder` 均指向本地）；OpenAI-compatible 需确认模型同时提供 chat 与 embeddings（OpenRouter 很多模型无 embeddings）。
  - 不调用 Mem0 云 API；不开 `mem0ai[all]`（会拉入 `transformers>=5.3`、`sentence-transformers` 等重依赖）。
- 依赖：`pyproject.toml` 新增可选依赖组：
  ```toml
  memory = ["mem0ai>=2.2,<3", "qdrant-client>=1.12"]
  ```
  当前 PyPI `mem0ai` 为 `2.2.1`，已含 `qdrant-client>=1.12`、`openai>=1.90`、`pydantic>=2.7`、`sqlalchemy`、`posthog`、`protobuf`；版本约束需实测与本项目 `datasets>=5`、`transformers 5.27.1` 共存。方案 2/3 再单独补 `psycopg` / `mem0ai[vector-stores]`。
- 写入内容（只写“关键轨迹”，避免整条 trace 噪声）：
  - `final_answer`、`task_score`/`judge_score`、`judge.comment`（若有）、工具名/查询参数的简短摘要。
  - metadata 必含 `run_id`、`task_name`、`task_id`、`doc_id`、`model_name`、`memory_scope`、`timestamp`；`judge.comment` 等文本只进 metadata/trace，不进聚合指标。
- 检索内容：用当前 `doc_to_text(doc)` 作为 query，`top_k` 默认 3，`filters` 按 `memory_scope` + `task_name` 限定。
- **作用域与污染 / Scope and pollution**：支持 `--memory_scope {task,model,run}`，映射到 Mem0 的 `user_id` / `agent_id` / metadata filter：
  - `task`：`user_id = task_name`
  - `model`：`user_id = task_name`，`agent_id = model_name`
  - `run`：`user_id = run_id`（仅当前 run，适合 smoke）
  - 注入时必须排除**当前 run 刚写入的记忆**（否则指标虚高、不可复现）；结果与 config 中记录 `memory_scope`。

## 待办 5：注入与写回 / TODO 5: Injection and write-back

> **进度 / Status（2026-12-19）**：主流程接线已实现：
> - `AgentTaskMixin.build_memory_context()` + `render_prompt(memory_context=...)`（`agent_task.py`）
> - 三个 agent task（`agent_math`/`agent_code_fix`/`agent_doc_qa`）均在 `construct_requests()` 中检索并注入 memory context
> - `evaluator.py`：`evaluate()`/`simple_evaluate()` 新增 memory 参数，创建 Mem0 store 并附加到 agent task，`cache_requests` 与 `memory_inject` 冲突时自动禁用并警告，样本处理后写回长期记忆（best_effort/strict），`memory_hit_rate` / `memory_write_count` 已加入 metrics
> - `aggregation()` / `higher_is_better()` 已补齐：`memory_hit_rate`=mean（True）、`memory_write_count`=mean（True，表示写回成功率）
> 17 个现有 agent 任务测试通过，现有行为未受影响。TODO 5 主流程接线已实现；TODO 6 CLI/config 透传已实现：`EvaluatorConfig` 新增 memory 字段，`_cli/run.py` 新增 `--memory_*` 旗标并透传到 `simple_evaluate()`。`evaluate()`/`simple_evaluate()` 会将 `memory_qdrant_url`/`memory_llm_model`/`memory_embedder_model`/`memory_scope` 传给 `Mem0LongTermMemory`。

- **评测前注入 / Before-run injection**
  - 在 agent 任务生成 prompt 前调用 `memory.search(query, top_k, filters)`。
  - 在 `AgentTaskMixin` 增加统一 helper `build_memory_context(hits, max_chars)`，并给 `render_prompt()` 增加可选参数 `memory_context: str | None = None`（默认 `None`，行为与 Phase 3 完全一致）。
  - 三个 task 都要接入：
    - `agent_math` / `agent_code_fix`：在 `construct_requests()` 调 `render_prompt(..., memory_context=...)`。
    - `agent_doc_qa`：它自建 prompt，必须显式把 memory context 拼进其 prompt 字符串（当前 `utils.py:79-100`）。
  - 注入位置：以 Few-shot 形式放在 `Task:` 之前，带截断（`--memory_max_chars`，默认 2000）。
  - 只作用于 agent 任务；非 agent 任务不触发 memory。
  - 注入文本进入 `log_samples` 的样本字段（如 `memory_hits`），**不进入**聚合指标。
  - **缓存隔离 / Cache isolation**：启用 `memory_inject` 时，若 `cache_requests` 开启会复用旧 prompt。必须二选一：
    - 注入开启时强制禁用 request cache 并给出 warning；或
    - 把 memory 配置 + 检索结果快照 hash 加入 `Task.build_all_requests()` 的 cache key。
- **评测后写回 / After-run write-back**
  - 在样本打分与 judge 完成后触发；从 trace 抽取待写内容（见 TODO 4）。
  - 失败策略默认 `best_effort`；`strict` 需显式开启：
    - `best_effort`（默认）：记录 warning + `extra.memory_write_error`，不中断评测、不静默吞掉。
    - `strict`：写入失败抛异常（适合生产审计）。
    - 理由：judge 直接影响评分所以 fail-closed；长期记忆写回是辅助动作，默认 fail-closed 过于严格。
  - 写回结果记录到 trace `extra.memory_write`（id 列表），便于审计。
- **指标 / Metrics（仅数值）**
  - 必须同时更新 `AgentTaskMixin.aggregation()` 与 `higher_is_better()`（`agent_task.py:263-274`），否则最终结果汇总不会出现：
    - `memory_hit_rate`: `mean`，`higher_is_better=True`（检索到记忆的样本比例）。
    - `memory_write_count`: `mean`，`higher_is_better=True`（写回成功率，per-sample 0/1 求平均）。
    - 若需要绝对写入次数而非比例，可改用 `memory_written`（per-sample 0/1，`sum` 聚合），需在 `lm_eval/api/metrics.py` 注册 `sum` 聚合函数，并在文档中固定。
  - 未来 Phase 5 的 `scripts/check_regression.py` 可读取这些指标做长期回归检测。

## 待办 6：CLI / Config / TODO 6: CLI and config

建议字段（默认值均表示关闭；CLI 默认值用 `argparse.SUPPRESS`，真正默认值放在 `EvaluatorConfig`，避免 `"none"` 覆盖 YAML；bool 用显式 true/false 解析，避免 `False` 被 `from_cli()` 过滤）：

Suggested fields (defaults keep it off; use `argparse.SUPPRESS` for CLI defaults and keep real defaults in `EvaluatorConfig`; parse bools explicitly so `False` is not dropped by `from_cli()`):

```text
--memory_backend {none,mem0,mock}        # EvaluatorConfig default "none"
--short_term_db <path>                   # default outputs/memory/short_term.sqlite3
--memory_top_k <int>                     # default 3
--memory_max_chars <int>                 # default 2000
--memory_collection <name>               # default agent_eval_memory
--memory_scope {task,model,run}          # default task
--memory_qdrant_url <url>                # default http://localhost:6333
--memory_qdrant_api_key <key>            # default "" (prefer env MEM0_QDRANT_API_KEY)
--memory_llm_provider <name>             # default openai
--memory_llm_model <name>                # default None
--memory_llm_base_url <url>              # default None (OpenAI-compatible / Ollama)
--memory_llm_api_key <key>               # default None (prefer env MEM0_LLM_API_KEY)
--memory_embedder_provider <name>        # default openai
--memory_embedder_model <name>           # default None
--memory_embedder_base_url <url>         # default None
--memory_embedder_api_key <key>          # default None (prefer env MEM0_EMBEDDER_API_KEY)
--memory_inject {true,false}             # default false
--memory_write {true,false}              # default false
--memory_write_failure_policy {best_effort,strict}  # default best_effort
```

- 密钥读取顺序：CLI 显式值 → 环境变量（`MEM0_QDRANT_API_KEY` / `MEM0_LLM_API_KEY` / `MEM0_EMBEDDER_API_KEY`）→ 空。上面的 `*_api_key` CLI 参数仅为本地调试便利而保留；生产环境推荐环境变量，且 `EvaluatorConfig` 打印 / evaluation tracker 必须对 `*_api_key`、`*_dsn`、`*token*` 做 redaction，避免命令行与日志泄露。
- `EvaluatorConfig._validate_arguments()`：
  - `backend=mem0` 时校验 `qdrant_url`、`memory_llm_model`、`memory_embedder_model`；缺依赖时报明确 `ImportError`/`RuntimeError`。
  - `memory_inject`/`memory_write` 仅在 backend 非 `none` 时有效。
  - `cache_requests` + `memory_inject` 按 TODO 5 处理（禁用或纳入 hash）。
- CLI 透传仅改 `lm_eval/_cli/run.py`；保持 `--help` 可读。
- 需新增测试：`--memory_inject false` 覆盖 YAML `true`（验证 `from_cli()` 可显式覆盖 bool）。

## 待办 7：测试清单 / TODO 7: Test checklist

> **进度 / Status（2026-12-19）**：已完成。
>
> - `tests/test_short_term_sqlite.py`：5 passed（写入/读取/清空、JSON tuple key 隔离、异常路径、append_trace）。
> - `tests/test_long_term_memory.py`：3 passed（基类协议、mock 后端 add/search、top_k）。
> - `tests/test_mem0_store.py`：11 passed（build_config 无 PostgreSQL、缺依赖报错、mocked add/search、resolve_memory_scope 映射、identity 字段透传）。
> - `tests/test_memory_integration.py`：11 passed（agent task 注入/不注入一致性、search 异常容错、simple_evaluate hit_rate/write_count 指标、best_effort/strict 写回策略、非 agent 任务不触发 memory、当前 run 写入不污染注入、SQLite append_trace）。
> - `tests/test_cli_subcommands.py`：3 passed（memory 字段解析、bool true/false/bare flag、memory 参数透传到 simple_evaluate）。
> - 回归：Phase 2/3 24 passed（agent_trace_integration/trace_recorder/trace_schema/judge_mock/agent_task_scaffold）。

- `tests/test_short_term_sqlite.py`：写入/读取/清空、JSON tuple key 隔离、异常路径。
- `tests/test_long_term_memory.py`：基类协议、mock 后端 `add/search` 返回结构。
- `tests/test_mem0_store.py`：mock `mem0` 模块，验证 `Memory.from_config` 配置传递、`vector_store.provider=qdrant`、缺依赖报错（不起 Docker）。
- agent task 测试：三个 task（`agent_math`/`agent_code_fix`/`agent_doc_qa`）在注入开启时 prompt 均含记忆文本；不注入时与 Phase 3 完全一致。
- `tests/test_memory_integration.py`：dummy LM + mock memory：
  - 非 agent 任务不调用 `search()`、不写 SQLite、不写 Mem0。
  - `memory_inject` 时 prompt 含记忆文本；`memory_hit_rate` 为数值。
  - `memory_write` 后长期记忆中出现预期 metadata；`best_effort` 与 `strict` 两种失败策略均测试。
  - `cache_requests` + 注入时的缓存隔离测试。
  - 最终结果中 `memory_hit_rate` / `memory_write_count` 确实出现在 aggregation 输出。
  - add/search 返回结构异常时的容错测试；当前 run 写入不污染当前 run 注入。
- `tests/test_cli_subcommands.py`：CLI 字段解析、透传、bool 显式覆盖 YAML。
- 回归：Phase 2/3 原有测试必须全绿。

## 待办 8：验证命令 / TODO 8: Verification commands

> **进度 / Status（2026-12-19）**：已完成。
>
> - `deploy/docker-compose.yml`：Qdrant v1.20.4 单服务，`docker compose config` 解析通过，`up -d` 实际启动并 `healthy`，`/healthz` 返回 200。（Docker Hub 不可达，镜像经 daoCloud 加速源 `docker.m.daocloud.io` 拉取后在本地 tag 为官方名。）
> - `deploy/.env.example`：Qdrant URL / API key、Mem0 LLM / embedder 密钥模板，留空，不提交真实密钥。
> - 单元/集成测试：136 passed（记忆模块 + agent task + CLI memory + 集成测试），Phase 2/3 回归 24 passed。
> - 离线 demo：`scripts/run_agent_memory_demo.py` 已创建并验证，3 个样本全部通过，`memory_hit_rate=1.0`、`memory_write_count=1.0`。

启动依赖服务 / Start services（MVP 仅 Qdrant）:

```powershell
docker compose -f deploy/docker-compose.yml up -d
docker compose -f deploy/docker-compose.yml ps
```

单元/集成测试 / Unit and integration tests:

```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_short_term_sqlite.py tests/test_long_term_memory.py tests/test_mem0_store.py tests/test_memory_integration.py -q
.\.venv\Scripts\python.exe -m pytest tests/test_cli_subcommands.py -k "memory" -q
.\.venv\Scripts\python.exe -m pytest tests/test_agent_trace_integration.py tests/test_trace_recorder.py tests/test_judge_mock.py -q
```

离线 demo（无需 Docker / Offline demo, no Docker）:

```powershell
.\.venv\Scripts\python.exe scripts/run_agent_memory_demo.py --limit 2 --run-id phase4-memory-demo --output outputs/phase4_memory_demo.jsonl
```

真实 Mem0 smoke（可选，需 Docker 与 Mem0 依赖 / optional, needs Docker + Mem0 deps）:

```powershell
.\.venv\Scripts\python.exe -m pip install -e ".[memory]"
$env:MEM0_LLM_API_KEY = "..."
$env:MEM0_EMBEDDER_API_KEY = "..."
.\.venv\Scripts\python.exe -m lm_eval run `
  --model dummy `
  --tasks agent_math `
  --limit 2 `
  --batch_size 1 `
  --memory_backend mem0 `
  --memory_qdrant_url http://localhost:6333 `
  --memory_llm_model gpt-4o-mini `
  --memory_embedder_model text-embedding-3-small `
  --memory_inject true `
  --memory_write true `
  --memory_write_failure_policy strict `
  --agent_trace_output outputs/phase4_mem0_trace.jsonl `
  --log_samples `
  --output_path outputs/phase4_mem0
```

停止服务 / Stop services:

```powershell
docker compose -f deploy/docker-compose.yml down
```

## 完成定义 / Definition of done (DoD)

- [ ] Docker Compose 可一键启动 Qdrant（MVP），健康检查通过；不启用 PostgreSQL。
- [ ] `SqliteShortTermMemory` 可独立测试；不破坏原 `ShortTermMemory`。
- [ ] `LongTermMemory` 协议 + mock 后端通过测试；Mem0 后端可 mock 验证 `Memory.from_config` 配置，缺依赖报错清晰。
- [ ] LLM/Embedder 显式配置；collection 维度与 embedder 匹配；`mem0ai[all]` 未被拉入。
- [ ] 三个 agent task 均可选启用 memory：评测前检索注入 prompt、评测后写回关键轨迹；非 agent 任务不受影响。
- [ ] `memory_hit_rate` / `memory_write_count` 为数值指标且进入 aggregation；记忆文本不进入聚合指标。
- [ ] `memory_scope` 隔离生效；当前 run 写入不污染当前 run 注入；结果记录 scope。
- [ ] 写回失败 `best_effort`（默认）与 `strict` 两种策略均按文档表现。
- [ ] 密钥通过环境变量读取并在 config 日志中脱敏；不把密钥写入仓库。
- [ ] 新增测试通过；Phase 2/3 原有测试通过；`docs/PROJECT_PLAN_CN.md` 与 `docs/PROJECT_PLAN_EN.md` 仅同步进度状态。
- [ ] 使用说明写入本文；不新增 `src/`。

## 已知风险与约束 / Known risks and constraints

- `mem0ai` 与现有 `datasets==5.2.0` / `transformers==5.27.1` / HF stack 的传递依赖需实测；新增 `[memory]` extras 时避免污染核心依赖，尤其不要安装 `mem0ai[all]`。
- Mem0 需要 LLM/embedder 做事实抽取与向量化；embedder 必须是 embeddings 端点，不能简单复用 Judge 的 chat 配置；Qdrant collection 维度必须匹配 embedder。
- Prompt 注入要限量（`top_k`、`memory_max_chars`），否则放大上下文长度并影响可复现性。
- `cache_requests` 与 memory 注入冲突，必须按 TODO 5 隔离。
- 短期记忆是“每 doc 生成后整条 trace 落盘”，不是实时逐步引擎，不应被误读为新增 ReAct 执行器。
- Windows 下 Docker Compose volume 路径与换行需实测；文档命令以 PowerShell 为准。
- 写回失败默认 `best_effort`（记录 warning，不中断）；`strict` 需显式开启，避免辅助动作过度打断评测。
