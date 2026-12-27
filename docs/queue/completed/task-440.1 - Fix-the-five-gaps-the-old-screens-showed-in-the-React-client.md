---
id: TASK-440.1
title: Fix the five gaps the old screens showed in the React client
status: Done
assignee:
  - '@claude'
created_date: '2026-12-27 17:05'
updated_date: '2026-12-27 17:05'
labels:
  - frontend
  - backend
dependencies: []
parent_task_id: TASK-440
type: bug
ordinal: 201610
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Found with the inventory of task-440 (docs/react-migration-inventory.md, 2026-12-27) and approved by the user the same day: an email without a subject is planned without a warning; switching brand leaves a row of the old brand open; the audience choice of a send stops at 50; an expired key is listed as live; a prompt can be published without its content placeholder.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Each of the five has a test that fails without its fix
- [x] #2 Each was seen working in the app
<!-- AC:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
A missing subject is warned about on the send page and to the approver; a brand switch shows the list instead of a row of the old brand; the audience choice can be searched once there are more than fit; expired keys have a list of their own; a prompt that lost a needed placeholder is refused by name, for all four AI tasks. Verified: full suite in six parts and in one database, client tests, all eleven deliberate breaks caught, and each fix seen in the app on a throwaway copy of the database.
<!-- SECTION:FINAL_SUMMARY:END -->
