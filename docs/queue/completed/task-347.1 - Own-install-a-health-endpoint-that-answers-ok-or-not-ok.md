---
id: TASK-347.1
title: 'Own install: a health endpoint that answers ok or not ok'
status: Done
assignee:
  - '@claude'
created_date: '2026-12-13 12:32'
updated_date: '2026-12-13 12:49'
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

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-13: GET /health on app in backend/main.py, include_in_schema=False; SELECT 1 through the engine; {status: ok} or 503 {status: unavailable}; nothing else. Found while building: the attach_current_user middleware opens a session and runs several queries on every request, so with the database down it failed before the route ran (a crash, not 503). The middleware now passes /health straight through; the final-design pass's note is corrected. /health added to NOT_PROXIED in tests/test_dev_proxy.py. Tests (tests/test_health.py): up, down when the connection is refused, down when it connects but the query fails, no session or cookie needed, absent from openapi.json. Mutation checks: middleware skip removed, no SELECT 1, no database touched, in the schema, extra fields, down answering 200: all caught. Backend 2261 passed, ruff clean, frontend 462 passed. Live: curl on the running app gave 200 {status: ok}, no set-cookie, not in /openapi.json.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
GET /health answers {status: ok} while the app and its database work and 503 {status: unavailable} otherwise, says nothing more, needs no session and is not in the API description. The session middleware lets it pass, so a database outage reads as down rather than as a crash.
<!-- SECTION:FINAL_SUMMARY:END -->
