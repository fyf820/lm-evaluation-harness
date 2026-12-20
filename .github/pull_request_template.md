---
name: Pull Request Template
about: Use this template for pull requests
title: "[PR] "
labels: []
assignees: ""
---

## Pull Request / 拉取请求

### Summary / 摘要
Brief description of the changes in this PR.

### Related Issue / 关联 Issue
- Fixes # (issue number)
- Related to # (issue number)

### Phase / 阶段
- [ ] Phase 1 (Environment)
- [ ] Phase 2 (AgentTask)
- [ ] Phase 3 (Trace/Judge)
- [ ] Phase 4 (Memory)
- [ ] Phase 5 (CI)
- [ ] Phase 6 (Dashboard/Docs/Release)

### Changes / 更改内容
- [ ] New feature
- [ ] Bug fix
- [ ] Documentation
- [ ] Test
- [ ] CI / workflow
- [ ] Refactor

### Checklist / 检查清单
- [ ] Tests pass (`pytest tests/ -q` or targeted tests)
- [ ] New features include unit tests
- [ ] Documentation updated (README, docs, or plan files as appropriate)
- [ ] No secrets or tokens committed
- [ ] No top-level `src/` directory added
- [ ] `pyproject.toml` optional extras (if added) do not pollute core dependencies
- [ ] Breaking changes documented (if any)

### Additional Context / 补充信息
Add any other context about the PR here.
