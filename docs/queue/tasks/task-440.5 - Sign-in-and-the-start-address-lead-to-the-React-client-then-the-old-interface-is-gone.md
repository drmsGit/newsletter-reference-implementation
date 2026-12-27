---
id: TASK-440.5
title: >-
  Sign-in and the start address lead to the React client, then the old interface
  is gone
status: To Do
assignee: []
created_date: '2026-12-27 17:05'
updated_date: '2026-12-27 17:27'
labels:
  - frontend
  - backend
dependencies: []
parent_task_id: TASK-440
type: chore
ordinal: 201650
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Last step of task-440: the redirect to /ui/login, the old sign-in, the forbidden page, the router, its templates and the freeze test. Waits for the dashboard and for adding by criteria to be replaced or given up by the user, and for task-408 (duplicating a campaign).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 / opens the React client
- [ ] #2 app/frontend and its templates are gone
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-27: / already leads to the React client. The dashboard and adding by criteria no longer hold this up (released by the user); what does is 440.3, 440.4 and task-408.
<!-- SECTION:NOTES:END -->
