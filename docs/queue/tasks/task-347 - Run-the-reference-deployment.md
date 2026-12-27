---
id: TASK-347
title: Run the reference deployment
status: In Progress
assignee:
  - '@claude'
created_date: '2026-10-10T20:54:00Z'
updated_date: '2026-12-27 14:49'
labels:
  - docs
  - backend
milestone: m-1
dependencies: []
priority: p1
type: feature
ordinal: 200600
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
**[Feature, parked]** docs/reference-deployment.md describes one honest reference deployment: one box, a reverse proxy in front, the app, PostgreSQL, every environment setting, the API-gateway and egress-proxy seams, and what the adopter is responsible for. It is marked 'designed, not yet run'. task-55 asked for a deployment that is actually run, because only a setup we operate survives follow-up questions. But installation and deployment are deferred by decision at the proof-of-concept stage, so on 2026-10-10 the user chose to write it now and park the running.

When the deployment phase starts, this task:
- runs that setup;
- fills the page's 'Not covered yet' gaps: a container image or install for the application, health checks, logging, a tested backup and restore;
- decides whether the egress proxy can inject the provider credential. Today the Resend adapter refuses to send with an empty RESEND_API_KEY.
- flips the page's status line, after which the positioning may rest on it.

Parked: it must be prioritised before anything else happens to it.
<!-- SECTION:DESCRIPTION:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-01: tier A (must be done by summer 2027) in docs/business/ROADMAP-2027.md; ordinal and milestone set from its timeline.

2026-12-01: unparked by the user's roadmap decision (docs/business/ROADMAP-2027.md, tier A, January–February 2027). The pilot client hosts the platform themselves; this run is what the Q2 talk with their IT needs.

Priority set to P1 on unparking: the CLI cannot clear a priority, and Parked had to be replaced by an actual one. P1 because the Q2 2027 IT talk with the pilot client depends on it.

2026-12-13, decided with the user, question 1: the reference deployment runs on a small rented Linux server in the EU; built and tried locally in Docker first, then the same install goes on the server. The user rents it (a purchase, not done by Claude). Hetzner is the candidate. Not chosen: the Mac mini (macOS, no public address), Docker locally only.

2026-12-13: the server is to be a Hetzner Cloud CX33 (4 vCPU, 8 GB, 80 GB disk, German location; about EUR 8.49 + 0.50 IPv4 a month excl. VAT as of Nov 2026), sized for the platform plus Twenty. Timing, as suggested and agreed: not bought yet. The install is built and run locally in Docker first (image, compose stack, health checks, backup and restore); the CX33 is rented once that stack runs end to end locally. Features keep being built locally; the server then receives each release, so the deployment process is practised continuously, not once at the end. At first the server is closed (firewall to the user's own address, no real people's data, mock email provider until task-412).

2026-12-13, decided with the user, question 2: the install is Docker Compose. The app is one container image built from the repo (backend plus the built manager client, so the server needs no Python or Node); a compose file starts it with its PostgreSQL 16 and the reverse proxy; Twenty runs as its own compose stack next to it, as Twenty ships it. Updates and rollbacks by image. Not chosen: a classic Linux install with systemd and nginx (tied to one distribution, manual updates, Twenty needs Docker anyway); Kubernetes/Helm (too much for one server; can be derived from the compose file later if a client needs it).

2026-12-13, decided with the user, question 3: Caddy is the default reverse proxy of the own install, one for the whole server (app, Twenty, later the website), reaching both stacks over a shared Docker network; it gets and renews Let's Encrypt certificates itself. An adopter may still use any proxy they run; the overwrite-X-Forwarded-For rule of docs/reference-deployment.md applies. Not chosen: nginx with certbot (second tool, renewal job, longer config); Traefik (label-based discovery, more than three fixed addresses need).

2026-12-13, decided with the user, question 4: the own install keeps its secrets as Compose secrets: one file per secret in a folder outside the repo, readable only by the administrator account; a short start script in the image turns /run/secrets files into environment variables, so the app is unchanged (ADR-152 point 1) and values stay out of docker inspect and the compose file. Plain settings (PUBLIC_BASE_URL, TRUST_PROXY_HEADERS) sit in the compose file. Twenty keeps its own shipped .env, locked down the same way. Rotation: replace the file, restart. A second copy of the secrets lives in the user's password manager, never in plain text in a backup. Not chosen: one env_file (the dev .env pattern ADR-152 keeps for development, values visible in docker inspect); a managed store (Infisical, Vault: one more service for a handful of keys).

