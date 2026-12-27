---
type: reference
status: designed, not yet run
created: 2026-10-10
---

# Reference deployment

> **Status: designed, not yet run (2026-10-10).** This page answers "how do you
> host this, how do you secure access, what servers" — but nobody operates this
> setup yet. Installation and deployment are deferred by decision at the current
> proof-of-concept stage (task-55, decided with the user 2026-10-10). Until it is
> run, **no positioning claim may rest on it** ([[POSITIONING]] rule 2: only what
> is demonstrable in the repo). What it states about the application itself is
> checked against the code as of this date; what it states about the box around
> it is a design.

**This is deliberately not an ADR.** How an adopter fills the process environment
is infrastructure, and [[ADR-152 — Secret and Credential Handling]] point 1
exists so the architecture never has to know. An ADR would turn our hosting
choice into a commitment and invite adopters to inherit it instead of using what
they already operate.

**The claim is the seam, not the product.** The platform holds no secrets of its
own and reads everything from the process environment, so a company injects them
with whatever it already runs. That sentence carries further with a security
reviewer than any vendor name.

## The shape: one box

One server, a reverse proxy in front, one database. That is defensible and
survives follow-up questions, which a stack nobody operates would not.

| Part | What it is | Notes |
|---|---|---|
| Reverse proxy | Terminates TLS, forwards to the app | Any proxy you already run. It must **overwrite** `X-Forwarded-For` if `TRUST_PROXY_HEADERS` is on (see below). |
| Application | One FastAPI process (`uvicorn main:app`) | Serves the JSON API, the React manager client at `/manager` (built into `frontend/dist`), the older Jinja screens, the public unsubscribe page (`/unsubscribe/{token}`) and the provider webhook. |
| Send workers | `python -m app.send_worker`, from the same code or image | Send what the application accepted ([[ADR-213 — Large Sends Run in Portions Through a Worker]]). `SEND_WORKERS` sets how many run side by side. Without them a send is accepted and waits. They open no port and need a direct database connection, or a pooler in session mode. |
| Database | PostgreSQL 16 | Holds everything, including consent evidence and the audit log, so its backups are a compliance matter, not only an operational one. |

Everything the application needs from outside arrives through the environment.
It refuses to start while a database migration is pending
(`schema_migrations.assert_no_pending_migrations`, called at startup in
`main.py`); a person applies migrations with `scripts/migrate.py --apply`
([[ADR-181 — A Database Records Which Migrations It Has Had]]).

### Traffic in and out

- **In, from people:** the manager client, the Jinja screens, and recipients
  opening unsubscribe links.
- **In, from machines:** integrations (n8n, a CRM) with an API key
  ([[ADR-166 — Inbound Machine Callers Are Authenticated Principals]]); the email
  provider's signed webhook (`POST /provider/webhooks/resend`, verified with
  `RESEND_WEBHOOK_SECRET`); and whatever triggers scheduled sends.
- **Out:** the email provider (`api.resend.com`) and, if AI is switched on, the
  model provider (`api.anthropic.com`). Nothing else.

### Scheduled sends

The platform has no scheduler of its own; something you already run calls
`POST /delivery/process-due` on an interval — a cron job or any other scheduler. It acts
for one brand per call (declare it with `X-Brand`), so a company with several
brands calls it once per brand, with an integration key allowed to send
unattended. Each send it fires is audited with that integration as actor
(task-340).

The same scheduler should call `POST /approvals/process-expired`, once for all brands,
with a key that holds `view`. It closes approvals past their deadline in the list.
Nothing depends on it: an expired request can't be approved either way.

The call that sends only starts what is due and answers at once, whatever the size of the
audience, so a short time limit is enough. Its answer does not say yet that a
send is too large for the integration to send alone: a worker counts the audience
before the first mail, and a send over the limit then waits for approval, with an
email about it. In later calls it is listed under `held_send_instance_ids`.

## The environment

Names only; how they are filled is yours ([[ADR-152 — Secret and Credential Handling]]).
The application never writes these and never shows a secret's value; Settings
only says whether a key is configured.

