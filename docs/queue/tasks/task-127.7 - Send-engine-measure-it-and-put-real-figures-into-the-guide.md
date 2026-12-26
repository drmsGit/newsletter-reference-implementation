---
id: TASK-127.7
title: 'Send engine: measure it, and put real figures into the guide'
status: To Do
assignee: []
created_date: '2026-12-26 16:52'
updated_date: '2026-12-26 16:58'
labels:
  - docs
dependencies:
  - TASK-127.1
  - TASK-127.3
  - TASK-127.6
documentation:
  - >-
    docs/architecture/ADR/ADR-213 — Large Sends Run in Portions Through a
    Worker.md
  - docs/architecture/interview-prep/Send Engine - final design pass.md
  - docs/how-to-choose-your-send-engine.md
parent_task_id: TASK-127
type: chore
ordinal: 200570
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
The guide's speeds are converted from a laptop. Measure the finished engine at 10,000, 100,000 and a million people with the mock provider, on the smallest server once it exists, and replace the estimates in the guide. Covers much of task-106. Check the providers' limits again at the same time.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The guide names measured speeds for at least one real server, or says plainly that none was available
- [ ] #2 A run with a million people finishes, with time, memory and database size written down
<!-- AC:END -->
