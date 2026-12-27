---
id: TASK-462
title: A crash after a refused batch leaves people out who were certainly not mailed
status: To Do
assignee: []
created_date: '2026-12-27T18:28:28Z'
labels:
  - backend
dependencies: []
references:
  - backend/app/delivery/handover.py
  - backend/app/delivery/service.py
documentation:
  - >-
    docs/architecture/ADR/ADR-213 — Large Sends Run in Portions Through a
    Worker.md
type: bug
ordinal: 106000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Found by Codex (doc-60, architecture review of 2026-12-27). Found by reading the code at 19a3c0a5, not reproduced. Accepted as a bug by the user on 2026-12-27.

**The defect.** `_hand_over_now` marks the whole batch `sending` and commits (`backend/app/delivery/service.py:1679`). When the provider refuses it because of one bad mail, the mails go out one by one (`backend/app/delivery/handover.py:76`), and the outcomes are saved together only after the last one (service.py:1709). A worker that dies in between leaves everyone `sending`. They become `uncertain` and are never mailed.

**Why this is not covered by what ADR-213 accepts.** It accepts one uncertain batch per worker after a crash because nobody can tell what the provider did. Here the refusal proved that nobody was accepted, so only the mail being sent at that moment is uncertain. People who did get theirs are recorded wrongly as well.

Nobody is mailed twice today, and that must stay so.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 After a provider definitely refused a batch, a crash while its mails go out one by one leaves at most one person uncertain
- [ ] #2 People not yet tried are mailed when another worker takes over, and nobody is mailed twice
- [ ] #3 A result known before the crash stays recorded
<!-- AC:END -->
