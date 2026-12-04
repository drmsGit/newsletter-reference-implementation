---
type: reference
status: draft
created: 2026-12-03
---

# How an installation and an implementation go — a sketch

Written for task-374. It answers two questions from the pilot call of
2026-12-01 ([[DEMO-2026-12-01]]): **where does our data live**, and **how much
work is this for our IT**. It is also the outline the intake document
(task-420) grows from, and what the Q2 2027 talk with the client's IT about
self-hosting starts from ([[ROADMAP-2027]]).

> **Read this first: nothing here has been run as a real installation yet.**
> The only install so far is the demo machine of 2026-12-01: a Mac mini
> behind a tunnel. The reference deployment ([[reference-deployment]]) is
> designed, not operated; running it is task-347 (January–February 2027).
> What this page says about the **application** is checked against the code
> as of 2026-12-03. What it says about the **box around it** is a design.
> Every duration is **an estimate**, to be replaced by measured figures once
> the own install has been run.

Client-specific integration is not described here. Triggers from the CDP,
push and in-app through the client's provider, and the two-way data exchange
with the CDP belong to the implementation project
(`playbook-strategy.md` §5, 2026-12-01, point 3). This page only says where
they plug in.

---

## 1. The shape in one paragraph

**One installation per company, with its brands inside it.** The company
hosts it itself from day one. We never host an instance for a client, so we
never become their processor (§5, 2026-12-01, point 2). An installation is
three parts:

- a reverse proxy the company already runs;
- one application process (Python, FastAPI) that serves the API, the manager
  app, the unsubscribe pages and the provider webhook;
- one PostgreSQL 16 database.

Secrets reach the application only through the process environment, filled
by whatever the company already uses: Compose secrets, systemd, Kubernetes,
a vault ([[ADR-152 — Secret and Credential Handling]]). The full design,
with every environment variable, is in [[reference-deployment]].

## 2. Where the data lives

**Everything is in the company's own PostgreSQL database**, except image
files, which sit on the same server's disk (`storage/assets/<brand>/`, or
wherever `ASSETS_DIR` points). There is no second database, no cache holding
personal data, and no service of ours that the installation calls home to.

| What | Where | Notes |
|---|---|---|
| **People (recipients)** | `recipients`, `recipient_addresses` | The CRM id (`external_id`), language, first and last name, gender, status, free CRM attributes as JSON, and one address per channel. A **projection** of the CRM, not a master: the CRM or CDP owns the person ([[ADR-120 — CRM as Customer Source of Truth]]). Which further fields to store is task-294. |
| **Consent evidence** | `consent_events`, `consent_sync_logs` | Every opt-in and opt-out, per brand, channel and purpose, with its source. Checked again for every recipient at send time. |
| **What each person was sent** | `send_instances`, `delivery_executions`, `snapshots` | Per delivery: what content and which picks that reader got, the unsubscribe token, when it was sent. |
| **Engagement** | `engagement_events`, `signal_contributions` | Opens, clicks, bounces and complaints from the provider's signed webhook. Clicks become interest scores per category that fade over time. |
| **Content and campaigns** | `content_*`, `categories`, `campaigns`, `variants`, `decision_*`, `brand_profiles`, … | No personal data. |
| **Images** | `assets` table plus files on disk | Served publicly from an unguessable path, so mail clients can show them ([[ADR-197 — Images Are Brand Assets, Served Publicly From an Unguessable Path]]). |
| **Who did what** | `audit_events` | Append-only: who fired a send, who changed consent or a setting ([[ADR-153 — Audit and Accountability]]). |
| **Users, roles, integration keys, sessions** | `users`, `roles`, `integrations`, `auth_sessions`, … | Sessions and keys are stored as hashes. |

**Not stored:** purchase, order, service and product data. The CRM or CDP
keeps those. If audience rules ever need them, which fields are carried over
or pulled is decided in task-294.

**What leaves the box**, and nothing else:

- **The email provider** (Resend today; the provider is swappable,
  [[how-to-swap-send-provider]]) receives, per message: the reader's address,
  the subject, the rendered email and the unsubscribe headers. That makes it
  the company's processor for sending, as with any email service.
- **The AI provider** (Anthropic, only if the company switches AI on; the
  default is a mock that sends nothing anywhere) receives only the prompt:
  content text to draft, translate or categorise. No recipient data is sent
  to it.

**Backups are part of compliance, not only of operations.** Consent evidence
and the audit log live in the database. A backup nobody has restored is not
a backup.

### What is not built yet on the data side

| Gap | Task | When |
|---|---|---|
| Deletion and retention policy: how long sends, events and logs are kept | task-136 | Jan–Feb 2027 |
| Erasing a person on request. Designed: full erasure is the default ([[ADR-154 — Erasure and Retention]]). Nothing builds it yet. | task-411 | Mar–Apr 2027 |
| A tested backup and restore | task-347 | Jan–Feb 2027 |
| Which CRM fields are stored and how audience rules use them | task-294, task-422 | Jan–Apr 2027 |

## 3. The installation: what IT does

**Who:** someone at the company, or at its hosting partner, who already runs
Linux servers, a reverse proxy and PostgreSQL. No special skills beyond that.

