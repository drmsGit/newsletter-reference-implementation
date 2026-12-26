---
id: TASK-127.5
title: >-
  Send engine: show progress and outcome, and adapt everything that reads the
  old answer
status: To Do
assignee: []
created_date: '2026-12-26 16:52'
updated_date: '2026-12-26 16:58'
labels:
  - frontend
dependencies:
  - TASK-127.2
  - TASK-127.4
documentation:
  - >-
    docs/architecture/ADR/ADR-213 — Large Sends Run in Portions Through a
    Worker.md
  - docs/architecture/interview-prep/Send Engine - final design pass.md
  - docs/how-to-choose-your-send-engine.md
parent_task_id: TASK-127
type: feature
ordinal: 200550
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Accepted no longer says how a send ended, so everything that read the outcome from the answer changes: the delivery screen shows progress, stopped and the outcome, with a clear Stop button; the approval is complete once the send is accepted and links to it; process-due returns what it started; the own install's scheduler no longer reports a long send as failed after 60 seconds; the audit gets one entry at the start and one at the end. The API client types are regenerated.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The delivery screen shows waiting, sending with counts, stopped, sent, partly failed and failed
- [ ] #2 Approving returns at once and never says sent before it is
- [ ] #3 process-due answers within seconds with a large send due
- [ ] #4 The audit has the start with its actor and the end with the outcome
<!-- AC:END -->
