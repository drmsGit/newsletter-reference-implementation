---
id: TASK-464
title: >-
  Repeating an old push sign-up can beat an unsubscribe made within the allowed
  clock difference
status: Done
assignee:
  - '@claude'
created_date: '2026-12-27T18:28:31Z'
updated_date: '2026-12-27 21:43'
labels:
  - backend
dependencies: []
references:
  - backend/app/recipients/push.py
documentation:
  - ADR-205
type: bug
ordinal: 106200
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Found by Codex (doc-54, architecture review of 2026-12-27). Found by reading the code at 19a3c0a5, not reproduced.

**The defect.** A website's clock may be up to a minute ahead (`CLOCK_TOLERANCE`, `backend/app/recipients/push.py:58`). Someone accepts, unsubscribes seconds later, and the website repeats the first request. Its time still lies after the refusal, so `_is_fresh_opt_in` (line 135) takes it for a new yes and opts the person in again. The comment at the constant names this risk. task-447 fixed the same repeat for every other case.

**Decided by the user on 2026-12-27:** a sign-up that was already recorded never lifts a later refusal, also within that minute. Accepting the minute as a known limit was offered and not chosen.

**A direction, not tried.** The consent event already stores `wording_accepted_at`. A yes with a time that is already recorded for the same person, brand, channel and purpose is a repeat. That seems to need no migration.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 A repeated sign-up with a time already recorded for that person, brand, channel and purpose never lifts a later refusal, also when the website's clock is ahead by up to a minute
- [x] #2 A new yes after the refusal still opts the person in
- [x] #3 ADR-205 states the rule in a dated addendum
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Approved by the user 2026-12-27. In backend/app/recipients/push.py a yes after a refusal counts only when it is later than the refusal, its time is not already in a consent event of that person, brand, channel and purpose, and it is later than the last yes known from this person in this browser. The last part covers a second device, whose yes writes no consent event. No migration. ADR-205 addendum.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Reproduced for one device and for two. The direction in the entry would have missed the second: its yes writes no consent event, because the person had already agreed. backend/tests/test_push_repeat.py covers both, an earlier yes of the same browser, a repeat after the address is gone, and that a new yes seconds later still counts. Nine deliberate breaks, all caught. Open, in the ADR-205 addendum: the repeat of a sign-up that never arrived, a second device whose repeat comes with a new endpoint, and one click for two refused brands in one browser, which opts in for the first brand only.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
After a refusal a yes counts only when it is later than the refusal, its time is not already in a consent event of that person, brand, channel and purpose, and it is later than the last yes known from this person in this browser (_is_fresh_opt_in in backend/app/recipients/push.py). No migration. ADR-205 addendum 2026-12-27. Full suite passes in six parts and in one database.
<!-- SECTION:FINAL_SUMMARY:END -->
