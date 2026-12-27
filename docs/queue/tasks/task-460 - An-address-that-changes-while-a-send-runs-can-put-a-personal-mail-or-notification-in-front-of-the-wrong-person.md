---
id: TASK-460
title: >-
  An address that changes while a send runs can put a personal mail or
  notification in front of the wrong person
status: To Do
assignee: []
created_date: '2026-12-27T18:27:39Z'
updated_date: '2026-12-27T18:28:50Z'
labels:
  - backend
dependencies: []
references:
  - backend/app/delivery/service.py
documentation:
  - >-
    docs/architecture/ADR/ADR-213 — Large Sends Run in Portions Through a
    Worker.md
  - ADR-205
type: bug
ordinal: 105800
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Found by Codex (doc-58 and doc-57, architecture review of 2026-12-27). Found by reading the code at 19a3c0a5, not reproduced. Accepted as a bug by the user on 2026-12-27.

**The defect.** A worker checks a portion of up to 500 people and reserves each email address once, when the portion begins (`_claim_addresses`, `backend/app/delivery/service.py:1785`). At every group of 100 it loads the address rows again by id (`_in_groups`, lines 1297-1304) and then uses whatever they hold (line 1578). Nothing compares the value with the one that was reserved, or looks at the row's status.

- **Email.** `_upsert_address` (`backend/app/recipients/service.py:382-421`) changes the value in the same row. If the CRM changes Alice's address to one Bob also has while the portion runs, that inbox can get Bob's mail and Alice's personal mail, although the reservation exists to give one address one mail.
- **Web Push.** When someone else signs up in the browser, or the browser is turned off, the old row becomes `invalid` or `expired`. The worker still sends to it, so the notification can appear for whoever uses the browser now.

**Why it matters although the window is short.** Both show personal content to the wrong person. An ordinary correction of an address does no harm; the newer address is the better one, as long as nobody else has it in this send.

Both cases belong in one task because the check goes in the same place.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A mail goes only to the address that was checked and reserved for that person, or to a changed one that was checked and reserved anew
- [ ] #2 When two people come to share an address during a send, that inbox gets one mail
- [ ] #3 A browser that changed hands or was turned off before a group begins gets no notification for the earlier person
- [ ] #4 The person's other usable devices are still reached, and a skipped address is recorded with its reason
<!-- AC:END -->
