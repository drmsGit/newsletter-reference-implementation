---
id: TASK-438
title: A daily clean-up removes old sends, opens, clicks and login-failure records
status: To Do
assignee: []
created_date: '2026-12-25T16:39:37Z'
updated_date: '2026-12-26T08:51:05Z'
labels:
  - backend
milestone: m-2
dependencies: []
documentation:
  - ADR-209
type: feature
ordinal: 202280
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Decided 2026-12-25 (ADR-209, from task-136). Nothing is pruned today except login rate-limit counters, so records about people grow for ever; `integration_auth_failures` was deferred to this decision by task-33. The default is 24 months per kind of data, a suggestion that still goes to legal review.

Watch the unsubscribe links: a token is resolved through its delivery execution, send and brand (ADR-191, addendum 2026-10-09), so deleting an execution breaks the link in an email already sent. How long the lookup must outlive the record is not decided; the final-design pass has to put it to the user.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Each kind of record has its own period, 24 months unless the installation changes it
- [ ] #2 A daily run removes what is older than its period and records how much it removed
- [ ] #3 The unsubscribe link of an email whose delivery record was cleaned up still works
- [ ] #4 Consent proof kept under ADR-154 point 6 is not touched
- [ ] #5 Before sends are removed their totals (sent, delivered, clicks, unique clickers) are saved per variant and campaign, in the same step
- [ ] #6 The Results section shows the saved totals of a cleaned-up campaign and says that they are saved totals
- [ ] #7 The unsubscribe record holds only token, person, brand and channel, lasts as long as the person, and an installation can shorten it
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-26: this settles the length the description leaves open. The unsubscribe record is kept as long as the person is in the system, unless the company sets a shorter period. Totals are saved first, without clicks per link (ADR-209, ADR-191 and ADR-196, addenda of that day).
<!-- SECTION:NOTES:END -->
