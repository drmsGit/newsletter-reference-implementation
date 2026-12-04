---
id: TASK-402
title: >-
  Choosing a different decision strategy on a slot with stored settings fails,
  because the editor sends only the strategy name
status: Done
assignee:
  - '@claude'
created_date: '2026-10-17T17:34:00Z'
updated_date: '2026-12-03T17:52:19Z'
labels:
  - frontend
milestone: m-0
dependencies: []
type: bug
ordinal: 100100
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Surfaced 2026-10-17 by the trailer pre-production checks (a side session's results file, docs/design/trailer/PREPRODUCTION-CHECKS.md section 5.2, with section 9 item 4), run on a scratch database; the user asked for the defects to be queued, not fixed there. Re-checked on main (cf3fab0): read in the code, and the refusal reproduced by calling the real validator on the stock strategies.

**What happens.** In the variant editor a decision slot's Strategy select calls `save.mutate({ decision_strategy: name })` and sends nothing else (frontend/src/screens/SlotSettings.tsx:89-91). `useSaveSlot` turns that into a PATCH with only the changed section (frontend/src/api/resources.ts:1756-1782). The PATCH route fills every section the caller did not send from the stored slot (backend/app/campaigns/router.py:970-977), `update_decision_slot` then validates the merged result against the newly chosen strategy (backend/app/campaigns/service.py:989, `_normalize_for_strategy`), and `_normalize_section` rejects every stored key the new strategy does not declare (backend/app/decision/strategies/base.py:64-78). The manager sees: "Not saved: strategy_config has key(s) not declared by this strategy: ['content_score_weight', 'preference_score_weight']. Allowed: (none — this strategy takes no keys here)". The choice does not stick.

**Who it hits.** The two strategies that ship are enough. `recipient_top_score` declares two weights (backend/app/decision/strategies/recipient_top_score.py:40-), `top_score` declares none (top_score.py:32). Calling `normalize_slot_config` with the stored weights of the first and the second as target is refused; the other direction is accepted, because there is nothing stored to reject and the defaults fill in. So on any slot that stores weights, "choose Top Score" cannot be done in the editor. The checks reported that every slot the demo reset builds stores the two weights. A strategy a developer drops in as one file (trailer scene S14) fails the same way on those slots unless the file happens to declare the same two keys; the checks only got it to save by editing the new file to declare `content_score_weight` and `preference_score_weight`, which is the fix in the wrong place.

**The server is not the defect.** The PATCH route's own comment says the refusal "can fire on a section the caller did not send, when the strategy changed underneath it. That is the right answer: the stored config is genuinely invalid for the new strategy" (router.py:988-992), and `update_decision_slot` says "Switching strategies re-derives the structure" (service.py:987-988). The defect is that the editor offers a choice it cannot complete, and gives the manager no way to say what becomes of the old settings. A fix must not loosen the server's validation for a caller that sends a stale key explicitly.

**The narrow send is pinned on purpose, and by a test that cannot see this.** task-264 made a strategy change send only the strategy and killed the mutant "strategy change resending everything" (docs/queue/completed, task-264 notes). frontend/src/screens/SlotSettings.test.tsx:136-142 asserts the body is exactly `{ decision_strategy: 'top_score' }` against a fetch stub whose stored `strategy_config` is `{ preference_score_weight: 10 }` (line 38-39) and which does not enforce declared keys, so the test is green while the real server refuses. A fix changes that test deliberately; the stub should enforce what the server enforces.

**Options, not decided here.** (a) The editor sends the new strategy's shape along with the name: keep the stored keys the new strategy declares, drop the rest, let defaults fill; the same for `candidate_filter` (both stock strategies declare `category_ids`, a dropped one may not). (b) The server, when a PATCH changes `decision_strategy` and the caller did not send `strategy_config` or `candidate_filter`, re-derives both from the new strategy, keeping compatible keys (what the service comment already claims). Whichever is chosen, something the manager tuned is lost on a switch and a switch back finds defaults; the screen should say so, or keep nothing silently. The raw server message names internal keys; TASK-398 (labels, not internal names) is the wider question and not a duplicate.

Not a duplicate: nothing in the queue or in docs/queue/completed names this; task-144 and task-264 built the declaration and the editor and are the context.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Choosing Top Score on a slot that stores the two weights of Recipient Top Score saves, and the slot then shows no weight fields
- [x] #2 A strategy dropped in as a single file that declares different settings can be chosen on a slot with stored settings, with no edit to that file
- [x] #3 What becomes of the settings the new strategy does not declare is stated on screen, and a switch back shows what the screen said it would
- [x] #4 The server still refuses a key the strategy does not declare when a caller sends it explicitly; its validation is not loosened
- [x] #5 The SlotSettings client test enforces declared keys in its stub, so it fails without the fix, and the fix is mutation-checked
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
1. Make the SlotSettings test stub enforce declared keys like normalize_slot_config (unknown keys refused, defaults filled), so the narrow-send test goes red.
2. Editor (decided with the user 2026-12-03, option a): on a strategy change send decision_strategy plus the stored strategy_config and candidate_filter keys the new strategy declares; drop the rest. Server validation untouched.
3. A standing note under Strategy states that settings the new strategy does not take are dropped and come back at their defaults.
4. Tests: switch saves and shows no weight fields; a strategy with different settings can be chosen; switch back shows defaults; mutation-check the fix.
5. Live check in the manager app on a demo slot.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-03. Decided with the user: option (a), the editor, not the server; a standing note on screen, not a per-switch list.

- `frontend/src/screens/SlotSettings.tsx`: a strategy change now sends `decision_strategy` plus `candidate_filter` and `strategy_config`, each cut by `carryOver` to the keys the new strategy declares (from `useStrategies` metadata). The server fills the rest from defaults. This reverses task-264's name-only send on purpose; the comment on `carryOver` says so. A standing note under Strategy: "Changing the strategy keeps the settings the new one also takes; settings the new one does not take are dropped, and switching back starts them from their defaults."
- `frontend/src/screens/SlotSettings.test.tsx`: the PATCH stub now merges unsent sections from the stored slot and normalizes them against the target strategy as `_normalize_section` does (refuses undeclared keys, fills defaults). A third stub strategy, `freshest`, declares a setting of its own and no category filter, standing in for a dropped-in file (AC 2). The old test "changes the strategy, sending only the strategy" is replaced by three outcome tests: switch to Top Score saves and shows no weight fields (AC 1); switch to Freshest works (AC 2); the note shows and a switch back finds the defaults, 25 → 10 (AC 3).
- Red first: all three failed on the unfixed editor. Mutation check, each restored afterwards: no key filter (3 fail), name-only send (3 fail), note removed (1 fail), candidate_filter not sent (2 fail).
- AC 4: no backend file changed; `tests/test_slot_refusals.py` 5 passed (PUT/PATCH refusal of an undeclared key).
- Frontend suite: 60 files, 457 tests passed; tsc and eslint clean.
- Live check, local manager app on the mini, demo slot 4 (Hüttensaison-Finale, Image Left): Recipient Top Score → Top Score saved with no error, weight fields gone, categories kept; back to Recipient Top Score showed the weights at defaults 1/10, which equal what the demo stored, so slot 4 is unchanged in the DB.
- Not done: a real strategy file dropped into the running app (AC 2 rests on the stub test; the editor reads declarations generically). Other API callers that send only the name still get the 400, by design of option (a).
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Switching a decision slot's strategy in the variant editor no longer fails on stored settings. The editor sends the new strategy together with the stored settings and categories it also declares, drops the rest, and says so on screen; switching back finds the defaults. Server validation is unchanged. Tests: the client stub now enforces declared keys like the server, three new outcome tests (red before the fix, four mutants killed), frontend 457/457, backend slot refusals 5/5, live round trip on demo slot 4.
<!-- SECTION:FINAL_SUMMARY:END -->
