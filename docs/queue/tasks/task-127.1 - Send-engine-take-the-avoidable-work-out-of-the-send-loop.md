---
id: TASK-127.1
title: 'Send engine: take the avoidable work out of the send loop'
status: To Do
assignee: []
created_date: '2026-12-26 16:52'
updated_date: '2026-12-26 16:58'
labels:
  - backend
dependencies: []
documentation:
  - >-
    docs/architecture/ADR/ADR-213 — Large Sends Run in Portions Through a
    Worker.md
  - docs/architecture/interview-prep/Send Engine - final design pass.md
  - docs/how-to-choose-your-send-engine.md
parent_task_id: TASK-127
type: chore
ordinal: 200510
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
The send loop as it stands does more per person than it has to; the measurement in task-127's notes shows it roughly doubles the time. Three things: every person costs two commits, after which SQLAlchemy reloads the records (about 25 statements a person); app/modules/registry.py looks at the module files on disk on each lookup; a slot that does not depend on the person is ranked again for each one (task-234, to be done with it). Useful on its own, before the worker exists. The commit before each provider call stays per person until the provider is called in batches (task-318).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The number of SQL statements per person is measured before and after, and is clearly lower
- [ ] #2 A test shows the module files are not checked on disk for every person
- [ ] #3 The rules of task-318, task-327 and ADR-183 still hold: the existing tests pass unchanged
<!-- AC:END -->
