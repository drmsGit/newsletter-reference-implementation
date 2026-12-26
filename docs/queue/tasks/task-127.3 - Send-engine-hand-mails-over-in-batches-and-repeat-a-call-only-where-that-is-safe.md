---
id: TASK-127.3
title: >-
  Send engine: hand mails over in batches, and repeat a call only where that is
  safe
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
ordinal: 200530
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
A separate interface for providers that take many mails per call, as ADR-161 point 1 rules out optional methods. The adapter states its batch size, its rate limit and whether a repeated call with the same unique key is safe. Resend implements it (100 a call, key kept for 24 hours) and so does the mock. No answer: the identical call is repeated a few times where safe; otherwise the batch's people become uncertain. A refusal because of the rate limit waits and tries again rather than failing. Never tested against the real provider here.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A provider without batches still works, one mail at a time
- [ ] #2 No answer, repeat safe: the identical call with the same key is repeated and nobody is mailed twice
- [ ] #3 No answer, repeat not safe or still none: the whole batch is uncertain and never sent again
- [ ] #4 A partial answer records each person's own outcome
- [ ] #5 A rate-limit refusal is waited out
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Settle these before writing code (found while writing ADR-213, 2026-12-26):
1. How many people are marked "sending" at once. Suggested: only the batch being handed over, never the whole portion, and one person where the provider takes one mail per call. Otherwise a crash makes people uncertain who were never handed over.
2. Today's unique key is per person; a batch call needs one per call. A later run that puts people into a different batch gets no protection from the old key.
<!-- SECTION:NOTES:END -->
