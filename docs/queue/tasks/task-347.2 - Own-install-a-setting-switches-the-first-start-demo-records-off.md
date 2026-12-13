---
id: TASK-347.2
title: 'Own install: a setting switches the first-start demo records off'
status: To Do
assignee: []
created_date: '2026-12-13 12:32'
labels:
  - backend
dependencies: []
parent_task_id: TASK-347
type: feature
ordinal: 200620
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Part of task-347, decision 3 of [[Own Install - final design pass]]. create_demo_content_if_empty (backend/app/content/service.py:547, called at backend/main.py:336) seeds two demo content records into any empty database at first start. Gate it on SEED_DEMO_CONTENT: unset keeps today's behaviour (on), so development and the tests do not change; a false value (0, false, no, off) skips it and the startup log says so by name. Add the setting, and ASSETS_DIR which is missing, to the environment table in docs/reference-deployment.md. Tests: unset seeds, off does not, the log line names the setting.
<!-- SECTION:DESCRIPTION:END -->
