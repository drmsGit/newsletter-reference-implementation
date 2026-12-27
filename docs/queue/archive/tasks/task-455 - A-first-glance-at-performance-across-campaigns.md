---
id: TASK-455
title: A first glance at performance across campaigns
status: To Do
assignee: []
created_date: '2026-12-27 17:05'
updated_date: '2026-12-27 17:20'
labels:
  - frontend
  - backend
  - needs-adr
  - after-golive
dependencies: []
type: feature
ordinal: 404200
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Asked for by the user on 2026-12-27, not for the first stage. In the long run companies use an analytics platform of their own, but many will want at least a first glance. What exists: each campaign page has a small set of figures (ADR-196: recipients, sent, delivered, failed, excluded, bounced, complaints, clicks, click rate, unsubscribes). What does not: any view across campaigns, which ADR-196 point 1 left to the adopter's tool. To decide: which few of those figures, over which campaigns or period, and where. The manager interview rejected a dashboard as the landing screen, so approvals stay the start page. The old dashboard counts records, not performance, and stays until this is decided.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Which figures, and where, is decided with the user and recorded
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-27: dropped by the user after seeing the Results section of a campaign: what the platform has is sufficient.
<!-- SECTION:NOTES:END -->
