---
id: TASK-461
title: An opt-out while a send waits can be missed for much longer than a minute
status: Done
assignee:
  - '@claude'
created_date: '2026-12-27T18:28:27Z'
updated_date: '2026-12-27 20:23'
labels:
  - backend
dependencies: []
references:
  - backend/app/delivery/pace.py
  - backend/app/delivery/handover.py
  - backend/app/delivery/service.py
documentation:
  - >-
    docs/architecture/ADR/ADR-213 — Large Sends Run in Portions Through a
    Worker.md
type: bug
ordinal: 105900
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Found by Codex (doc-61 and doc-56, architecture review of 2026-12-27). Found by reading the code at 19a3c0a5, not reproduced.

**Decided by the user on 2026-12-27:** the limit of about one minute holds for both waits below. After a longer wait, consent and exclusions are checked again before anything more goes out. Leaving the five minutes after "too fast" as they are was offered and not chosen.

- **After the speed is lowered.** `_seconds_left` (`backend/app/delivery/pace.py:62`) charges the last call at the speed set now: 100 mails at 60 an hour are 6000 seconds, so the next mail can wait 100 minutes. `_hand_over_batch` looks at `LONGEST_TURN` only after a call (`backend/app/delivery/service.py:1649`), so that mail goes out without a new check. ADR-213's addendum on the highest speed promises about a minute, "also when the speed is lowered while a send runs".
- **After "too fast".** `hand_over` and `one_by_one` (`backend/app/delivery/handover.py`) wait up to `LONGEST_WAIT`, 300 seconds, and call again with the mails they already had.

**The exception.** After a lost answer the identical call has to be repeated, because the first may have been accepted. Nobody may be taken out of it then.

**For the final-design pass.** "Every turn mails somebody" (the comment at line 1648) must stay true, or a slow send never moves. Open: whether a finished call is charged at the speed it was made at, which would remove the long wait. ADR-213 needs a dated addendum: it also says the last call of the minute may still wait for its turn.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Someone who opts out during a wait of more than about a minute gets no mail afterwards, both after a lowered speed and after a provider's "too fast"
- [x] #2 A repeat after a lost answer stays identical to the first call
- [x] #3 A send at the lowest speed still moves forward, and other sends get their turn
- [x] #4 ADR-213 states the rule in a dated addendum
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Approved by the user 2026-12-27. Before every call to the provider, backend/app/delivery/service.py asks how old the check of the people in it is. Older than pace.LONGEST_TURN: the gate and the addresses are asked again for these people only; whoever may no longer be mailed is left out as created and the portion is taken anew afterwards, as in task-460. handover.py asks the same after each too-fast wait and before each single mail, with the five-minute limit unchanged, and never after a lost answer. Also covers several workers sharing a low speed. A finished call stays charged at the speed set now: the long wait is what the company asked for. No migration. ADR-213 addendum.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Reproduced first, with a third case beyond the entry: several workers sharing a very low speed, where one waits several turns. All tests with an opt-out after a long wait in backend/tests/test_send_long_waits.py fail on the old code. Sixteen deliberate breaks are caught, five of them only after more tests were added. test_send_speed.py expected that without a speed the check at the start of a portion counts for ever; it now counts for a minute. Open: a wait that ends while the check is under a minute old asks nothing. The long wait after lowering a speed stays, as decided with the user.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Right before each call to the provider a check older than a minute is made again for the people of that call: the gate and their addresses (_Check, _no_longer, _hand_over_now in backend/app/delivery/service.py; still in backend/app/delivery/handover.py). Whoever may no longer be mailed is left out and goes through the full check anew. Never after a lost answer, and the five-minute limit is unchanged. No migration. ADR-213 addendum 2026-12-27. Full suite passes in six parts and in one database.
<!-- SECTION:FINAL_SUMMARY:END -->
