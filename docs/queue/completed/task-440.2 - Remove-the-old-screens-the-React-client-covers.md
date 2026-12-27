---
id: TASK-440.2
title: Remove the old screens the React client covers
status: Done
assignee:
  - '@claude'
created_date: '2026-12-27 17:05'
updated_date: '2026-12-27 17:27'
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
- [x] #1 Each removed screen's routes leave the freeze list in the same commit
- [x] #2 The rules its tests held are held by tests of the JSON API or the service
- [x] #3 Expired approvals are closed by the scheduler
- [x] #4 No code links to a removed page
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-27: the user released the dashboard and adding by criteria, and the tables of single signals and decisions: nothing named in the description as kept has to stay. Screens that still wait for a part of 440.3 (approvals, deliveries, audiences, recipients, the campaign page) go with that part; the users page waits for 440.4.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Removed: dashboard, settings, integrations, test mail, content, categories, graph and decision slots, with their templates and permission entries; / leads to the React client. Each rule the old tests held was checked against a test of the JSON API first; where only the form tested a signed-in person as actor, that test moved to the API. Links from the kept pages, the approval previews and the review address lead to the React client, held by tests. The own install's scheduler calls process-expired once per round; its key needs view beside sends.execute, and a failure there does not stop the uptime ping. Verified: full suite in six parts and in one database, client tests, seven deliberate breaks caught, seen in the app.
<!-- SECTION:FINAL_SUMMARY:END -->
