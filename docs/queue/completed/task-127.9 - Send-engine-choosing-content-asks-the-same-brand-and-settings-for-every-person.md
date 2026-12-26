---
id: TASK-127.9
title: >-
  Send engine: choosing content asks the same brand and settings for every
  person
status: Done
assignee: []
created_date: '2026-12-26 18:04'
updated_date: '2026-12-26 18:33'
labels:
  - backend
dependencies:
  - TASK-127.1
parent_task_id: TASK-127
type: chore
ordinal: 200517
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Left over from task-127.1, which said it would go into task-127.8; it is a change of its own, in other files. With a personalised slot, about seven of the 17 remaining statements per person ask for what is the same for everyone in the group: the slot's channel (decision/service.py), the campaign's brand three times (strategies/base.py sending_brand_id twice, expressions/substitute.py message_language), the brand profile (brand_profiles/service.py profile_of_variant), the half-lives (insight/signals.py) and the module types (strategies/base.py candidate_query). The candidates themselves are also read again for every person, though only the person's signals differ. Look all of it up once per group of people, the way shared rankings already are.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Statements per person with a personalised slot are measured before and after and are clearly fewer
- [x] #2 Consent and the person's own signals are still read for each person
- [x] #3 Content withdrawn during a send still drops out at the next group
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Final-design pass 2026-12-26. Emulated on a scratch database first (demo data, 400 people, mock provider without delay, three rounds): one personalised slot 11.8 to 12.5 ms per person down to 5.3 to 5.8, one shared slot with three picks 9.3 to 10.1 down to 5.5 to 5.7, no slot 2.0 to 2.5 down to 1.5. Statements 27 to 15, 31 to 16, 6 to 3.
1. New small helper (app/group_lookups.py): remembered(db, key, load). Inside a send it keeps an answer until the next group of people; anywhere else it always asks. Held on the send's own database session, so no other request can see it. The signature of a strategy does not change, so a company's own strategy works as it is.
2. app/decision/strategies/base.py and recipient_top_score.py: the sending brand and the list of candidates once per group. The ranking against the person's own interests stays per person, and so does the random order of ties.
3. app/decision/service.py: the slot and its channel once per group. The person and their consent are still read each time.
4. app/insight/signals.py: the half-lives setting once per group; the person's signals each time.
5. app/content/service.py (or its caller) and app/rendering/service.py: the latest version of a record and its content with image addresses once per group.
6. app/campaigns/service.py create_decision_resolution: the checks that slot, content and version exist once per group; the person's each time.
7. app/delivery/service.py: the addresses of a group read in one query instead of one by one; the picks read after the decision are handed to the render instead of read again; the helper is switched on per group and always off at the end, also after a failure.
Changes in behaviour: content withdrawn during a send can still reach up to 100 more people in a PERSONALISED slot too (so far only in a shared one, task-127.1). A changed setting, image or address counts from the next group.
Not touched: consent per person, the fresh status read per person, the commits, what is recorded.
Governing: ADR-083, ADR-084, ADR-085 (reasons), ADR-163 point 8, ADR-183, ADR-132 (signals). No Decision changes.
Tests first: statements per person; consent withdrawn inside a group still stops that person; own signals per person; withdrawn content gone at the next group; the same picks and reasons as without the helper; nothing remembered outside a send, after one, or after a failed one; two sessions never share.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-26, profiled after task-127.8: this is now where the time is. With a personalised slot execute_decision_slot takes 7.5 of 11 ms per person. With a shared slot showing three picks a person costs about 25 statements: for each of the three picks the content version, the record's brand and the image are read again for the render (rendering/service.py resolve_renderable_content, frame.py _picks_for_slot), and the set of picks is read three times. The content of a version is frozen, so it can be looked up once per group as well.

Built 2026-12-26: app/group_lookups.py and its use where content is chosen and loaded.

Per person on a scratch database with the demo (450 people, mock provider without delay, old and new alternating, three rounds):
| | before | after |
|---|---|---|
| one personalised slot | 11.2 to 11.7 ms, 27 statements | 4.3 to 4.8 ms, 12 statements |
| one shared slot, three picks | 8.6 to 9.3 ms, 31 statements | 4.6 to 5.0 ms, 13 statements |
| no slot | 1.8 to 2.5 ms, 6 statements | 1.7 to 1.8 ms, 4 statements |

Different from the plan:
- Whether a picked record still exists is asked for every person after all. Content nobody was ever shown can be deleted for good while a send still has it as a candidate. Then that one person goes without the slot and the send looks everything up again (create_decision_resolution calls begin_group).
- The first version of the grouped address query saved nothing: asking a forgotten record for its id reloads it. A deliberate break showed it; the ids are now noted beforehand.

540 random deliveries, sent by the old and the new code, rebuilt to their stored hash. 15 deliberate breaks, all caught, three of them only after stricter tests; one more was dropped because it changes nothing. Full backend suite green in six parts after the last change, ruff clean.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
What is the same for everyone in a group of 100 people (brand, candidates, settings, content of the picks) is asked once per group; consent, status and interests per person as before. 1.8 to 2.6 times faster per person with a slot.
<!-- SECTION:FINAL_SUMMARY:END -->
