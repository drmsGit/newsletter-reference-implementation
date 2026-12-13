---
id: TASK-347.3
title: 'Own install: the app image, its start script and the .dockerignore'
status: To Do
assignee: []
created_date: '2026-12-13 12:32'
labels:
  - backend
dependencies:
  - TASK-347.1
parent_task_id: TASK-347
type: feature
ordinal: 200630
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Part of task-347, placed by [[Own Install - final design pass]]. docker/app/Dockerfile, two stages: Node 24 runs npm ci and npm run build (the build reads ../product.json); Python 3.14 Debian-slim installs backend/requirements.txt with --require-hashes, copies backend/ (no venv, tests, __pycache__), storage/, product.json and frontend/dist, keeping the repository layout under /app because the app finds files relative to its source (main.py:888-890, app/product.py:13, app/schema_migrations.py:31), runs as a non-root user with working directory /app/backend (templates are found as app/templates relative to it, main.py:305), and starts one uvicorn main:app. docker/app/entrypoint.sh exports each file in /run/secrets as a variable of the same name, never overwriting one already set, logs each name loaded and never a value (ADR-152 points 1 and 5), then starts uvicorn. A root .dockerignore keeps out backend/.env (main.py:46,95 would read it), backend/venv, node_modules, .git and docs. Guard tests: the .dockerignore excludes backend/.env; the entrypoint never echoes a value. Built and started locally against the dev database for one health check.
<!-- SECTION:DESCRIPTION:END -->
