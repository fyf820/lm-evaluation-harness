# Phase 1 环境准备与原版跑通计划 / Phase 1 Environment Setup and Baseline Run Plan

本页仿照 `docs/PHASE4_MEM0_MEMORY_PLAN.md`，汇总 Phase 1 的待办事项、文件落点、验证命令与验收标准（DoD）。所有命令默认在仓库根目录执行并使用 `.venv`。

This page mirrors `docs/PHASE4_MEM0_MEMORY_PLAN.md`, collecting Phase 1 TODOs, file layout, verification commands, and definition of done (DoD). Commands assume the repo root and `.venv`.

## 范围 / Scope

Phase 1 目标（对应 `docs/PROJECT_PLAN_CN.md` §3）：搭建评测平台的基础环境，并跑通 `lm-evaluation-harness` 原版单轮评测，完成对 `Task` 基类与评测流程的理解。

Phase 1 goals (matching `docs/PROJECT_PLAN_CN.md` §3): set up the baseline environment for the evaluation platform and run the original single-turn evaluation of `lm-evaluation-harness` to understand the `Task` base class and the evaluation flow:

- 创建 GitHub 仓库，Fork `lm-evaluation-harness`。
  Create GitHub repo and fork `lm-evaluation-harness`.
- 配置 Python 3.12 虚拟环境 + pip 镜像源。
  Set up Python 3.12 virtual environment + pip mirror.
- 本地跑通原版单轮评测任务。
  Run original single-turn evaluation task locally.
- 理解 `Task` 基类与评测流程。
  Understand `Task` base class and evaluation flow.

## 现状与前置 / Current state and prerequisites

- 仓库已初始化：`pyproject.toml`、`lm_eval/` 包、`tests/`、`scripts/`、`.venv` 已存在。
  Repo already initialized: `pyproject.toml`, `lm_eval/` package, `tests/`, `scripts/`, `.venv` all present.
- 已有 `scripts/local_demo_eval.py` 用于离线验证评测流程（无需网络）。
  `scripts/local_demo_eval.py` already exists for offline pipeline verification (no network required).
- 已有 `lm_eval/api/task.py` 中的 `Task` 基类，可用于理解原版评测流程。
  `Task` base class already present in `lm_eval/api/task.py` for understanding the original evaluation flow.
- `pyproject.toml` 中无 `src/` 目录；代码沿用 `lm_eval/` 和 `scripts/`。
  No `src/` directory in `pyproject.toml`; code stays under `lm_eval/` and `scripts/`.
- 原则：Phase 1 不修改现有任务逻辑，仅搭建环境并验证跑通；不破坏任何现有测试。
  Principle: Phase 1 does not modify existing task logic; it only sets up the environment and verifies the run; it does not break any existing tests.

## 待办 1：环境准备 / TODO 1: Environment Setup

- [ ] 确认 Python 3.12 虚拟环境（`.venv`）已创建并激活。
  Confirm Python 3.12 venv (`.venv`) is created and activated.
- [ ] 配置 pip 镜像源（国内加速），例如 `https://pypi.tuna.tsinghua.edu.cn/simple`。
  Configure pip mirror (China acceleration), e.g. `https://pypi.tuna.tsinghua.edu.cn/simple`.
- [ ] 安装依赖：`pip install -e .`。
  Install dependencies: `pip install -e .`.
- [ ] 验证 `lm-eval --help` 可正常输出。
  Verify `lm-eval --help` outputs correctly.
- [ ] 不把真实密钥写入仓库；`.env` 继续 gitignore（`.env.example` 可追踪）。
  Do not commit real secrets to the repo; `.env` stays gitignored (`.env.example` is trackable).

## 待办 2：原版单轮评测跑通 / TODO 2: Original Single-turn Evaluation Run

- [ ] 在可联网或有 HF 镜像时，跑通原版单轮评测任务（示例：`--model hf --model_args pretrained=gpt2 --tasks hellaswag --limit 10`）。
  When network or HF mirror is available, run the original single-turn evaluation task (example: `--model hf --model_args pretrained=gpt2 --tasks hellaswag --limit 10`).
- [ ] 若无法联网，先用自定义本地 `Task` + `DummyLM` 打通 `simple_evaluate` 全流程（参考 `scripts/local_demo_eval.py`）。
  If offline, first verify the `simple_evaluate` pipeline with a custom local `Task` + `DummyLM` (see `scripts/local_demo_eval.py`).
- [ ] 理解 `Task` 基类：`download`、`build_all_requests`、`construct_requests`、`process_results`、`aggregation` 的调用时机。
  Understand `Task` base class: call timing of `download`, `build_all_requests`, `construct_requests`, `process_results`, `aggregation`.
- [ ] 确认 `Instance.metadata` 的 `repeats` 不能为 `None`，构造时显式传入整数。
  Confirm `Instance.metadata.repeats` must not be `None`; pass an explicit integer when constructing.

## 待办 3：文件与脚本 / TODO 3: Files and Scripts

