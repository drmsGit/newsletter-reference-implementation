---
id: TASK-440.3
title: Build the small things worth keeping from the old screens
status: To Do
assignee: []
created_date: '2026-12-27 17:05'
updated_date: '2026-12-27 17:27'
labels:
  - frontend
  - backend
dependencies: []
parent_task_id: TASK-440
type: feature
ordinal: 201630
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Third step of task-440, approved by the user 2026-12-27. Approvals: a link to the campaign or send before deciding, and who asked. A planned send: see the exact email that will go out. Subject suggestions: earlier ones too. Audiences: people per group, and matches per rule. The person page: address, language, status, and what they opened and clicked. Sign-in: back to the page that was asked for. Each old screen goes once its part is built.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Every item is in the React client with a test
- [ ] #2 The old screens they came from are removed
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-27, agreed with the user: the person page answers why did this person get this in one place. Beside the audiences and decisions it already shows: per mail what they opened and clicked, and which interest that raised, in plain words. It replaces the old tables of single signals and decisions; developers keep the API.

2026-12-27: with each part, its old screen goes: campaigns, planning and sending, deliveries, audiences (adding by criteria included), recipients, approvals. Duplicating a campaign waits for task-408.
<!-- SECTION:NOTES:END -->
