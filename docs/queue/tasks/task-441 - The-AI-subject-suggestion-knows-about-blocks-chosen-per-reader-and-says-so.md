---
id: TASK-441
title: The AI subject suggestion knows about blocks chosen per reader, and says so
status: To Do
assignee: []
created_date: '2026-12-25T16:39:39Z'
labels:
  - backend
  - frontend
  - nice-2027
dependencies: []
documentation:
  - docs/architecture/ADR/ADR-141 — In-App Assistive AI Actions.md
type: feature
ordinal: 223300
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Decided 2026-12-25 (ADR-141 addendum, from task-125). `gather_inputs` in `backend/app/ai/tasks/subject_preheader.py` reads only the content records bound to modules. For an email with decision slots it leaves them out without telling anyone, and an email made only of slots is refused as having no content. One subject per reader was considered and refused: nobody could review them, and the cost grows with the audience.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The names of the slots' categories reach the model with the fixed content
- [ ] #2 The screen says that some blocks differ per reader when the variant has slots
- [ ] #3 A variant with only decision slots gets suggestions instead of the no-content refusal
- [ ] #4 The suggestion still returns three options and a person picks one
<!-- AC:END -->