| Variable | Needed | What it is |
|---|---|---|
| `DATABASE_URL` | yes | Postgres connection string. The code's default is the local development database; never rely on it. |
| `PUBLIC_BASE_URL` | yes, for real sends | The public https address recipients reach. **A domain the company owns**, not an agency's host: every mail sent carries unsubscribe links to it for good. A real send refuses to go out without it, or with a non-https value (task-330). |
| `RESEND_API_KEY`, `RESEND_FROM` | for real email | The sending credential and default sender. |
| `SEND_WORKERS` | no | How many send workers run side by side; 2 unless set ([how many](how-to-choose-your-send-engine.md#step-4-what-can-you-change)). Read by the send workers, which otherwise need `DATABASE_URL` and what a send needs (`PUBLIC_BASE_URL`, the provider's keys). |
| `RESEND_WEBHOOK_SECRET` | for engagement and bounces | Verifies the provider's webhook signature. |
| `VAPID_PRIVATE_KEY`, `VAPID_PUBLIC_KEY`, `VAPID_SUBJECT` | for real web push | The Web Push signing key pair and a contact for the push services (ADR-205). Generate once with `python -m scripts.generate_vapid_keys`: a new pair makes every existing browser subscription undeliverable. The public key is not a secret; the website gives it to the browser. |
| `SYSTEM_MAIL_PROVIDER`, `SYSTEM_MAIL_FROM` | yes | How sign-in codes and send alerts ([what they are](how-to-choose-your-send-engine.md#when-a-send-needs-a-person)) reach people. `mock` writes codes to the server log, which is for development only. Set `SYSTEM_MAIL_FROM` to an address on `system.<domain>`, verified with the provider as its own domain, never the `news.<domain>` sender: complaints about newsletters would otherwise push sign-in codes into spam and lock the team out. Left empty, it falls back to the marketing sender with a warning (ADR-204). |
| `ANTHROPIC_API_KEY`, `ANTHROPIC_MODEL` | only if AI is used | The model credential and model. |
| `INITIAL_ADMIN_EMAIL` | first start | The first administrator; read once, never re-grants. |
| `TRUST_PROXY_HEADERS` | behind a proxy | Off by default. Turn on only where your proxy **overwrites** `X-Forwarded-For`; otherwise a visitor can mint a new identity per request and the sign-in rate limits stop counting. |
| `AUTH_COOKIE_INSECURE` | never in production | Drops `Secure` from the session cookie, for plain-http development only. |
| `AUTH_DEV_SHOW_CODE` | never in production | Shows sign-in codes on screen, for development only. |
| `API_DOCS` | optional | Whether the API documentation is public. |
| `ASSETS_DIR` | on a server | Where uploaded images are kept. The default is `storage/assets` inside the code; on a server, point it at a volume that is backed up. |
| `SEED_DEMO_CONTENT` | on a real installation: `off` | Unset, the first start against an empty database adds two demo content records, which suits development. `off` (or `0`, `false`, `no`) skips them and the startup log says so; an unrecognised value keeps them and warns (task-347.2). |

## Access and security, as built

- **People** sign in with an emailed one-time code; sessions expire after 12
  hours, or 60 minutes idle ([[ADR-151 — Authentication and Sessions]]). The
  session cookie is `HttpOnly`, `SameSite=Lax` and `Secure` by default. The
  session lengths will become company settings (task-342).
- **Machines** use an API key per integration, with grants per brand
  ([[ADR-166 — Inbound Machine Callers Are Authenticated Principals]]). Keys do
  not expire yet; an optional expiry date is decided and queued (task-344).
- **Everything is same-origin.** The client and the API share one address, so
  there is no cross-origin access to configure
  ([[ADR-168 — The Manager SPA Authenticates With Its Session Cookie]]).
- **Rate limits inside the app** cover sign-in code requests and guesses, and
  failed machine authentication. Successful machine calls have no budget inside
  the app — that belongs to the gateway (below). What the app does bound is mail:
  held sends need a person's approval, and every send is capped by the recipient
  limit.

## The two seams larger adopters ask about

### An API gateway in front

Where TLS, **rate and request limits**, IP allowlists and a WAF live. A
per-integration request budget belongs here, **keyed on the API key** (business
baseline P2-G2, decided 2026-10-09). The app needs nothing from it but correct
forwarding; if the gateway sets `X-Forwarded-For`, it must overwrite it.

### An egress proxy behind

Where outbound traffic is allowlisted (the two hosts above and nothing else) and
logged in one place. **The strong version** lets the proxy inject the provider
credential, so the application holds no key at all. That is a seam, not a
working setup: today the Resend adapter refuses to call out when
`RESEND_API_KEY` is empty, so credential injection would need either a
placeholder value or a small change to the adapter. The own install runs without
one (below), so this stays a seam: the app needs the key itself today, and a mode
where the proxy adds it is a small change made when a client asks for it. The
model call (`ANTHROPIC_API_KEY`) would need the same.

## What the adopter is responsible for

These follow from decisions already taken; the platform cannot do them for you.

- **Keeping unsubscribe links working.** A token never expires, but the link only
  works while `PUBLIC_BASE_URL` stays reachable and the delivery record it points
  to still exists. Moving hosts means keeping the old address answering; pruning
  old delivery records must keep the unsubscribe lookup working for a minimum
  period ([[ADR-191 — Unsubscribe Is a Per-Message Token, a Confirm Page and One-Click]]
  addendum 2026-10-09; the period is set in task-136). Erasing a person on
  request also stops their old links, which is not decided yet.
- **Security checks after handoff.** A fork's CI checks that fork's code. Its
  owner — the company, or the agency if their contract says so — runs the checks
  against the deployed version, reads the weekly vulnerability scan, and acts on
  it. We maintain the reference, not forks (business interview BF-CI1).
- **Required checks.** CI fails visibly; it does not stop a change landing unless
  the fork's repository requires the checks
  ([[ADR-190 — Continuous Integration Blocks on Defects and Reports Style]]
  addendum 2026-10-09).
- **Backups.** Consent evidence and the audit log live in the database. A backup
  you have never restored is not a backup.
- **Consent law.** Built for EU consent rules: no recorded opt-in, no marketing
  (business baseline P2-E1). A deployment under other law changes that in its
  fork, knowingly.

## A worked example: the own install

Decided one question at a time on 2026-12-13 (task-347); reworded on 2026-12-24
so that it describes any own install, with named products as examples. It is a
worked example of the shape above, not a requirement. An adopter keeps the seams
and swaps any of these for what they already operate. Built and tried on a
laptop, **not yet run on a server**; the status line above changes only once it
has.

1. **A small rented Linux server, in the region your data must stay in.** About
   4 vCPU, 8 GB memory and 80 GB disk is enough for the platform with a
   self-hosted CRM next to it. Any provider will do; a small Hetzner Cloud
   server in an EU location is one example. The example CRM is Twenty ([[ADR-202 — The CRM Sits Behind an Adapter Contract, Called Through an Outbox]]
   point 7), which needs about 2–4 GB of its own. Run the install locally in
   Docker first and rent the server once that works end to end. From then on
   each release goes to the server, so the deployment is practised with every
   release, not once at the end. Keep the server closed at first: a firewall
   lets in only the team's own addresses, it holds no real people's data, and
   mail stays on the mock provider until the sending domain exists (task-412).
   Not chosen: an office computer (no public address); Docker on a laptop only.
2. **Docker Compose.** The app is one container image built from the repository,
   with the backend and the built manager client inside, so the server needs no
   Python or Node. A compose file starts it with PostgreSQL 16 and the proxy.
   Twenty runs as its own compose stack next to it, as Twenty ships it, so each
   can be updated or restarted without the other. Updates and rollbacks go by
   image. A pending migration still stops the app from starting, and a person
   applies it ([[ADR-181 — A Database Records Which Migrations It Has Had]]).
   Not chosen: a classic install with systemd and nginx (tied to one
   distribution, updates by hand, and Twenty needs Docker anyway); Kubernetes
   (far too much for one server; a company that runs it can translate a compose
   file).
3. **Caddy as the reverse proxy,** one for the whole server: the app, Twenty and
   later the website, reached over a shared Docker network. It obtains and renews
   its Let's Encrypt certificates itself. It overwrites `X-Forwarded-For`, so
   `TRUST_PROXY_HEADERS` can be on. Not chosen: nginx with certbot (a second tool
   and a renewal job); Traefik (container discovery by labels, more than three
   fixed addresses need).
4. **Secrets as Compose secrets.** One file per secret, in a folder outside the
   repository that only the administrator account can open. A short start script
   in the image turns the mounted files into environment variables before the app
   starts, so the app is unchanged ([[ADR-152 — Secret and Credential Handling]]
   point 1) and the values stay out of `docker inspect` and the compose file.
   Plain settings (`PUBLIC_BASE_URL`, `TRUST_PROXY_HEADERS`, `API_DOCS`) sit in the
   compose file. Twenty keeps the `.env` file it ships with, locked down the same
   way. Rotation is replacing a file and restarting. A second copy of every secret
   lives in a password manager, never in plain text in a backup. Not chosen: one
   environment file (the development `.env` pattern, and every value visible in
   `docker inspect`); a managed secret store (one more service for a handful of
   keys).
5. **Backup off-site, at another company than the server's.** Every night: dumps of both databases
   (the platform's and Twenty's) and the uploaded-image folder, encrypted on the
   server before they leave it, with rolling retention (about 7 daily, 4 weekly,
   6 monthly). With another company, losing the server or its account does not
   take the backup with it. The tool is restic over SFTP (task-347.6), so any
   storage reachable over SFTP with an SSH key works; Strato HiDrive is one
   example. Check that your plan includes SFTP, and try a restore onto a fresh
   machine once the install runs. Not chosen: storage from the server's own
   provider (same company and account); the provider's server backup (a
   whole-disk snapshot in the same account, not a database backup that restores
   elsewhere; it may be added on top).
6. **Watched from outside.** The app has a health endpoint, `GET /health`, that
   answers OK only while the app and its database work (task-347.1). Docker checks every
   container and restarts one that stops answering. A free outside uptime service
   checks the public addresses every few minutes and emails you on downtime or a
   certificate close to expiry; the nightly backup reports to it too, so a backup
   that silently stopped is noticed. Logs stay in Docker's log files with a size
   limit. Not chosen: a monitor on the server itself (it goes down with the
   server); Prometheus, Grafana and Loki (more to look after than the platform).
7. **No egress proxy.** The Resend key is a Compose secret like the others; the
   egress proxy stays the seam described above. Not chosen: building the
   key-free mode now, for a need nobody has raised.
8. **Open tracking off.** Switch off the provider's open tracking for the sending
   domain, so only clicks count (decided 2026-12-25). Whether to use opens is each
   company's choice. If you would need consent for it, don't track opens.

Left to the final-design pass before building: what the health endpoint shows
(nothing beyond up or down), the backup tool, the uptime service, the exact
retention, and the domain names.

### Running it

The files are in `docker/own-install/` (tasks 347.5 and 347.6): three Compose
stacks. Two networks join them: `own-install-edge` (Caddy, the app, Twenty) and
`own-install-backup` (the two databases and the backup job, nothing else).

- `compose.yml`: the app, its send workers, its PostgreSQL, Caddy and the
  scheduler. Caddy is
  the only service that opens ports. The app image comes from GitHub's registry
  (`ghcr.io/drmsgit/newsletter-reference-implementation`), which CI fills on
  every push to main that passes (task-347.4). Pin `APP_IMAGE` to a commit tag
  to choose exactly what runs; `latest` follows main. The image is built for
  x86 servers only; on an Apple-silicon Mac, pull it with
  `docker pull --platform linux/amd64 …` first and it runs under emulation.
- `Caddyfile`: one site per address, `APP_HOST` to the app and `CRM_HOST` to
  Twenty. Caddy overwrites `X-Forwarded-For`, so the app may trust it
  (`TRUST_PROXY_HEADERS`) for its sign-in limits.
- `scheduler/run.sh`: every `SCHEDULER_INTERVAL_SECONDS`, it calls
  `POST /delivery/process-due` once per brand in `SCHEDULER_BRANDS`, with an
  integration key that holds `sends.execute` and `view` on those brands, then
  `POST /approvals/process-expired` once. The key is handed
  to curl on stdin, never on a command line. A round where every send call
  succeeded is reported to `UPTIME_PING_SCHEDULER`, if set.
- `twenty/compose.yml`: Twenty's own four services, adapted from Twenty's
  compose file. It is pinned to v2.70.0, the version checked on 2026-12-13,
  publishes no port, and allows exactly one internal address for its
  workflows: `app`.
- `env.example` and `twenty/env.example`: the plain settings. The platform's
  holds no secret. Twenty's holds its database password and encryption key, as
  Twenty ships it, so it is locked down (`chmod 600`).
- `backup/`: the nightly backup, a third stack started last (see "Backup and
  restore" below).
- `new-secrets.sh`: makes the secret files, in a folder only their owner can open.
  Inside it, the files the app, its workers and the scheduler need are readable
  for every account, because those containers run as accounts of their own. Run it
  again if one stops with "cannot be read by this account". It generates:
  - the platform's database password, written into both files that need it;
  - Twenty's database password, `TWENTY_PG_PASSWORD`, which you copy into
    `twenty/.env`;
  - the backup's repository password;
  - the backup's SSH key pair.

  It never overwrites an existing file.

**Secure the server first.** The install protects what runs in the containers. The
server around them is yours. The commands are for Ubuntu or Debian. None of this has
been tried on a rented server yet.

1. **Your account at the server's provider:** turn on two-factor sign-in. Whoever gets
   into that account owns the server, whatever is set on it.
2. **Sign in with an SSH key, never a password.** Make a key with a passphrase, one key
   per person, and give it to the provider when you order the server:

   ```bash
   ssh-keygen -t ed25519
   ```

   On the server, check that passwords are off. This has to answer
   `passwordauthentication no`:

   ```bash
   sudo sshd -T | grep -i '^passwordauthentication'
   ```

   If it says `yes`, put `PasswordAuthentication no` into
   `/etc/ssh/sshd_config.d/00-keys-only.conf` and restart `ssh`. Keep your connection
   open until a second one works.
3. **A firewall at the provider,** not only one on the server: Docker opens its ports
   past the server's own firewall (`ufw`). Set it for IPv4 and IPv6, before the first
   start:

   | Port | While you test | In use |
   |---|---|---|
   | 22 (SSH) | your own address | your own address |
   | 80 | everyone | everyone |
   | 443 (app and CRM) | your own address | everyone |
   | everything else | closed | closed |

   Port 80 has to be open for the HTTPS certificates: Let's Encrypt calls it to check
   that the address is yours. Otherwise it only forwards to HTTPS. If your own address
   changes, update the rule in the provider's console.
4. **Security updates on their own:**

   ```bash
   sudo apt update && sudo apt install unattended-upgrades
   ```

   They do not cover the containers. Get newer versions of those with
   `docker compose pull` and `docker compose up -d`, about once a month, after a backup.
5. **Whoever may use Docker on the server is its administrator** and can read every
   secret. Add no account to the `docker` group that should not.

**What to leave out while you test.** What is not on the server cannot be taken from it:

- No real people's data.
- No Resend and no Claude key. Leave those files empty and `SYSTEM_MAIL_PROVIDER=mock`.
  Sign-in codes are then in the app's log only.
- No backup key until you know what it opens. If the storage account holds other things
  too, give the backup a user or folder of its own there.

**Before real use,** start again: remove the containers with their volumes and the
secrets folder, then run the first start with new passwords. After that, add the keys,
system mail, the backup and the outside monitor, and open port 443.

**First start**, on the server, as the administrator account:

1. Copy `env.example` to `.env` and `twenty/env.example` to `twenty/.env`, then
   fill them in. Set `SECRETS_DIR` to a folder outside the repository.
2. Run `sh new-secrets.sh`. Copy `TWENTY_PG_PASSWORD` into `twenty/.env`, and
   `RESTIC_PASSWORD` into your password manager. Fill in the keys that come from
   elsewhere: Resend, and Claude if used.
3. Run `docker compose up -d`, then `docker compose -f twenty/compose.yml up -d`.
   The order matters: the first stack creates the shared network.
4. Sign in as `INITIAL_ADMIN_EMAIL`. Until system mail is set up (task-123), the
   code is in `docker compose logs app`.
5. Create an integration for the scheduler, grant it `sends.execute` and `view` on each
   brand, and set its unattended ceiling. Then write its key into
   `SCHEDULER_API_KEY` and run `docker compose restart scheduler`.
6. Create the Twenty workspace in the browser.
7. Set up the backup (below).
8. Once the CRM is connected and test sends went to the right people, raise the
   largest audience of one send in Settings. It starts at 1,000 people, to protect
   you from mailing everyone by mistake until then.
9. Measure how fast the server sends, before the first large audience
   ([the command](how-to-choose-your-send-engine.md#step-3-what-does-your-server-allow)).

**Tried on a laptop, 2026-12-13.** These checks used Caddy's own local
certificates (`CADDY_GLOBAL_OPTIONS=local_certs`), ports 8080/8443, and the
image CI published from f2ba379:

- `/health` and the client answered over HTTPS, with the certificate checked;
  plain HTTP redirected; the app's port was not reachable from outside.
- The demo seed stayed off. The secrets loaded from files.
- The first admin signed in through the JSON sign-in. The cookie was
  `Secure` and `HttpOnly`.
- The scheduler ran `process-due` for brand 1 with its own key.
- Twenty answered through Caddy, and Twenty's server reached the app as `app`.
- Neither the scheduler key nor the database password appeared in any log.
- Memory at rest was about 2.2 GB for both stacks, Twenty 1.9 GB of it.

Not yet tried: real Let's Encrypt certificates, which need a public address
and DNS.

**Corrected on 2026-12-27.** On Linux the app, its workers and the scheduler could not
have read their secret files. A Mac hides that. The files' modes were then tried on a
Linux file system with each container's own account.

### Backup and restore

`backup/compose.yml` runs one service, `backup`. Every night at
`BACKUP_HOUR_UTC` it does the following:

1. Dumps the platform's database and Twenty's.
2. Adds the platform's images and Twenty's stored files. It mounts both file
   folders read-only.
3. Hands all of it to restic. restic encrypts it on the server and uploads only
   what changed to the repository in `RESTIC_REPOSITORY`, over SFTP.
4. restic keeps 7 daily, 4 weekly and 6 monthly snapshots and deletes the rest.
   On Sundays it also checks the repository.
5. A backup that finished is reported to `UPTIME_PING_BACKUP`. A failed one
   sends nothing, so the uptime monitor raises the alarm.

**Setting it up**, after the first start:

1. Put `BACKUP_SSH_KEY.pub` on the storage, usually as an SSH key in the
   provider's settings.
2. Write the storage's host key into `BACKUP_KNOWN_HOSTS`, for example with
   `ssh-keyscan storage.example.com`. Compare its fingerprint with the one
   the provider publishes.
3. Set `RESTIC_REPOSITORY` in `.env`.
4. Run `docker compose --env-file .env -f backup/compose.yml up -d --build`.
5. Start one backup now, to see it work:
   `docker compose --env-file .env -f backup/compose.yml run --rm backup backup`.
   The first run creates the repository.

Every command below runs from `docker/own-install/` with `--env-file .env`.
`run --rm backup snapshots` lists what the repository holds.

**Restoring**, onto a fresh server or after losing the data:

1. Lay out the settings and secrets as for a first start. Use the old
   `RESTIC_PASSWORD` and the SSH key, both from the password manager.
2. Create both stacks without starting them, then start only the two
   databases. The apps must not set up empty databases first:
   - `docker compose up --no-start && docker compose start postgres`
   - `docker compose -f twenty/compose.yml up --no-start && docker compose -f twenty/compose.yml start db`
3. Run `docker compose --env-file .env -f backup/compose.yml run --rm restore`.
   It restores the latest snapshot. Add a snapshot ID to restore an older one.
4. Start everything: `docker compose up -d`, then
   `docker compose -f twenty/compose.yml up -d`, then the backup stack.

**Tried on a laptop, 2026-12-13.** A local OpenSSH server stood in for the
storage.
The check went like this:

1. Both stacks ran with data in them: an integration, an uploaded image, and a
   file in Twenty's storage.
2. The apps were stopped, so nothing changed between the fingerprint and the
   backup. A fingerprint was taken: every table's row count, content hashes of
   two tables, and every file with its owner, permissions and checksum.
3. One backup ran. Then all three stacks were removed with their volumes.
4. The backup was restored onto a fresh stack. The fingerprint was identical:
   132 table counts, both hashes and 166 files.
5. The restored platform answered `/health`. The old session still worked, and
   the integration and the image were there, byte for byte. Twenty answered
   through Caddy.

A second backup uploaded 1.5 MB of 38 MB. Retention removed a superseded
same-day snapshot.

Not yet tried against a rented storage: whether its SFTP takes the key, and how
long the first upload takes. Make that the first thing you do on the server.

### Deploying a release

CI publishes every passing push to main as an image tagged with its commit.

1. **Back up first:**
   `docker compose --env-file .env -f backup/compose.yml run --rm backup backup`.
2. **Pull the new image:** set `APP_IMAGE` in `.env` to the new commit tag, then
   run `docker compose pull app`.
3. **Apply any pending migration:** run
   `docker compose run --rm app python scripts/migrate.py`. It lists what is
   pending. If anything is, run it again with `--apply`. The app refuses to
   start while a migration is pending.
4. **Restart:** run `docker compose up -d app`. Then check `/health` and sign
   in.

**Rolling back:** set `APP_IMAGE` back to the previous tag and run
`docker compose up -d app`. If a migration was applied, the database must go
back too: restore the backup from step 1. Migrations only go forward.

## Not covered yet

- The backup against a storage provider rather than a local stand-in.
- Log shipping beyond Docker's own log files.
- A test of the server's own security: the steps under "Secure the server first" are
  written, not tried.
- Running it on a rented server. When it runs there, this page's status line
  changes and the gaps above get answers.
