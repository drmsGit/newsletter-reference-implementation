---
id: TASK-409
title: 'Double opt-in: build the signup entry point task-324 decides'
status: To Do
assignee: []
created_date: '2026-12-01T14:10:00Z'
labels:
  - backend
milestone: m-2
dependencies:
  - TASK-324
documentation:
  - docs/business/ROADMAP-2027.md
type: feature
ordinal: 202200
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Roadmap 2027 (docs/business/ROADMAP-2027.md), tier A, opened 2026-12-01. task-324 decides where a signup comes from (a public endpoint, the CRM, or both); this task builds what it decides. The own website needs it before it can collect a single subscriber, and the pilot client will ask how signups reach the platform next to their CDP. ADR-169 point 1 already fixes the shape (a signed link, a confirmation page, a consent write) and ADR-191's mechanics carry over (per-message token, POST-only confirm, recipient-facing text in one place). If task-324 decides the CRM does double opt-in itself, this task shrinks to a how-to and is closed with that note.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A signup creates a pending recipient who receives nothing but the confirmation mail
- [ ] #2 Confirming writes opted_in with source double_opt_in and is visible in the consent history and audit log
- [ ] #3 A stale confirmation link expires, and confirming twice is harmless
- [ ] #4 Tests cover pending, confirmed, expired and repeated confirmation
<!-- AC:END -->
