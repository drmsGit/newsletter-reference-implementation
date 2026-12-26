---
id: TASK-448
title: >-
  Repeating the first person's old push sign-up takes a shared browser back from
  the second
status: Done
assignee:
  - '@claude'
created_date: '2026-12-26 12:41'
updated_date: '2026-12-26 14:26'
labels:
  - backend
dependencies: []
type: bug
ordinal: 100200
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Found while designing task-447 and reproduced on 2026-12-26 in the test database.

**The defect.** Two people use one browser. Anna signs up for push, then Ben does, and `subscribe` (`backend/app/recipients/push.py`) moves the browser to Ben: ADR-205 point 2, whoever subscribed in it last holds it. When the website repeats Anna's old request, the browser moves back to her: her address turns active again and Ben's invalid. Anna's notifications then appear for whoever uses the browser, and Ben gets none.

task-447 fixed the same kind of repeat for consent. This is about the address, which its rule deliberately leaves out: the address is stored in every case.

**A direction, not decided.** Keep `accepted_at` with the address as well, and move a browser between people only for a later yes than the one that holds it. Open: what happens when no time is sent, and whether the time belongs in the address value or a column. Goes to the user in the final-design pass.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Repeating the first person's older sign-up leaves the browser with the second person
- [x] #2 A later sign-up by the first person moves the browser back to them
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Proposed 2026-12-26, waiting for the user's approval; no code changed yet.
1. The address value keeps accepted_at beside the keys, when one was sent. JSON, so no migration; the send adapter reads only the keys it knows.
2. A browser held by someone else moves only for a yes later than the holder's. Not later: it stays with the holder, and the caller's person gets an invalid row, which the answer shows as status.
3. The holder has no time stored: it moves, as today. No time sent: it moves, as today, because without a time the last one to sign up is the best guess.
4. The same person, browser turned off: a yes not later than the stored one updates the keys and leaves it off. A later one, or none, turns it on.
5. Consent is untouched: task-447's rule decides it separately.
6. Files: backend/app/recipients/push.py, backend/app/recipients/models.py (the comment on status), backend/tests/test_push_intake.py, docs/implementation/WebPush.md, and a dated addendum to ADR-205, whose point 2 says a repeat sets the row active and whose addendum says the address is updated in every case.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-26, reproduced as well: Anna's sign-up that arrives for the first time after Ben's, though she clicked before him, takes the browser from him; and a browser reported as turned off (expired) comes back active when the old sign-up is repeated.

2026-12-26: approved by the user and built. Without a time the last sign-up wins, as before. A turned-off browser follows the same rule, and so does one a push service answered 404 or 410 for. Recorded in ADR-205, second addendum of that day. Rows stored earlier have no time, so one repeat can still move them.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
A browser changes hands or comes back on only for a later yes. The time is kept in the address value, so there is no migration. Verified: six new cases failed on the old code and pass now; eleven deliberate breaks of the code are each caught; the full backend suite, ruff and the client type check pass. The client types are regenerated.
<!-- SECTION:FINAL_SUMMARY:END -->
