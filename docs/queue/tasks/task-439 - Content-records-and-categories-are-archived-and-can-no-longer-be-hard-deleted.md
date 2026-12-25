---
id: TASK-439
title: Content records and categories are archived, and can no longer be hard-deleted
status: To Do
assignee: []
created_date: '2026-12-25T16:39:37Z'
updated_date: '2026-12-25T16:42:19Z'
labels:
  - backend
  - frontend
  - nice-2027
dependencies: []
documentation:
  - docs/architecture/ADR/ADR-209 — Catalogue Items Are Archived
  - and Person-Related Records Are Pruned on a Schedule.md
type: feature
ordinal: 223100
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Decided 2026-12-25 (ADR-209, from task-117). Delete means: no longer selectable, still resolvable. Two paths break that today: `delete_content_record` and `delete_category` in `backend/app/content/service.py` delete the row, and with `force` also its assignments and versions. An interest profile built on a deleted category can no longer be read.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 No route or screen hard-deletes a content record or a category
- [ ] #2 An archived item is not offered for new use, and existing emails, sends and interest profiles that refer to it still resolve
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Not decided: whether an archived item can be brought back (ADR-209, Notes). To ask in the final-design pass.
<!-- SECTION:NOTES:END -->
