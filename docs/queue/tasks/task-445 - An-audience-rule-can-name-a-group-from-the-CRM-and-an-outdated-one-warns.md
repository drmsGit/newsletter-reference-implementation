---
id: TASK-445
title: 'An audience rule can name a group from the CRM, and an outdated one warns'
status: To Do
assignee: []
created_date: '2026-12-26 12:08'
labels:
  - backend
  - frontend
  - nice-2027
dependencies: []
type: feature
ordinal: 221940
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Decided with the user on 2026-12-26 (task-294; [[ADR-212 — Related Data Stays in the CRM Unless It Is Declared, Carried or Pulled]] points 7 and 8).

**Today.** A CRM can put people into an audience, but they are only added to those its rules find: `final_ids = (include_ids | pins) - exclude_ids` (`_resolve`, `backend/app/audience/service.py`). So "in the CRM's group and interested in beach" and "everyone except those who already bought" cannot be written. The CRM cannot do the first one itself, because interests exist only in the platform. A group also records neither that it comes from the CRM nor when it was last confirmed as current (`AudienceGroupDB`, `backend/app/audience/db_models.py`).

**Wanted.** A rule field "is in this group", beside language and interests, for including and for leaving out. The audience and send screens say when a CRM group was last updated and warn once it is older than the company allows. **A warning never stops a send**, also when the group leaves people out and when nobody is watching; an unattended send puts the warning on the monitoring page.

**For the final-design pass:** which groups a rule may name (a group made of rules could refer back to the first one); how a CRM confirms a group as current when nobody was added or removed; the default age. Belongs with task-443, which lets the CRM name people by its own ids.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A rule can require or exclude membership of a CRM group, combined with other fields of the same rule
- [ ] #2 The audience and send screens show when a CRM group was last confirmed, and warn when it is too old
- [ ] #3 An outdated group never stops a send; an unattended send reports the warning in monitoring
<!-- AC:END -->