| Step | What it involves | Today | Estimate once task-347 is done |
|---|---|---|---|
| 1. A server | One Linux VM. Size is set by the benchmark (task-106, Mar–Apr 2027). | — | an hour |
| 2. PostgreSQL 16 | Their own, or a managed one, with backups. | Compose file for development only | half a day |
| 3. The application | Today: Python 3.14 and Node 24, install from the hash-locked requirements, build the manager app, run one `uvicorn` process. No container image or install script yet (task-347). | **manual** | half a day with the image |
| 4. Proxy and TLS | Forward one https address to the app. The address must be **a domain the company owns**: every email carries unsubscribe links to it for good. | design only | an hour or two |
| 5. Environment and secrets | About ten variables ([[reference-deployment]] § The environment). | built | an hour |
| 6. Sending domain | SPF, DKIM and DMARC at the DNS, the webhook URL entered at the provider, click tracking on (task-412). | not done for a real domain yet | half a day, plus DNS waiting time |
| 7. System mail | Sign-in codes go out by email, preferably from their own subdomain (task-123, task-76). | works through Resend in the demo | an hour |
| 8. Scheduled sends | A cron job or n8n calls `POST /delivery/process-due` once per brand on an interval. The platform has no scheduler of its own. | built | an hour |
| 9. First start | Creates the schema, the default brand and the first administrator (`INITIAL_ADMIN_EMAIL`). | built | minutes |
| 10. Operations | Health checks, log shipping, monitoring, backup and restore tested once. | **not built** (task-347) | a day |
| 11. Updates | Apply a new release: migrations are applied by a person (`scripts/migrate.py --apply`), and the app refuses to start while one is pending ([[ADR-181 — A Database Records Which Migrations It Has Had]]). Browser tests of the core flow let IT check an upgrade (task-302). | migrations built, tests not | an hour per release |

**Rough total for IT: two to four working days for the first install**,
spread over a week or two because of DNS and internal approvals. After that,
the ongoing load is roughly an hour per release plus normal server care.
This is an estimate until task-347 has been run.

**Known gaps a client's IT will notice today**, all on the roadmap for
January–April 2027:

- No container image, no install script, no health endpoint (task-347).
- The first start always adds three sample content records and three
  categories. There is no clean empty start yet. They can be deleted.
- No benchmark at 10k–100k recipients yet (task-106). Sends run inside the
  HTTP request with no worker (task-363, task-127).
- Supply-chain review of the less-known packages (task-238).

**Two optional seams** for larger IT departments, both designed but not
built: an API gateway in front, for rate limits per integration key, IP
allowlists and a WAF; and an egress proxy behind, for allowlisting the two
outbound hosts. Both are described in [[reference-deployment]].

## 4. The implementation: from an empty install to the first send

An implementation is a project with the marketing team, not an IT task. It
starts from the **intake document** (task-420), which the company fills in
beforehand. An AI setup session can then work through it (task-421),
changing only the installation's seams so the company keeps taking upgrades
([[ADR-201 — An Adopter's Setup Session Changes Only the Installation's Seams]],
proposed). Without an AI, IT works through the same document.

| Step | What happens | Who | How, today | Estimate |
|---|---|---|---|---|
| 1. Intake | Brands, languages, channels, consent purposes, which CRM fields are needed, who has which role. | Marketing lead, with us or the agency | the intake document (task-420, not written yet) | 1–2 workshops |
| 2. Brands and their look | One brand per real brand. Brand profiles carry colours, fonts, button shape, legal footer, salutations. | Marketing or the agency's designer | manager app (Settings → Brands, Brand profiles) or API | 1–3 days per brand |
| 3. Users and roles | Who may write, approve, send, per brand. | Marketing lead | manager app (Settings → People, Roles) | an hour |
| 4. Content catalogue | The records that emails are built from: texts, images, categories. | Editors | manager app, AI drafting from a source, or a CSV import script for the default brand only | depends on volume; days to weeks |
| 5. People and consent from the CRM or CDP | Create or update each person and assert their consent, through an integration key. | The company's CRM or CDP team, or the agency | API: `POST /recipients/`, `POST /recipients/{id}/consent`, one person per call. **No bulk import yet.** | part of the client-specific integration |
| 6. Integration keys | One key per system (CDP, n8n, shop), each with its own permissions per brand and its own **unattended-send ceiling**: above it, a person approves first ([[ADR-166 — Inbound Machine Callers Are Authenticated Principals]]). | IT and marketing lead | manager app (Settings → Integrations) | an hour |
| 7. Audiences | Rule-based groups: language, interest categories, engagement. Groups can also be filled from outside. | Marketing | manager app | a day |
| 8. Automated sends | What the CDP triggers, and when. See [[JOURNEYS-AND-TRIGGERS]]. | CDP team, marketing | API plus the CDP or n8n | part of the client-specific integration |
| 9. First send | A test send to the team, then a small real group, then the list. Check delivery and clicks come back. | Marketing, with IT watching | manager app | a day |

**Rough total: six to twelve weeks of calendar time** from the intake to
the first real send for a multi-brand company. Most of it is content, brand
profiles and the CRM or CDP integration, not the installation. The
integration is the part with the widest range: it depends on what the CDP
can already send out and on the client's team.

## 5. Who does what

| Role | Part |
|---|---|
| **The company's IT** (or hosting partner) | The installation, its domain and DNS, secrets, backups, updates, security checks on the deployed version ([[reference-deployment]] § What the adopter is responsible for). |
| **The company's CRM or CDP team** | Getting people, consent and triggers in through integration keys. |
| **Marketing** | Brands, content, audiences, sends, approvals. |
| **An agency** (optional) | Any of the above by contract: design of brand profiles, content, the integration. |
| **Us** | The reference and its releases, the intake document, the playbook. We maintain the reference, not the company's copy. |

## 6. What this sketch still owes

- Measured durations, from the own install (task-347) and the pilot.
- The licence the company installs under (task-313).
- Server size from the benchmark (task-106).
- The intake document itself (task-420).
