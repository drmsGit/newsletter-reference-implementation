---
status: decided
date: 2026-12-13
---
# Own Install — final design pass

**Status: decided, 2026-12-13 (task-347), with the user, one question at a
time. Nothing here is built yet; the work is filed as subtasks of task-347.** The seven install decisions of the same day
are in `docs/reference-deployment.md` § "The own install". This pass settles
where each part lands in the repository, what it reuses, what it leaves alone
and what could break, before anything is built. The facts about the
application below were read from the code on 2026-12-13.

## Already decided, not reopened

- **The seven install decisions** (`docs/reference-deployment.md` § "The own
  install"): a rented Hetzner CX33, rented once the stack runs locally; Docker
  Compose with the app as one image and Twenty as its own stack; Caddy in
  front; Compose secrets; a nightly encrypted backup to Strato HiDrive with a
  tried restore; a health endpoint, Docker health checks and an outside uptime
  monitor; no egress proxy.
- **Documentation, not an ADR**: [[ADR-152 — Secret and Credential Handling]],
  Notes, the scoping call at acceptance (2026-09-18).
- **The app reads everything from the environment and never learns where it
  came from** ([[ADR-152 — Secret and Credential Handling]] point 1). The image
  start script turns Compose secret files into environment variables; the app
  does not change for it.
- **A pending migration stops the app from starting, and a person applies it**
  with `scripts/migrate.py --apply`
  ([[ADR-181 — A Database Records Which Migrations It Has Had]]).
- **The platform has no scheduler of its own.** Something outside calls
  `POST /delivery/process-due`, once per brand, with an integration key
  ([[ADR-094 — Campaign Execution May Be Started by Scheduler or Automation]];
  `docs/reference-deployment.md` § "Scheduled sends";
  [[ADR-166 — Inbound Machine Callers Are Authenticated Principals]]).
- **`API_DOCS` is a deployment setting**
  ([[ADR-184 — API Documentation Exposure Is a Deployment Setting]]).

## What the code says, for the image

- **Layout.** The app finds its files relative to its own source, not to a
  setting: `frontend/dist` (`backend/main.py:888-890`), `product.json`
  (`backend/app/product.py:13`), `storage/` (modules, channels,
  `brand_profile.json`, `expressions.json`, `assets.json`), and the migrations
  in `backend/scripts/` (`backend/app/schema_migrations.py:31`). So the image
  keeps the repository's layout: `/app/{backend,storage,frontend/dist,product.json}`.
- **Working directory.** The Jinja templates are found as `app/templates`
  relative to the working directory (`backend/main.py:305`,
  `backend/app/frontend/router.py:151`, `backend/app/auth/router.py:46`), so the
  process runs in `/app/backend`.
- **Startup happens at import,** in every process: `create_all`, the migration
  check, the initial admin (`INITIAL_ADMIN_EMAIL`, only while there are no
  users), **two demo content records seeded into an empty database**
  (`create_demo_content_if_empty`, `backend/app/content/service.py:547`), and
  the manifest checks (`backend/main.py:314-370`). One uvicorn process, as the
  deployment page says.
- **`backend/.env` is read if it exists** (`backend/main.py:46,95`), so the image
  must never contain one.
- **Runtime writes** go only to the uploaded-image folder, `ASSETS_DIR`
  (`backend/app/assets/store.py:16,21`). Everything else under `storage/` is
  read-only at runtime.
- **Logging** is `logging.basicConfig` to standard error (`backend/main.py:12`);
  uvicorn's access log goes to standard output. Docker collects both.
- **No health route and no `SELECT 1` helper exist.** Every request passes the
  `attach_current_user` middleware, which opens a database session and runs
  several queries (`backend/main.py:408-462`). Found while building task-347.1:
  with the database down, that middleware fails before any route runs, so
  `/health` has to pass it by, or a monitor would see a crash instead of
  "down".
- **Builds.** Python 3.14 (CI), `requirements.txt` with hashes, `psycopg2-binary`
  (no system libpq needed), `css-inline` as wheels: a Debian-slim base, not
  Alpine. The client builds with Node 24 (CI), `npm run build` into
  `frontend/dist`, and reads `../product.json`; it needs no build setting.
- **The repository is public,** so an image built from it holds nothing that is
  not already public, provided no `.env` and no secret is copied in.

## Decisions

Settled one question at a time with the user:

1. **CI builds the image and publishes it to GitHub's container registry
   (GHCR); the server pulls it.** A job builds the image on every push to
   `main`, starts it once against the CI database for a health check, and
   publishes it tagged with the commit and as `latest`. The server runs exactly
   the image CI tested and needs no build tools; a rollback pulls the previous
   commit's tag. The repository is public, so the image is public too; it holds
   nothing beyond the repository, which the `.dockerignore` and its guard test
   keep true. The job needs `packages: write`, only for itself. Not chosen:
   building on the server (Git and build tools on the server, memory for a
   client build beside the app and Twenty, and an image CI never tested).
2. **A small scheduler container in the compose stack calls the scheduled
   sends.** Every few minutes (5 by default, adjustable in the compose file) it
   calls `POST /delivery/process-due` over the internal network, once per brand
   listed in its configuration, with an integration key allowed to send
   unattended; the key is a Compose secret. Each send it fires is audited with
   that integration as actor (task-340). Each run reports to the uptime monitor,
   so a stopped scheduler is noticed. It lands in `docker/own-install/`
   beside the app; the app itself does not change. Not chosen: the server's own
   cron (outside the stack, not in the repository, forgotten by a restore on a
   new machine); nothing for now (the first real scheduled send would silently
   not go out).
3. **A setting switches the first-start demo records off; the shipped compose
   file sets it off.** `SEED_DEMO_CONTENT` gates `create_demo_content_if_empty`
   (`backend/main.py:336`, `backend/app/content/service.py:547`). Unset, it stays
   on, so development and the tests keep today's behaviour; the own install's
   compose file sets it to off, so the own install and every adopter start with
   only the first administrator and the default brand. The full demo, if ever
   wanted on the server, is loaded on purpose with the demo reset script. The
   deployment page's environment table gains the setting (and `ASSETS_DIR`,
   which it lacks). Not chosen: keep seeding (two stray records in every real
   install); remove the seeding altogether (development and tests lean on it).

