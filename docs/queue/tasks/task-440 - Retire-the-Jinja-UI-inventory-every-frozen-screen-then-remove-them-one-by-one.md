---
id: TASK-440
title: >-
  Retire the Jinja UI: inventory every frozen screen, then remove them one by
  one
status: To Do
assignee: []
created_date: '2026-12-25T16:39:38Z'
updated_date: '2026-12-25T16:42:20Z'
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
- [ ] #1 A table lists every route in backend/tests/test_jinja_freeze.py with its React equivalent, or says there is none
- [ ] #2 Each route without an equivalent has a decision: build it, or a note that says what is to be built in its place
- [ ] #3 Every covered screen is removed and the freeze list is shorter by it
- [ ] #4 When the last screen is gone, the Jinja router, its templates and the freeze test are gone too
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
ADR-210: the access-control switch lives only on the old users page on purpose (ADR-150), so the inventory has to place it. The docstring of test_jinja_freeze.py says no ADR records the retirement, which is out of date since 2026-12-25.
<!-- SECTION:NOTES:END -->
