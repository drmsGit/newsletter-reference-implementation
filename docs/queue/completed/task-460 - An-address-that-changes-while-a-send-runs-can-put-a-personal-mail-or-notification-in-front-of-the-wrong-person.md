---
id: TASK-460
title: >-
  An address that changes while a send runs can put a personal mail or
  notification in front of the wrong person
status: Done
assignee:
  - '@claude'
created_date: '2026-12-27T18:27:39Z'
updated_date: '2026-12-27 19:38'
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
- [x] #1 A mail goes only to the address that was checked and reserved for that person, or to a changed one that was checked and reserved anew
- [x] #2 When two people come to share an address during a send, that inbox gets one mail
- [x] #3 A browser that changed hands or was turned off before a group begins gets no notification for the earlier person
- [x] #4 The person's other usable devices are still reached; when nobody is left to reach, the execution records the reason (reworded 2026-12-27 with the user: a single skipped device is not recorded)
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Approved by the user 2026-12-27. In backend/app/delivery/service.py: remember each address as the portion's check saw it; right before a batch is handed over, read those rows again. Unchanged and active: mailed. Anything else: the person is left unmailed and the portion is given back once its other people are done, so the full check (gate and reservation) runs again with the current addresses. No migration. ADR-213 gets a dated addendum. Changed against criterion 4, agreed with the user: a reason is recorded when the person gets nothing at all, not for each single device.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Reproduced first: two mails to one inbox, and a notification to a browser that had changed hands. Ten tests in backend/tests/test_send_address_changes.py fail on the old code and pass now, among them two workers with the address moving between their portions. Ten of eleven deliberate breaks are caught; the eleventh, dropping populate_existing in _addresses_now, changes nothing today because every group begins with a forgotten session, and it stays as protection. test_group_lookups.py expected a change to count from the next group; it now counts at once. Measured with 10,000 people, two workers, no provider wait: 566 and 596 mails a second before, 592 and 557 after. Left open, in the ADR-213 addendum: a change during the provider call or while a refused batch goes one by one, the wait after too fast (task-461), and a second holder who stays excluded when the first one moves away before being mailed.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Right before a call to the provider the addresses of its people are read again (_addresses_now, _hand_over_now in backend/app/delivery/service.py). Whoever changed is left unmailed, the others go, and the portion is taken anew so the whole check and the reservation run with the current addresses. No migration. ADR-213 addendum 2026-12-27. Full suite passes in six parts and in one database.
<!-- SECTION:FINAL_SUMMARY:END -->
