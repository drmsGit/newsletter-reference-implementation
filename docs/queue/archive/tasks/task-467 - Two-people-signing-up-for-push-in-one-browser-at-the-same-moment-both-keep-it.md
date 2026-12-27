---
id: TASK-467
title: Two people signing up for push in one browser at the same moment both keep it
status: To Do
assignee: []
created_date: '2026-12-27T18:28:34Z'
updated_date: '2026-12-27T18:30:55Z'
labels:
  - backend
dependencies: []
references:
  - backend/app/recipients/push.py
documentation:
  - ADR-205
type: bug
ordinal: 106500
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Found by Codex (8a33cbf). Accepted as a bug by the user on 2026-12-27. Low in the range because it is rare. **Reproduced** on 2026-12-27 on 19a3c0a5: the test failed three times out of three.

**The defect.** `subscribe` (`backend/app/recipients/push.py:159-202`) reads the rows for the browser, decides who takes it, then writes. Nothing makes a second request wait. If both read before either has written, both people keep an active address and the browser can get both people's notifications, against ADR-205. Repeating the same requests does not repair it; a later yes does.

**A direction, not tried.** A lock for the length of the transaction, keyed by the browser's endpoint, taken before the rows are read. Other sign-ups do not wait, and there is no migration. Open: whether `unsubscribe` takes the same lock.

**The failing test lands together with the fix:** `git checkout 8a33cbf7a358 -- backend/tests/test_push_intake_concurrency.py`.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Two simultaneous sign-ups in one browser leave it with the person who said yes later
- [ ] #2 Sign-ups in different browsers do not wait for each other
- [ ] #3 Codex's test test_push_intake_concurrency.py passes and is on main
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-27: closed by the user as a duplicate of task-459, which is done and on main (merge bea19a06). That fix meets all three criteria here, and unsubscribe takes the same lock.
<!-- SECTION:NOTES:END -->
