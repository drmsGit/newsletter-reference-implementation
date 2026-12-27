---
id: TASK-463
title: >-
  One mail can show the same article twice when a shared slot is ranked again
  during a send
status: To Do
assignee: []
created_date: '2026-12-27T18:28:29Z'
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
- [ ] #1 No mail shows the same article in two slots when the shared slot is ranked again during the send
- [ ] #2 Codex's test test_send_group_concurrent_picks.py passes and is on main
<!-- AC:END -->
