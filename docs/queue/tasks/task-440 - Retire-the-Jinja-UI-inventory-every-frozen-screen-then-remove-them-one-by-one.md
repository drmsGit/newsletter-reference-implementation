---
id: TASK-440
title: >-
  Retire the Jinja UI: inventory every frozen screen, then remove them one by
  one
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-25T16:39:38Z'
updated_date: '2026-12-27 17:20'
labels:
  - backend
  - frontend
milestone: m-1
dependencies: []
documentation:
  - docs/architecture/ADR/ADR-210 — The Jinja UI Is Retired Screen by Screen.md
  - docs/react-migration-inventory.md
type: chore
ordinal: 201600
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Decided 2026-12-25 (ADR-210, from task-312). A package someone else runs should have one UI, and every rule held in both can drift: task-312 names two places where they already differ. The inventory comes first, because nobody knows today which `/ui` routes have no React equivalent. Known candidates: sign-in, users and roles under `/ui`. Removals become subtasks once the inventory shows how many there are.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 A table lists every route in backend/tests/test_jinja_freeze.py with its React equivalent, or says there is none
- [ ] #2 Each route without an equivalent has a decision: build it, or a note that says what is to be built in its place
- [ ] #3 Every covered screen is removed and the freeze list is shorter by it
- [ ] #4 When the last screen is gone, the Jinja router, its templates and the freeze test are gone too
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
ADR-210: the access-control switch lives only on the old users page on purpose (ADR-150), so the inventory has to place it. The docstring of test_jinja_freeze.py says no ADR records the retirement, which is out of date since 2026-12-25.

2026-12-27: the inventory is in docs/react-migration-inventory.md, section Checked again 2026-12-27. The code was read, not tried in a browser. Proposed to the user, waiting for the yes:
A. Fix in the new client first: switching brand leaves a dead record open; an email without a subject goes out under the internal name of the send, without a warning; the audience choice stops at 50; an expired key is listed as live; a prompt saved without its content placeholder runs without the content.
B. Build small: a link to the record and who asked, on an approval; the frozen mail of a planned send; earlier subject suggestions; matches per rule and people per group; address, language, status, opens and clicks on the person page; back to the asked page after sign-in.
C. task-408 before the duplicate page goes.
D. Drop: dashboard counts, test mail without a campaign (API stays), the two run-now buttons (process-expired joins the scheduler), content delete, adding by criteria, raw JSON fields, hand-made snapshots, single signal and decision tables, the brand's list of AI runs.
E. The access-control switch becomes a command on the server. This needs an ADR-150 addendum, because point 5 of its addendum keeps it on the old page.
Order: A, the screens without gaps, B with its screens, C, then sign-in and the redirects last, when / leads to the new client.

2026-12-27, the user's answer: A and B yes, C yes, E yes with the command written down so that a person can use it without an AI. From D, two things are NOT deleted yet: the dashboard numbers (task-455: companies without an analytics platform want a first glance, not for the first stage) and adding people by criteria (task-456: companies without a CRM or CDP build segments by hand; perhaps only a guide). What replaces the tables of single signals and decisions is still to be discussed with the user. The steps are 440.1 to 440.5; the two kept pages hold up only the last one.

2026-12-27, later the same day: the user looked at the campaign Results and the audience rules in the React client and decided both are sufficient, so the old dashboard and the old page for adding by criteria go too. The tables of single signals and decisions are replaced by one view on the person page (440.3): what they got, what they opened and clicked, and which interest that raised.
<!-- SECTION:NOTES:END -->
