# Agent Doc QA (Demo)

Small local agent-style QA task for Week 2.

- Data: local JSONL question set (`data/validation.jsonl`)
- Evidence source: local JSONL corpus (`data/corpus.jsonl`) searched via `web_search` tool stub (offline)
- Output: model should respond with `FINAL: <answer>`
- Metrics: `exact_match` (numeric only)

This task demonstrates an agent-style retrieval+answer pattern without external network dependencies.