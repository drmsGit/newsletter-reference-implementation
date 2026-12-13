---
id: TASK-347.5
title: >-
  Own install: the compose stack with Caddy, Twenty and the scheduler, run
  locally end to end
status: To Do
assignee: []
created_date: '2026-12-13 12:32'
labels:
  - backend
dependencies:
  - TASK-347.2
  - TASK-347.3
parent_task_id: TASK-347
type: feature
ordinal: 200650
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Part of task-347, placed by [[Own Install - final design pass]] and docs/reference-deployment.md section The own install. docker/own-install/compose.yml: app (the GHCR image, one process), postgres 16 with its own volume, caddy (the only service that publishes ports), the secrets block (one file per secret, outside the repository), a volume for ASSETS_DIR, Docker health checks on /health, log size limits, SEED_DEMO_CONTENT off, TRUST_PROXY_HEADERS on (Caddy overwrites X-Forwarded-For), AUTH_COOKIE_INSECURE and AUTH_DEV_SHOW_CODE unset. docker/own-install/Caddyfile: one block per address. docker/own-install/twenty/: Twenty's own compose file as Twenty ships it, on a shared network with Caddy, OUTBOUND_HTTP_ALLOWED_INTERNAL_HOSTS set to the app's host (ADR-202 point 7), its .env locked down. The scheduler container (decision 2): every 5 minutes, adjustable, POST /delivery/process-due once per configured brand with an integration key from a Compose secret, each run reported to the uptime monitor. A runbook in docs/reference-deployment.md: pull, run migrate.py --apply in a one-off container if a migration is pending, restart app; roll back by the previous commit tag. Guard tests: no secret value inline in the compose file, SEED_DEMO_CONTENT off, the insecure settings unset. Done when the whole stack runs locally with Caddy's local certificates, a sign-in works over https and Twenty answers behind Caddy. No real people's data; mock mail provider.
<!-- SECTION:DESCRIPTION:END -->
