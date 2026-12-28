---
id: TASK-463
title: >-
  One mail can show the same article twice when a shared slot is ranked again
  during a send
status: Done
assignee:
  - '@claude'
created_date: '2026-12-27T18:28:29Z'
updated_date: '2026-12-27 21:15'
labels:
  - backend
dependencies: []
references:
  - backend/app/decision/service.py
  - backend/app/delivery/service.py
documentation:
  - >-
    docs/architecture/ADR/ADR-084 — Decision Slots May Resolve One or Multiple
    Content Records.md
type: bug
ordinal: 106100
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Found by Codex (bfe1053, test updated in 4835b43). Accepted as a bug by the user on 2026-12-27. **Reproduced** on 2026-12-27 on 19a3c0a5: the test failed three times out of three.

**The defect.** A slot that is the same for everyone is ranked once per group of 100 people. `execute_decision_slot` (`backend/app/decision/service.py:93-109`) checks that ranking against what the mail already shows. The send loop then does not use it: it reads the slot's stored set again (`latest_pick_set`, `backend/app/delivery/service.py:1490`). The set for everyone is updated in place (`_store`), so another session can change it between the check and the read, and the mail shows an article a second time.

**When it happens.** Two slots in one mail that can show the same article, and a second ranking with another result while a group is being sent: by the decision route, or by a second worker on the same send. Up to about 100 people per worker each time. The delivery record shows what was really sent.

**A direction, not tried.** Use what was checked: keep the stored picks beside the ranking for the group. Everyone in a group then gets the answer the group began with, the rule task-234 chose. A person's own set must still come before the one for everyone.

**The failing test lands together with the fix:** `git checkout 4835b438741b -- backend/tests/test_send_group_concurrent_picks.py`.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 No mail shows the same article in two slots when the shared slot is ranked again during the send
- [x] #2 Codex's test test_send_group_concurrent_picks.py passes and is on main
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Approved by the user 2026-12-27. backend/app/decision/service.py keeps the stored picks of a slot that is the same for everyone beside its ranking for the group, and checks those against what the mail already shows. latest_pick_set in backend/app/decision/sets.py takes them, and the send loop in backend/app/delivery/service.py passes them, so what was checked is what the mail shows. A person's own set still comes first. No migration, no ADR change: ADR-084 addendum 2026-10-11 point 3 already states the rule. Left alone: a slot ranked for one person is still read again right after it is saved.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Codex's test reproduced it every time: the second mail showed one article in both slots. Beside it, backend/tests/test_send_shared_picks.py covers a ranking that counts from the next group, picks whose rows are gone, a person's own set, a ranking stored by another session in the moment between storing and checking, and a slot that finds nothing now. Six deliberate breaks: five caught, the sixth cannot be reached, because an empty result never comes to the read. Left alone: a slot ranked for one person is read again right after it is saved, so a second ranking of that very person in that moment could still repeat an article in one mail.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
The stored picks of a slot that is the same for everyone are kept for the group (execute_decision_slot in backend/app/decision/service.py), checked against what the mail already shows, and handed to latest_pick_set by the send loop, so the mail shows what was checked. A person's own set still comes first. No migration; ADR-084 addendum 2026-10-11 point 3 already states the rule. Full suite passes in six parts and in one database.
<!-- SECTION:FINAL_SUMMARY:END -->
