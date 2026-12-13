---
id: TASK-347.5
title: >-
  Own install: the compose stack with Caddy, Twenty and the scheduler, run
  locally end to end
status: Done
assignee:
  - '@claude'
created_date: '2026-12-13 12:32'
updated_date: '2026-12-13 13:30'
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

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-13: built in docker/own-install/. compose.yml holds the app (image from GHCR, SEED_DEMO_CONTENT off, TRUST_PROXY_HEADERS on, secrets as Compose secrets), its postgres (password from a secret file), Caddy (the only service with ports) and the scheduler (curl image; scheduler/run.sh calls POST /delivery/process-due per brand in SCHEDULER_BRANDS, key on stdin, optional uptime ping). twenty/compose.yml is Twenty's own compose adapted: v2.70.0 pinned, no published port, OUTBOUND_HTTP_ALLOWED_INTERNAL_HOSTS app, shared network own-install-edge. new-secrets.sh makes 0600 files in a 0700 folder and never overwrites. Caddy overwrites X-Forwarded-For. Tests: backend/tests/test_own_install.py, 9 tests, nine mutations caught. Run locally with local_certs on 8080/8443 against the image CI published from f2ba379 (x86, emulated on this Mac): health and the client over HTTPS with the certificate checked, HTTP redirects, no app port outside, demo seed off, secrets loaded, JSON sign-in as the first admin with a Secure HttpOnly cookie, an integration with sends.execute on brand 1 whose key the scheduler used (process-due 200 every 20 s), Twenty healthy behind Caddy and reaching the app as app, no secret in 6784 log lines, about 2.2 GB memory at rest. Both stacks, volumes and scratch settings removed. Runbook in docs/reference-deployment.md section Running it. Backend 2305 passed, ruff clean, gitleaks clean on staged files. Not tried: Let's Encrypt (needs a public address).
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
The own install exists as two Compose stacks in docker/own-install/ (platform with Caddy and the scheduler; Twenty beside it), with a secrets script, guard tests and a runbook, and was run end to end on a laptop over HTTPS.
<!-- SECTION:FINAL_SUMMARY:END -->
