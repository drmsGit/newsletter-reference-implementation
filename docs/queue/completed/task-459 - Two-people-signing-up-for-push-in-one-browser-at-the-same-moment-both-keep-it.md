---
id: TASK-459
title: Two people signing up for push in one browser at the same moment both keep it
status: Done
assignee:
  - '@claude'
created_date: '2026-12-27T18:22:55Z'
updated_date: '2026-12-27T18:30:38Z'
labels:
  - backend
dependencies: []
type: bug
ordinal: 100100
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Found by Codex (commit 8a33cbf, a follow-up to task-448) and confirmed on 2026-12-27 on `origin/main` 19a3c0a5: the test fails with both people's addresses active, where the earlier one should be invalid.

**The defect.** `subscribe` (`backend/app/recipients/push.py`) reads the rows for the browser's endpoint, decides who takes the browser, and then writes. Nothing makes a second request wait. When two sign-ups for one browser overlap, neither sees the other's row, `_takes_browser` says yes to both, and both are stored active. No unique rule in `AddressabilityDB` refuses the second one.

**Why it matters.** The browser then shows both people's notifications to whoever uses it. ADR-205 (second addendum of 2026-12-26) rules that out: a browser belongs to the person with the latest yes. Repeating the same requests does not repair it, because an equal time does not take the browser. Only a still later yes does.

**How likely.** Rare: two requests for one browser within a fraction of a second, for example a website that sends queued sign-ups in parallel.

**`unsubscribe` has the same gap.** It reads the active rows and then marks them expired. If a sign-up moves the browser to someone else in between, the browser the visitor turned off stays on for the new holder.

**Decided with the user on 2026-12-27:** requests for the same browser wait for each other, in both functions, through a PostgreSQL advisory lock per browser. No migration. A unique index on active endpoints would also cover other writers, but needs a migration and a clean-up of existing duplicates.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Two overlapping sign-ups for one browser leave it with the person whose yes is later, and the other address invalid
- [x] #2 A browser turned off while another person's sign-up for it is being saved ends with no active holder
- [x] #3 Sign-ups for different browsers do not wait for each other
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
1. Bring in Codex's test unchanged and commit it failing.
2. backend/app/recipients/push.py: a small helper takes a transaction-level advisory lock keyed on the endpoint. subscribe and unsubscribe call it before they read the rows.
3. Add a test for the unsubscribe overlap and one for two different browsers.
4. docs/implementation/WebPush.md: one sentence. ADR-205's rule does not change, so no addendum.
5. Full backend suite.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-27: built on branch codex-intake/8a33cbf, waiting for the user's review; not on main. Codex's test and the unsubscribe test fail on the old code and pass with the fix, five runs in a row. The third test (another browser does not wait) also passes on the old code: it guards against a lock that is too wide. Full backend suite, run in three parts: 2778 passed, 10 skipped. Not covered: an address set to expired by a push service's 404 or 410 during a send does not take this lock.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Sign-ups and unsubscribes for one browser wait for each other, through a PostgreSQL advisory lock per browser held until the transaction ends. Two overlapping sign-ups leave one holder, the person with the later yes; turning a browser off during a sign-up turns it off for the new holder too. No migration; ADR-205's rule is unchanged. Verified: Codex's test and the unsubscribe test fail without the fix and pass with it; full backend suite 2778 passed, 10 skipped. task-467 describes the same bug.
<!-- SECTION:FINAL_SUMMARY:END -->
