---
name: Task Proposal
about: Propose a new Agent evaluation task
title: "[Task] "
labels: ["new-task"]
assignees: ""
---

## Task Proposal / 任务提议

### Task Name / 任务名
e.g. `agent_math_zh`, `agent_doc_qa_zh`

### Question Type / 题型
Describe the type of questions this task evaluates (e.g. arithmetic word problems, code fix, document QA).

### Scoring Method / 评分方式
How is the task scored?
- [ ] `exact_match`
- [ ] `judge_score` (LLM-as-Judge)
- [ ] `acc` / `accuracy`
- [ ] Other: [describe]

### Offline-Runnable / 是否离线可运行
- [ ] Yes, runs offline without external API dependencies
- [ ] No, requires external API (please specify)

### Task Description / 任务描述
A 1-2 sentence description of what the task is and what it evaluates.

### Use Case / 适用场景
What scenario or capability does this task test?

### References / 参考资料
- Link to the paper introducing the task (if applicable)
- Link to the dataset (if applicable)
- Link to a paper or codebase with results on an open-source model (if applicable)

### Implementation Plan / 实现计划
- Based on which existing scaffold? (e.g. `agent_math`, `agent_doc_qa`)
- Estimated effort
- Volunteer to implement? [Yes / No]

### Additional Context / 补充信息
Add any other context about the task proposal here.
