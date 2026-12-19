# Agent Code Fix (Demo)

Small local agent-style code-fix task for Week 2.

- Data: local JSONL (`data/validation.jsonl`) with buggy Python snippets
- Output: model should respond with `FINAL:` followed by corrected Python code
- Scoring: executes the submitted code in a restricted subprocess (`code_exec`) and compares stdout to `expected_stdout`
- Metrics: `exact_match` (numeric only)

This task is offline-friendly and intended to validate `AgentTask` + tool integration patterns.