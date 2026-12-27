---
id: TASK-470
title: The CRM sync log can count a change that was none
status: Done
assignee:
  - '@claude'
created_date: '2026-12-27T18:33:32Z'
updated_date: '2026-12-27T18:37:21Z'
labels:
  - backend
dependencies: []
references:
  - backend/app/recipients/service.py
documentation:
  - ADR-163
type: bug
ordinal: 106800
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Found by Codex (c90df06, source 19a3c0a5, task-457). **Reproduced** on 2026-12-27: the test failed three times out of three.

**The defect.** `sync_consent_from_crm` (`backend/app/recipients/service.py`) reads the consent in force before it takes the hold on the person; the hold comes only later, inside `record_consent`. When a bounce is being saved while the CRM reports the same opt-out, the CRM call waits, confirms what is already in force, and still logs one change. task-457 put the hold before the read in the other places; this one was not among them.

**Consequence.** A wrong `changes_applied` in the sync log, nothing else found: the consent event is always written here, so who gets mail and the drift list do not depend on it. The opposite error, a real change logged as none, looks possible too and was not tested.

**Decided by the user on 2026-12-27:** build it now. The rule already stands in ADR-163's fourth addendum of 2026-12-27: code that reads consent before deciding what to write takes the hold first.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 A CRM call that waited for another change and then only confirms it is logged with 0 changes
- [x] #2 Codex's test test_consent_sync_changes_applied.py passes
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
1. Bring in Codex's test unchanged and commit it failing.
2. backend/app/recipients/service.py, sync_consent_from_crm: call one_at_a_time directly before the consent in force is read.
3. ADR-163, fourth addendum of 2026-12-27, point 2: add the CRM consent sync to the list of places.
4. Codex's test repeatedly, then the full backend suite.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-27: built on branch codex-intake/c90df06, waiting for the user's review; not on main. Codex's test failed on the old code ([1, 1] instead of [1, 0]) and passes with the fix, five runs in a row. Full backend suite, run in four parts: 2779 passed, 10 skipped. Not tested: the opposite error, a real change logged as none.

2026-12-27: approved by the user and merged into main.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
The CRM consent sync holds the person before it reads the consent in force, so a call that waited for another change and only confirms it is logged with 0 changes. One line; ADR-163's list of places names it. Verified: Codex's test fails without the fix and passes with it; full backend suite 2779 passed, 10 skipped. Not tested: a real change logged as none.
<!-- SECTION:FINAL_SUMMARY:END -->
