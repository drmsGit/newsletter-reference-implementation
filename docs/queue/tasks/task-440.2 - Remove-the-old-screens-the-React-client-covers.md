---
id: TASK-440.2
title: Remove the old screens the React client covers
status: To Do
assignee: []
created_date: '2026-12-27 17:05'
labels:
  - frontend
  - backend
dependencies: []
parent_task_id: TASK-440
type: chore
ordinal: 201620
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Second step of task-440: the screens with no gap, or only gaps the user dropped on 2026-12-27: single test mails (the API stays), the run-now buttons, raw data fields, hand-made snapshots, the list of all AI runs, and content delete (task-439 covers its API). NOT the dashboard and NOT adding people by criteria: the user keeps both until something replaces them. NOT the tables of single signals and decisions before their replacement is agreed with the user. The links into old pages (send_fire.py, ai_subject_apply.py, the review address in main.py) must lead to the new client. The scheduler of the own install also calls process-expired, which nothing calls today.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Each removed screen's routes leave the freeze list in the same commit
- [ ] #2 The rules its tests held are held by tests of the JSON API or the service
- [ ] #3 Expired approvals are closed by the scheduler
- [ ] #4 No code links to a removed page
<!-- AC:END -->