2026-12-13, decided with the user, question 5: the off-site backup goes to the user's Strato HiDrive (another company than the server's, already paid). Nightly: dumps of both databases (platform, Twenty) and the uploaded-image folder, encrypted on the server before leaving it, rolling retention (e.g. 7 daily, 4 weekly, 6 monthly); a restore onto a fresh machine is tried once the install runs. To check by the user: whether the HiDrive plan includes SFTP, rsync or WebDAV access for the server; if not, a Hetzner Storage Box is the fallback. Not chosen: Storage Box (same company and account as the server); Hetzner's server backup (whole-disk snapshot, same account, not a restorable database backup; may be added on top later).

2026-12-13, decided with the user, question 6: watching is Docker health checks plus an outside uptime monitor. The app gets a health endpoint (answers OK only when the app and its database work; none exists today); Docker checks each container and restarts one that stops answering; a free outside uptime service checks the public addresses (app, CRM, later the website) every few minutes and emails the user on downtime or a certificate about to expire; the nightly backup reports to the same monitor. Logs stay in Docker's log files with a size limit. Not chosen: a monitor on the server itself such as Uptime Kuma (goes down with the server; only as an addition); Prometheus/Grafana/Loki (more to look after than the platform).

2026-12-13, decided with the user, question 7: no outgoing (egress) proxy in the own install; the Resend key is a Compose secret like the others. The egress proxy stays the documented option in docs/reference-deployment.md, which says plainly that the app needs the key itself today and that a key-added-by-the-proxy mode is a small app change made when a client asks (the AI call would need the same). Not chosen: building that mode now; leaving the question open. The interview for task-347 is complete (questions 1-7).

2026-12-13: no ADR. ADR-152's Notes (scoping call at acceptance, 2026-09-18) say the reference deployment is documentation, not an ADR, and docs/reference-deployment.md says the same; an ADR-204 draft was written by mistake and deleted uncommitted, with the user's agreement. The seven decisions are in docs/reference-deployment.md section 'The own install', the business side in the playbook decision log 2026-12-13. Next: the final-design pass, then the build in pieces (health endpoint; image and start script; compose files and Caddy with Twenty; backup job and a tried restore; page update), each tried locally; then the user rents the CX33.

2026-12-13: final-design pass decided with the user (docs/architecture/interview-prep/Own Install - final design pass.md): CI builds the image and publishes it to GHCR, the server pulls it; a scheduler container in the stack calls process-due per brand; SEED_DEMO_CONTENT switches the first-start demo records off, the shipped compose file sets it off. The build is filed as task-347.1 to task-347.6 (health endpoint; demo-seed setting; image and start script; CI publish; compose stack run locally; backup and tried restore). After those, the user rents the CX33, the stack runs there, and this task flips the deployment page's status.

2026-12-13: the user checked Hetzner: no CX product can be ordered at the moment. Not blocking: task-347.1 to .6 are built and run locally first; the server question returns once task-347.5 runs (CX33 if available again, otherwise the next fitting size).

2026-12-13: subtasks 347.1 to 347.6 are done; the install is built and tried on a laptop. What is left needs a server.

2026-12-24, decided with the user: details that belong only to the user's own installation live in a separate private repository. That now holds the server order, DNS, the uptime monitor, the first real backup, and unedited copies of this task and task-412, task-418 and task-429. This task stays for the reference: once the example has run on a server, fill the page's 'Not covered yet' gaps and change its status line. Two passages in the notes above were shortened for the same reason.

2026-12-27: found before the server was ordered: on Linux the app, its workers and the scheduler could not read their secret files (600, owned by the administrator; they run as other accounts). new-secrets.sh now makes those five readable inside the closed folder, and the start script says what to do if one is not. Tried on a Linux file system with each container's own account. docs/reference-deployment.md has a new part, Secure the server first: key-only sign-in, the provider's firewall (port 80 open for certificates), automatic updates, and what to leave out while testing. Written, not tried on a server.
<!-- SECTION:NOTES:END -->
