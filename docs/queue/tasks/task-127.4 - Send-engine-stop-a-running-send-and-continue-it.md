---
id: TASK-127.4
title: 'Send engine: stop a running send and continue it'
status: To Do
assignee: []
created_date: '2026-12-26 16:52'
updated_date: '2026-12-26 16:58'
labels:
  - backend
dependencies:
  - TASK-127.2
documentation:
  - >-
    docs/architecture/ADR/ADR-213 — Large Sends Run in Portions Through a
    Worker.md
  - docs/architecture/interview-prep/Send Engine - final design pass.md
  - docs/how-to-choose-your-send-engine.md
parent_task_id: TASK-127
type: feature
ordinal: 200540
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Decided with the user, who knows it as a regular problem in companies. Whoever may start a send may stop it. Workers finish the batch in hand, then nothing more goes out. Continuing checks audience and consent again and skips everyone already sent to. The content cannot change in between (ADR-183); a corrected mail is a new send that leaves out those already reached. Both actions are written to the audit.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Stopping ends the send after the batches in hand, and shows how many were reached
- [ ] #2 Continuing mails only those not yet reached, with consent and audience checked again
- [ ] #3 Someone without the right to start sends can neither stop nor continue one
- [ ] #4 Both are in the audit with the person
<!-- AC:END -->
