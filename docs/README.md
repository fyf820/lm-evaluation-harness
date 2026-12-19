# Eval Harness Documentation

Welcome to the docs for the LM Evaluation Harness!

## Table of Contents

* To learn about the public interface of the library, as well as how to evaluate via the command line or as integrated into an external library, see the [Interface](./interface.md).
* To learn how to add a new library, API, or model type to the library, as well as a quick explainer on the types of ways to evaluate an LM, see the [Model Guide](./model_guide.md).
  * For an extended description of how to extend the library to new model classes served over an API, see the [API Guide](./API_guide.md).
  * To ship a model, filter, metric or aggregation from your own package instead of the `lm-eval` source tree, see the [Plugin Guide](./plugins.md).
* For a crash course on adding new tasks to the library, see our [New Task Guide](./new_task_guide.md).
* To learn more about pushing the limits of task configuration that the Eval Harness supports, see the [Task Configuration Guide](./task_guide.md).
* For the Phase 2 offline Agent evaluation scaffold (tasks, tools, tests, and trace scripts), see [Phase 2 Agent Eval Usage](./PHASE2_AGENT_EVAL_USAGE.md).
* For Phase 3 optional agent trace output and LLM-as-Judge integration (CLI flags, trace JSONL, smoke commands), see [Phase 3 Trace/Judge Usage](./PHASE3_TRACE_JUDGE_USAGE.md).