- [ ] 保留 `scripts/local_demo_eval.py` 作为 Phase 1 离线验证产物（可选后续迁移到 `examples/` 或 `tests/`）。
  Keep `scripts/local_demo_eval.py` as a Phase 1 offline verification artifact (optionally move to `examples/` or `tests/` later).
- [ ] 不新增 `src/` 目录，除非同步修改 `pyproject.toml` 的 `tool.setuptools.packages.find`（当前不建议）。
  Do not add `src/` directory unless `pyproject.toml` `tool.setuptools.packages.find` is updated simultaneously (not recommended currently).

## CLI / Config / CLI 和配置

Phase 1 主要通过 `lm_eval.__main__:cli_evaluate` 和 `simple_evaluate` 驱动，不新增专用 CLI 参数。相关入口：

Phase 1 is mainly driven by `lm_eval.__main__:cli_evaluate` and `simple_evaluate`, with no new dedicated CLI parameters. Related entry points:

- `lm_eval/__main__.py`：CLI 入口，不做改动。
  `lm_eval/__main__.py`: CLI entrypoint, no changes.
- `lm_eval/evaluator.py`：`simple_evaluate()`、`evaluate()` 主流程入口，不做改动。
  `lm_eval/evaluator.py`: `simple_evaluate()` / `evaluate()` main flow entrypoints, no changes.

## 测试清单 / Test checklist

- [ ] `.venv` 可激活，`python -c "import lm_eval"` 成功导入。
  `.venv` activates successfully; `python -c "import lm_eval"` imports successfully.
- [ ] `lm-eval --help` 退出码为 0。
  `lm-eval --help` exits with code 0.
- [ ] 离线环境下，`scripts/local_demo_eval.py` 可用 dummy LM 跑通 `simple_evaluate`。
  In offline mode, `scripts/local_demo_eval.py` runs `simple_evaluate` successfully with a dummy LM.
- [ ] 可联网时，原版单轮评测（如 `hellaswag --limit 10`）能出结果。
  When online, the original single-turn evaluation (e.g. `hellaswag --limit 10`) produces results.
- [ ] Phase 2 现有测试全部通过（回归）：`tests/test_agent_task_scaffold.py` 等。
  Phase 2 existing tests all pass (regression): `tests/test_agent_task_scaffold.py` etc.

## 验证命令 / Verification commands

环境检查 / Environment check:

```powershell
.\.venv\Scripts\python.exe -c "import lm_eval; print('lm_eval import OK')"
.\.venv\Scripts\python.exe -m lm_eval --help | Select-Object -First 5
```

离线演示 / Offline demo:

```powershell
.\.venv\Scripts\python.exe scripts/local_demo_eval.py
```

原版单轮评测（可联网时） / Original single-turn evaluation (when online):

```powershell
.\.venv\Scripts\python.exe -m lm_eval run --model hf --model_args pretrained=gpt2 --tasks hellaswag --limit 10
```

回归测试 / Regression tests:

```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_agent_task_scaffold.py tests/test_agent_tools.py tests/test_trace_recorder.py tests/test_agent_code_fix_task.py tests/test_agent_doc_qa_task.py -q
```

## 完成定义 / Definition of done (DoD)

- [ ] Python 3.12 虚拟环境已创建并激活，依赖安装成功。
  Python 3.12 venv created and activated; dependencies installed successfully.
- [ ] `lm-eval --help` 可正常输出，`import lm_eval` 无错误。
  `lm-eval --help` works; `import lm_eval` works without errors.
- [ ] 离线演示 `scripts/local_demo_eval.py` 跑通，`simple_evaluate` 全流程可验证。
  Offline demo `scripts/local_demo_eval.py` runs; `simple_evaluate` pipeline is verifiable.
- [ ] Phase 2 现有测试全部通过（回归）。
  Phase 2 existing tests all pass (regression).
- [ ] 不新增 `src/`，不把密钥写入仓库。
  No `src/` added; no secrets committed to repo.

## 已知风险与约束 / Known risks and constraints

- 国内无法直连 GitHub / PyPI：需配置 pip 镜像源，使用代理访问 GitHub。
  Cannot access GitHub / PyPI directly in China: configure pip mirror, use proxy for GitHub.
- 原版 `hf + gpt2 + hellaswag` 依赖 Hugging Face Hub 下载模型与数据集；无法联网时需先用本地 `Task` + `DummyLM` 打通流程。
  Original `hf + gpt2 + hellaswag` depends on downloading model weights and datasets from Hugging Face Hub; when offline, verify the pipeline first with local `Task` + `DummyLM`.
- Python 3.13 部分依赖 wheel 缺失；主开发环境使用 Python 3.12。
  Python 3.13 lacks wheels for some deps; main dev environment uses Python 3.12.
- Windows PowerShell 下中文日志可能出现编码问题；建议在早期阶段优先用英文日志/打印。
  Chinese logs may have encoding issues in Windows PowerShell; prefer ASCII logs/prints in early stages.
