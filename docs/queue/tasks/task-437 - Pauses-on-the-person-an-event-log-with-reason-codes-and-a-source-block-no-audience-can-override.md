---
id: TASK-437
title: >-
  Pauses on the person: an event log with reason codes, and a source block no
  audience can override
status: To Do
assignee: []
created_date: '2026-12-25T16:39:36Z'
updated_date: '2026-12-26 12:15'
labels:
  - backend
  - frontend
milestone: m-2
dependencies: []
documentation:
  - ADR-208
type: feature
ordinal: 202270
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Decided 2026-12-25 (ADR-208, from task-135 and task-231). Today nothing records why a person gets no mail except consent and provider events, and stage 3 of the ADR-163 exclusion stack reads only provider-sourced suppression (ADR-195). The pilot client is a regulated sender whose CRM marks blocked accounts, and that flag has no home here (task-294, note of 2026-11-30).

It also carries two decisions of 2026-10-09: "stop everything from this company" is stored company-wide, so a later CRM sync or import cannot grant again (today `backend/app/subscriptions/service.py` writes one opt-out per existing brand and channel); and one person can be opted out in an emergency from the recipient page, as one audited act.

A final-design pass comes first. ADR-208 lists what is not decided, such as how a soft pause is overridden for one send. The codes go to legal review before real data is used. task-246 uses the same code list.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A pause and its release are events with a code from the fixed list, who did it and an optional end date, and the newest one counts
- [ ] #2 A paused person is left out of a marketing send, and the recorded exclusion reason names the code
- [ ] #3 A pause with a name and no end date holds until it is released, and the recipient page shows it
- [ ] #4 A source block keeps the person out of every campaign, and no audience setting can bring them back
- [ ] #5 After a company-wide refusal, a grant from a CRM sync or import does not take effect, and a fresh opt-in by the person does
- [ ] #6 One person can be opted out from the recipient page as one audited act
- [ ] #7 Ending one pause leaves every other pause of that person in place
- [ ] #8 Only the source or someone allowed to act for it can lift a source block
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-26: the user confirmed that each pause ends on its own (ADR-208, addendum of that day). Erasure removes the whole pause log, legal blocks included; nothing is kept to recognise the person later (ADR-154, addendum 2026-12-26).

2026-12-26 (doc-47): for push, a fresh opt-in is one whose click is later than the refusal (ADR-205 and ADR-208, addenda of that day). task-447 builds that test for the ordinary unsubscribe; criterion 5 here applies the same test to the company-wide refusal. A repeated request or a key refresh is not a fresh opt-in.

2026-12-26, still to decide with the user: how far a fresh push opt-in reaches after "stop everything". doc-47 proposes only the brand, channel and purpose chosen. Also whether an automatic double opt-in confirmation counts as fresh: ADR-203 point 6 admits that some mail scanners run scripts and can confirm by themselves.
<!-- SECTION:NOTES:END -->
