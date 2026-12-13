---
id: TASK-347.1
title: 'Own install: a health endpoint that answers ok or not ok'
status: To Do
assignee: []
created_date: '2026-12-13 12:32'
labels:
  - backend
dependencies: []
parent_task_id: TASK-347
type: feature
ordinal: 200610
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Part of task-347, placed by [[Own Install - final design pass]] (where each part lands). The app has no health route and no SELECT 1 helper (checked 2026-12-13). Add GET /health on app itself in backend/main.py, beside the unsubscribe and media includes (around main.py:854-930), outside every router that carries enforce_policy or _api, with include_in_schema=False so the OpenAPI contract and frontend/src/api/schema.d.ts stay unchanged. It runs SELECT 1 through the existing engine and answers {status: ok} or 503, nothing else: no version, no settings, no counts (it is reachable without a session). backend/tests/test_dev_proxy.py:34-36 lists every top-level backend prefix: add /health to its NOT_PROXIED list or to API_PREFIXES in frontend/vite.config.ts. Tests: ok with a working database, 503 with a broken one, reachable without a session, absent from the OpenAPI document. Every request already passes the attach_current_user middleware (main.py:408-462), which opens a session; acceptable for a check every minute.
<!-- SECTION:DESCRIPTION:END -->
