---
id: TASK-464
title: >-
  Repeating an old push sign-up can beat an unsubscribe made within the allowed
  clock difference
status: To Do
assignee: []
created_date: '2026-12-27T18:28:31Z'
updated_date: '2026-12-27T18:28:48Z'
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
- [ ] #1 A repeated sign-up with a time already recorded for that person, brand, channel and purpose never lifts a later refusal, also when the website's clock is ahead by up to a minute
- [ ] #2 A new yes after the refusal still opts the person in
- [ ] #3 ADR-205 states the rule in a dated addendum
<!-- AC:END -->
