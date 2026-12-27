---
id: TASK-127.6
title: 'Send engine: a highest speed, and no shipped limit of 1000 people'
status: To Do
assignee: []
created_date: '2026-12-26 16:52'
updated_date: '2026-12-27 11:05'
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
ordinal: 200560
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
A company sets the highest speed in mails per hour, to stay within its provider's limit or to spread the clicks to its website. It applies across all workers and all running sends. The largest allowed audience stays a company setting; 1000 is our working default and is not one to ship, so an installation has to be asked for its own (the intake document, task-420). A speed per single send is left out on purpose.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 With a speed set, all workers together stay below it
- [ ] #2 Without one, only the provider's own limit applies
- [ ] #3 A new installation is asked for its largest audience instead of getting 1000 silently
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-27, from the user while building task-127.4: a company with 1000 subscribers feels a wrong send differently from one with 500000, and a send that small is over within seconds, so Stop has no use there without a highest speed. When this is built: consider the speed in mails per minute as well as per hour, and say in the setting's text that it is also what gives a small list time to stop.
<!-- SECTION:NOTES:END -->
