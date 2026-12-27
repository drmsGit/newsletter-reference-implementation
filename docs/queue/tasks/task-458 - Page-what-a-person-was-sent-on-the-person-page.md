---
id: TASK-458
title: Page what a person was sent on the person page
status: To Do
assignee: []
created_date: '2026-12-27 18:20'
labels:
  - frontend
  - backend
dependencies: []
type: feature
ordinal: 201660
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Asked by the user 2026-12-27. The person page's 'What they were sent' shows the newest 20 mails and does not say that older ones exist (recipient_activity in backend/app/recipients/service.py, limit 20). Someone mailed weekly is cut off after about five months, so 'why did this person get this' has no answer for an older mail. The list should page like the others (ADR-185), with each mail's audience, choices and events loaded for the page shown only, and scoped to the working brand as today. The mails are part of GET /recipients/{id}/activity now, together with the decisions, which have the same limit of 20; whether the mails get an address of their own is for the final-design pass.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Every mail this brand sent the person can be reached from the person page
- [ ] #2 The page says how many there are
- [ ] #3 Loading a page does not take more queries when the person has more mails
<!-- AC:END -->
