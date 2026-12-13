---
id: TASK-347.2
title: 'Own install: a setting switches the first-start demo records off'
status: Done
assignee:
  - '@claude'
created_date: '2026-12-13 12:32'
updated_date: '2026-12-13 12:53'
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

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-13: seed_demo_content_on_start in backend/app/content/service.py reads SEED_DEMO_CONTENT; 0/false/no/off skip the two demo records and log 'SEED_DEMO_CONTENT is off'; unset or 1/true/yes/on seed as before, quietly; any other value seeds and warns, so a typo leaves a trace. backend/main.py calls it in place of create_demo_content_if_empty. docs/reference-deployment.md's settings table gains SEED_DEMO_CONTENT and ASSETS_DIR. Tests: tests/test_demo_seed_setting.py (14). Mutation checks: off still seeding, unset counted as off, off silent, typo not warned, main seeding directly: all caught. Backend 2275 passed, ruff clean. Not checked live: it acts only on an empty database at first start; task-347.5's stack is where it first runs that way.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
SEED_DEMO_CONTENT=off makes a first start against an empty database skip the two demo content records and say so in the log; unset keeps today's behaviour, an unrecognised value keeps it and warns. The deployment page lists it, and ASSETS_DIR.
<!-- SECTION:FINAL_SUMMARY:END -->
