---
id: TASK-419
title: >-
  Starter package v1.0: release tag, changelog, upgrade notes, and a page of
  what is in and out
status: To Do
assignee: []
created_date: '2026-12-01T14:10:04Z'
updated_date: '2026-12-02T15:48:49Z'
labels:
  - docs
  - backend
milestone: m-3
dependencies: []
documentation:
  - docs/business/ROADMAP-2027.md
type: chore
ordinal: 203300
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Roadmap 2027, tier A, opened 2026-12-01. The pilot client hosts the platform themselves (decision 2026-12-01, point 2), so they install a version, not a branch, and need to know how to move to the next one. Nothing today marks a version, records what changed, or says how to upgrade a database. The page of what is in and out answers the question every implementation meeting starts with, and draws on ROADMAP-2027.md's tiers.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A v1.0 tag exists and installs cleanly with the reference deployment
- [ ] #2 A changelog and upgrade notes exist, including how migrations run
- [ ] #3 A page lists what the starter package contains and what is left to an implementation project
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-02: v1.0 also ships the intake document (task-420), the AI setup session's instructions (task-421) and ADR-201's list of seams.
<!-- SECTION:NOTES:END -->
