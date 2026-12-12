---
id: TASK-404
title: >-
  The demo's one reader who unsubscribes stays reachable, and nobody in the demo
  is opted out or suppressed
status: Done
assignee:
  - '@claude'
created_date: '2026-10-17T17:34:00Z'
updated_date: '2026-12-12T12:54:25Z'
labels:
  - backend
milestone: m-0
dependencies: []
type: bug
ordinal: 100300
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Surfaced 2026-10-17 by the trailer pre-production checks (a side session's results file, docs/design/trailer/PREPRODUCTION-CHECKS.md section 1.3, with section 9 item 1), run twice against a demo reset on a scratch database; the user asked for the defects to be queued, not fixed there. Re-checked on main (cf3fab0) by reading the seed. Both flaws are in the demo seed, not in the product's consent logic.

**1. The unsubscribe loses to the opt-in.** `create_readers` writes each reader's email opt-in as a `ConsentEventDB` with no `created_at` (backend/app/demo/people.py:83-90), so it carries the clock of the reset. The editions are sent through the real path and dated back (Familienherbst on 2026-10-08, backend/app/demo/editions.py:47), and the one reader who leaves is written through `record_consent` and then dated `opened_at + 2 minutes`, a past date (editions.py:239-246). Consent is the latest event by `created_at`, then id (backend/app/recipients/consent.py:124-150, and the SQL form at 402-432), so the later opt-in wins and the reader is reachable again. Observed on scratch: the reader who unsubscribed (a different one at each reset, #422 then #533) was in the next send's audience, and the Reparaturwoche send went to them. The demo shows an unsubscribe with no effect, the opposite of what the consent floor promises ([[ADR-163 — Per-Channel Consent and Addressability]], [[ADR-195 — A Transactional Send Skips the Opt-In Check, Never Provider Suppression]], and point 6 of [[ADR-196 — Reporting Is the Campaign's Results Section; Analysis Belongs in the Adopter's Tools]], which is why the seed writes the event through a delivery). It passes its test because backend/tests/test_demo_reset.py:169 only counts that one row with `source="unsubscribe"` exists, not that the reader is unreachable. Any future reset has the same order, because every edition date is fixed in the past and the opt-ins are always written now.

**2. Nobody is opted out or suppressed, so the exclusion counts are zero.** The audience is resolved from consenting readers only, with no consent event meaning no grant (backend/app/audience/service.py:660-700), so the only ones who can show up as left out are readers who have a consent record that is not an opt-in. The seed has none: every reader's latest email event is an opt-in or, for every 25th reader, absent (people.py:83), and those never enter an audience. The one bounce in a hundred is written as a plain engagement event (editions.py:207-212), not through the provider path that suppresses (backend/app/providers/service.py:233 calling `suppress_recipient`, backend/app/recipients/service.py:39), so there is no provider-sourced opt-out either. Observed: every sent campaign records Excluded 0; each audience group's reachability line on the Send screen reads "N of N in this group can be reached on email now"; planning a send for Familie & Kinder gave 123 recipients and fired as 123 sent, 0 excluded. So trailer scene S09 ("who was left out for consent and who for suppression") cannot be drawn from the demo.

**Options for the fix, not decided here.** For 1: date the opt-ins back before the first edition (consistent with how the editions are dated back), or write the unsubscribe at reset time; either leaves the unsubscriber unreachable. For 2: add readers who are members of an audience group but opted out after joining it, and some suppressed the way the webhook does it (the same `suppress_recipient`), so a group's reachability line is below its member count and a send reports a non-zero Excluded with its stage. They must fit the send cap, which the reset reads and never raises, and the segments are tuned to it (people.py MAIN_INTERESTS, editions.py:174-176).

**What a fix disturbs.** The demo's figures are quoted by the trailer brief and storyboard (docs/design/trailer/), and the reset prints a summary line with the unsubscribe (backend/app/demo/reset.py:268). Re-run the checks after the change and correct what those two quote; do not edit them from here.

Not a duplicate: task-71 built the demo and its notes ask for "an unsubscribe" among the believable results; no task in the queue or docs/queue/completed names the order of the two rows.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 After a demo reset the reader who unsubscribed is not reachable: out of the resolved audience of the next send, read through the consent logic and not by counting rows
- [x] #2 After a reset at least one member of an audience group is opted out and one is suppressed the way the provider webhook does it, so the audience page counts them under Not agreed to email and they are out of every later send (reworded 2026-12-12: an audience-group send never marks them Excluded, it drops them at resolution, ADR-195 floor and ADR-176 point 4)
- [x] #3 No demo segment exceeds the send cap, which stays as it is
- [x] #4 test_demo_reset asserts all of the above and fails when the old order of the two rows is restored
- [x] #5 The figures the trailer brief and storyboard quote from the demo are re-read after the change, and the differences are reported to the user
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
1. people.py: date every consent event the seed writes before the first edition (deterministic, no extra rng draws); every 50th reader (offset 10) opts out of Outdoor email after opting in, also before the first edition.
2. editions.py: a demo bounce is suppressed through suppress_recipient as the webhook does for a hard bounce, dated at the bounce and linked to its delivery.
3. test_demo_reset: the unsubscriber is out of the Familie & Kinder audience and the send-time stack excludes them at the consent stage; opted-out and suppressed members show as Not agreed on the audience page; failing first.
4. Reset the dev demo, re-read the trailer figures, report the differences.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-10-17, added at the user's request: two more demo-data findings of the same checks file (docs/design/trailer/PREPRODUCTION-CHECKS.md sections 6 and 1.2) that no task covered, worth deciding in the same pass.

3. Readers whose language is en receive the German send. Reader #4 (Daniel Turner, English) is among the 123 recipients of the German Familienherbst, because the demo's Familie & Kinder group has no language rule; audience rules can select by language (frontend/src/api/resources.ts:516, the languages a rule can choose from), so the demo groups behind a German send should use one, or the demo should say why it does not. None of the three readers the trailer names is affected.

4. Every demo campaign's results carry the footnote Unsubscribes made before 12.10.2026 are not counted. The footnote shows when any of the campaign's sends was created before UNSUBSCRIBES_COUNTED_SINCE (backend/app/campaigns/results.py:41-45 and :81), the moment consent events began to record their delivery (migrate_0048). The demo dates its editions before it (Familienherbst on 2026-10-08), but writes its own unsubscribe linked to its delivery, so that one is counted (the card shows Unsubscribes 1 beside the footnote). The footnote is true for real data and noise in the demo: dating the demo sends after the cutoff, or the reset saying why it stays, would settle it. Not a product defect.

2026-12-12, done. AC #2 reworded with the user: an audience-group send never marks an opted-out or suppressed reader Excluded; the floor drops them at resolution (ADR-195) and the fire-time re-resolution deletes their unsent rows (ADR-176 point 4). Only addressability (no or duplicate address) or a send with no audience group can show a consent or suppression stage in Excluded, and the group's 'N of N can be reached' line drops only for addressability. Where the product shows who was left out is the audience page's 'Not agreed to email −N' line and, per person, 'why is Anna (not) in it' (audience_memberships). So trailer scene S09 cannot be drawn from a send's Excluded column even with this seed.

Seed: every consent event is dated on or before 2025-10-01 (CONSENTED_BY − i % 365 days, no random draw), so the back-dated Familienherbst unsubscribe is the latest event; 20 readers (i % 50 == 10) opt out of Outdoor email after opting in, before the first edition; each demo bounce goes through suppress_recipient as the webhook does for a hard bounce, dated at the bounce and linked to its delivery (10 after a reset).

Tests: test_demo_reset full run reads it through the consent logic: the unsubscriber is out of the Familie & Kinder audience and the send-time stack stops them at the consent stage; a suppressed reader is stopped at the suppression stage even for a transactional send; an opted-out and a suppressed reader are in no audience and are counted Not agreed in a group they match; some group's arithmetic has not_agreed > 0. 17 passed. Mutations: the opt-ins back at the reset's clock fails (the unsubscriber is in the audience again); no suppression call fails.

AC #5, figures on a scratch reset (old seed -> new): Winterstart 162/80/38 -> 160/78/38; Einstieg Skitouren 162/72/23 -> 159/72/22; Herbstauftakt 177/82/49 -> 175/81/50; Hüttensaison-Finale 177/84/42 -> 173/83/40; Familienherbst 123/58/25 -> 120/56/25, 1 unsubscribe (sent/opens/clicks as the reset prints them). Familienherbst after the change: 120 sent, 118 delivered, 2 bounced, 25 clicks, 17 unique clickers, 360 picks for 120 readers, 15 distinct content; readers #32, #127, #330 still in it. Groups now: Wintersport 165 matched − 9 not agreed = 156; Wandern 177 − 6 = 171; Familie & Kinder 125 − 8 = 117. The trailer brief and storyboard quote 123 readers, 369 picks, Delivered 122, Bounced 1, 'Send to 123' and '123 of 123'; and say the demo has no exclusions and the unsubscriber stays reachable (TRAILER-BRIEF 119, 201, 266; STORYBOARD 26-33, 126, 133, 147). Those are now stale for any reset after this commit; the trailer captures were made from the trailer_capture copy, which this does not touch. Not edited from here, as the task says; reported to the user.

Not covered, left as the notes raised them: item 3 (the German family segment has no language rule, so English readers get the German send) and item 4 (the 'Unsubscribes made before 12.10.2026 are not counted' footnote on every demo campaign).

Incident during the AC #5 check, repaired: running the reset on a scratch database deleted the live demo's image files, because remove_image_files removes storage/assets/<brand key>/ and the scratch database had the same brand keys as the dev one, in the same store. All 80 files were restored byte for byte from scripts/demo/images (matched by label and size, written under each asset row's token; the dev database was only read) and /media/<token> serves them again locally and through ngrok.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
The demo's unsubscriber is no longer reachable: the seed dates every consent event before the first edition instead of at the reset's clock, so the back-dated unsubscribe is the latest event. The demo now also has readers who opted out after joining (20) and readers suppressed by a bounce the way the provider webhook does it (about 10), visible on the audience page as Not agreed and absent from every later send. AC #2 was reworded with the user, because an audience-group send drops such readers at resolution rather than marking them Excluded (ADR-195, ADR-176 point 4). test_demo_reset asserts it through the consent logic and fails on both regressions. Every demo figure moves a little (Familienherbst 123 -> 120); the trailer docs quote the old ones and were not edited.
<!-- SECTION:FINAL_SUMMARY:END -->