## Where each part lands

- **Health endpoint:** `GET /health` declared on `app` itself in
  `backend/main.py`, beside the unsubscribe and media includes, outside every
  router that carries `enforce_policy` or `_api`; `include_in_schema=False`, so
  the OpenAPI contract and `frontend/src/api/schema.d.ts` stay unchanged. It runs
  `SELECT 1` and answers `{"status": "ok"}` or 503, and says nothing else: no
  version, no settings, no counts. `backend/tests/test_dev_proxy.py` lists every
  top-level backend prefix, so `/health` joins its `NOT_PROXIED` list or the Vite
  proxy. New tests: ok with a working database, 503 with a broken one, reachable
  without a session, absent from the OpenAPI document.
- **Image:** `docker/app/Dockerfile`, two stages. A Node 24 stage runs `npm ci`
  and `npm run build`. A Python 3.14 Debian-slim stage installs
  `requirements.txt` with `--require-hashes`, copies `backend/` (without `venv`,
  `tests`, `__pycache__`), `storage/`, `product.json` and the built
  `frontend/dist`, runs as a non-root user, and starts one `uvicorn main:app`
  in `/app/backend`. A root `.dockerignore` keeps out `backend/.env`,
  `backend/venv`, `node_modules`, `.git` and the docs.
- **Start script:** `docker/app/entrypoint.sh`. For each file in
  `/run/secrets/`, it exports a variable of the same name and logs the name,
  never the value (ADR-152 point 5), then starts uvicorn. A variable already set
  in the environment is not overwritten.
- **Compose:** `docker/own-install/compose.yml` with `app`, `postgres` (16, its
  own volume) and `caddy`, the secrets block, the image volume for `ASSETS_DIR`,
  Docker health checks and log size limits. `docker/own-install/Caddyfile` with
  one block per address. `docker/own-install/twenty/` holds Twenty's own compose
  file as Twenty ships it, joined to Caddy over a shared network, with
  `OUTBOUND_HTTP_ALLOWED_INTERNAL_HOSTS` set to the app's host
  ([[ADR-202 — The CRM Sits Behind an Adapter Contract, Called Through an Outbox]]
  point 7). The development `docker-compose.yml` at the root stays as it is.
- **Backup:** `docker/own-install/backup/` with the nightly job: `pg_dump` of
  both databases, the image folder, encryption, retention, the copy to HiDrive,
  and a report to the uptime monitor. The tool is chosen when it is built.
- **Deploying a release:** written into the deployment page as a short runbook:
  pull the new image, run `migrate.py --apply` in a one-off container if a
  migration is pending, restart `app`; roll back by starting the previous image.
- **CI:** a job builds the image (and starts it against the CI database for one
  health check) on every push, so a broken Dockerfile fails like a broken test.
  Actions pinned to commit SHAs, as `backend/tests/test_ci_workflow.py` enforces.
- **Guard tests:** the image never contains `.env`; the compose file declares no
  secret value inline; `AUTH_COOKIE_INSECURE` and `AUTH_DEV_SHOW_CODE` are not set
  in it.

## Deliberately not touched

- The app's settings code: it keeps reading `os.environ`; no settings class.
- The import-time startup in `backend/main.py` (moving it into a lifespan is a
  refactor of its own, not needed for one process).
- The development `docker-compose.yml` and `backend/.env` flow.
- The Resend adapter's refusal without a key (no egress proxy).

## What could break

- **A secret file name that is not the variable name** would load nothing, and
  only the start log would show it. The start script logs every name it loaded.
- **`backend/.env` slipping into the image** would be read at startup and
  override nothing set but fill everything unset. `.dockerignore` plus a test.
- **The demo records** would appear in the own install's empty database on first
  boot if the compose file forgot `SEED_DEMO_CONTENT` (decision 3); a guard test
  checks the compose file sets it off.
- **Scheduled sends never fire** if the scheduler container stops; it reports
  each run to the uptime monitor (decision 2).
- **Two app replicas booting on an empty database** could race on seeding; the
  install runs one.
- **The `Secure` session cookie** needs HTTPS end to end at the browser; Caddy
  provides it. A plain-HTTP local test of the stack needs Caddy's local
  certificates, not `AUTH_COOKIE_INSECURE`.
- **Twenty on the shared network** must not be reachable from outside except
  through Caddy; only Caddy publishes ports.
- **Python 3.14 wheels** must exist for the server's architecture (x86 for the
  CX33); checked when the image first builds.
