---
id: TASK-462
title: A crash after a refused batch leaves people out who were certainly not mailed
status: Done
assignee:
  - '@claude'
created_date: '2026-12-27T18:28:28Z'
updated_date: '2026-12-27 20:39'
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
- [x] #1 After a provider definitely refused a batch, a crash while its mails go out one by one leaves at most one person uncertain
- [x] #2 People not yet tried are mailed when another worker takes over, and nobody is mailed twice
- [x] #3 A result known before the crash stays recorded
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Approved by the user 2026-12-27. When a provider definitely refused a batch, its people go back to created in the same save that marks the first single mail as sending. Then each person is marked sending right before their mail and their outcome is saved right after it. backend/app/delivery/handover.py tells backend/app/delivery/service.py about each single mail; the rest of the hand-over is unchanged. No migration. ADR-213 addendum.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Reproduced first: a crash during the third of five single mails left all five uncertain, two of them mailed and two never tried. backend/tests/test_send_refused_batch.py crashes the worker during a mail and right after a result; those tests fail on the old code. Nine deliberate breaks are caught; two more survived at first and showed code that was not needed, which was removed. Open: in the moment between the refusal and the first save, a crash still leaves the whole batch uncertain.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
After a provider refused a batch its people go back to created, in the save that marks the first single mail. Each person is marked right before their mail and their outcome saved right after it (alone in backend/app/delivery/service.py and handover.py). No migration. ADR-213 addendum 2026-12-27. Full suite passes in six parts and in one database.
<!-- SECTION:FINAL_SUMMARY:END -->
