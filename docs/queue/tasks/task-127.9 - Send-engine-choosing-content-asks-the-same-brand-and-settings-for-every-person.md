---
id: TASK-127.9
title: >-
  Send engine: choosing content asks the same brand and settings for every
  person
status: To Do
assignee: []
created_date: '2026-12-26 18:04'
updated_date: '2026-12-26 18:11'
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
- [ ] #1 Statements per person with a personalised slot are measured before and after and are clearly fewer
- [ ] #2 Consent and the person's own signals are still read for each person
- [ ] #3 Content withdrawn during a send still drops out at the next group
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-26, profiled after task-127.8: this is now where the time is. With a personalised slot execute_decision_slot takes 7.5 of 11 ms per person. With a shared slot showing three picks a person costs about 25 statements: for each of the three picks the content version, the record's brand and the image are read again for the render (rendering/service.py resolve_renderable_content, frame.py _picks_for_slot), and the set of picks is read three times. The content of a version is frozen, so it can be looked up once per group as well.
<!-- SECTION:NOTES:END -->
