---
id: TASK-466
title: >-
  The drift list keeps showing an opt-out the CRM has confirmed through the
  contact call
status: To Do
assignee: []
created_date: '2026-12-27T18:28:33Z'
labels:
  - backend
dependencies: []
references:
  - backend/app/recipients/service.py
documentation:
  - docs/architecture/ADR/ADR-163 — Per-Channel Consent and Addressability.md
type: bug
ordinal: 106400
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Found by Codex (doc-64, architecture review of 2026-12-27). Found by reading the code at 19a3c0a5, not reproduced. Accepted as a bug by the user on 2026-12-27.

**The defect.** `create_recipient` writes a consent event only when the status differs from the one in force (`backend/app/recipients/service.py:353`). After a reader unsubscribes, a CRM that sends `opted_out` through `POST /recipients` changes nothing. Its last recorded word stays the old opt-in, so `page_consent_drift` (line 520) keeps saying the CRM has not been told. `sync_consent_from_crm` always records, for this very reason.

**Consequence.** A wrong entry in a list, no wrong mail. For a CRM that only uses the contact call it never clears.

**Direction agreed with the user:** record the confirmation when it differs from the CRM's own last word. That is one row per real confirmation and none per routine sync, which is why unchanged states are skipped today.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 An opt-out confirmed through the contact call takes the person off the drift list
- [ ] #2 A contact update that sends no consent leaves the entry on the list
- [ ] #3 A routine sync that repeats the CRM's last word writes no event
- [ ] #4 The reader's own unsubscribe stays recorded unchanged
<!-- AC:END -->
