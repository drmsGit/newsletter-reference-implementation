---
id: TASK-347.3
title: 'Own install: the app image, its start script and the .dockerignore'
status: Done
assignee:
  - '@claude'
created_date: '2026-12-13 12:32'
updated_date: '2026-12-13 13:01'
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

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-13: built. .dockerignore is an allow-list (backend, frontend, storage, product.json, docker/app/entrypoint.sh) with .env files, venv, node_modules, caches, frontend/dist, backend/tests and the data folders storage/assets and storage/snapshots taken out again; the first build failed because the allow-list left out the start script, now named. docker/app/Dockerfile: node:24-slim builds the client, python:3.14-slim runs the app, both pinned by digest; pip --require-hashes; repository layout under /app; user app (uid 10001); WORKDIR /app/backend; ASSETS_DIR=/data/assets; HEALTHCHECK on /health every 60s; one uvicorn process. docker/app/entrypoint.sh: SECRETS_DIR (default /run/secrets) files become variables, a value already set is kept, invalid names and empty files are ignored, names logged and never values. Tests: backend/tests/test_docker_image.py (17); seven mutations of the start script and ignore list all caught. Local check (arm64): image 355 MB; inside it no .env, venv, tests or uploaded images; started against a scratch database app_image_check with DATABASE_URL as a secret file and SEED_DEMO_CONTENT=off: /health 200 ok, /manager 200, /ui/login 200, Docker health healthy, log showed 'secrets: loaded DATABASE_URL' and 'SEED_DEMO_CONTENT is off', no password in the log, 0 content rows; container, scratch database and secret file removed afterwards. Backend 2292 passed, ruff clean. Not checked: the x86 build (CI, task-347.4).
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
The app image builds from docker/app/Dockerfile: client built with Node 24, app on Python 3.14-slim, non-root, repository layout kept, health check built in. Its start script turns Compose secret files into variables and logs names only; .dockerignore is an allow-list that keeps .env files, local environments and uploaded images out. Built and started locally against a scratch database.
<!-- SECTION:FINAL_SUMMARY:END -->
