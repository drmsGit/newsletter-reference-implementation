---
type: adr
status: accepted
topic:
  - architecture
  - crm
  - integration
  - consent
created: 2026-12-13
modified: 2026-12-25
source:
  - "Double opt-in and CRM adapter interview (task-324, 2026-12-12 – 13)"
depends_on:
  - "[[ADR-100 — Provider Layer as Send and Feedback Adapter]]"
  - "[[ADR-101 — Provider Capabilities Are Explicit]]"
  - "[[ADR-120 — CRM as Customer Source of Truth]]"
  - "[[ADR-126 — Maintain Local Recipient Projection]]"
  - "[[ADR-152 — Secret and Credential Handling]]"
  - "[[ADR-166 — Inbound Machine Callers Are Authenticated Principals]]"
  - "[[ADR-167 — Anonymous Push Recipients Originate in the Source System]]"
  - "[[ADR-169 — Operational Flows Are Sequenced Variants, Not a Canvas]]"
enables:
  - "[[ADR-203 — Double Opt-In Is a Server-to-Server Signup, a Guest Entry and a Self-Confirming Page]]"
---

## Status
Accepted

## Context

[[ADR-120 — CRM as Customer Source of Truth]] makes the CRM the owner of
identity and consent. [[ADR-126 — Maintain Local Recipient Projection]] and
[[ADR-167 — Anonymous Push Recipients Originate in the Source System]] require
every recipient to have an external owner. The code enforces this:
`recipients.external_id` is NOT NULL and UNIQUE, and the only path that creates
a recipient is an upsert keyed on it. The platform never creates a final person
itself.

Today data flows only one way. A CRM pushes into the platform
(`sync_consent_from_crm` in `backend/app/recipients/service.py`), and the
platform makes no outgoing call to any CRM. Its only outgoing calls go to the
send provider and the AI provider.

Two pieces of work need a path the other way. Double opt-in
([[ADR-203 — Double Opt-In Is a Server-to-Server Signup, a Guest Entry and a Self-Confirming Page]],
decided in the same interview) has to create a person in the CRM and record the
confirmation there. Passing consent changes made in the platform back to the
CRM (task-135, task-128) has to write to the CRM as well.

A research comparison of 14 CRMs, kept as a gitignored business draft, shaped
how that path is built. Few CRM webhooks can send a custom body and custom
headers. None of them delivers its calls reliably: Twenty never retries a failed
webhook, and a Twenty workflow step retries at most 3 times within about 20
seconds; Odoo and Dolibarr never retry; Pipedrive drops events. A design that
trusts the CRM's own calls to arrive would lose changes, so the platform has to
catch up on its own schedule, and its own calls to the CRM have to survive the
CRM being down.

## Decision

### 1. Every installation needs a CRM

The platform is not a CRM-light and never becomes one. An installation without a
CRM is not a supported configuration. The playbook states the minimum CRM an
installation needs. The project's own install runs a small self-hosted CRM next
to the platform.

### 2. The CRM sits behind an adapter contract

The CRM is reached through an adapter, in the same pattern as the send provider
layer ([[ADR-100 — Provider Layer as Send and Feedback Adapter]],
[[ADR-101 — Provider Capabilities Are Explicit]]): one adapter per CRM, a mock
adapter, and one real adapter to start with.

The contract holds only what is needed now:

- **a. Find or create a person by email**, with pass-through fields from a
  signup. It returns the CRM's person ID. That ID becomes the recipient's
  `external_id` once the person arrives through the sync; the platform does not
  create the recipient from the call's return value.
- **b. Write a consent**: status, source, timestamp and the platform's consent
  event ID.
- **c. List the people changed since a given time.**
- **d. Optional: a receiver for the CRM's own signed webhooks** (way B in point 3).

Deliberately not in the contract: writing arbitrary attributes into the CRM. The
platform does not maintain customer data
([[ADR-126 — Maintain Local Recipient Projection]]); the pass-through fields at
creation cover what a signup needs.

### 3. A CRM's own changes reach the platform in one of two ways

- **A, the default.** A workflow in the CRM calls the platform's existing
  endpoints with an integration credential
  ([[ADR-166 — Inbound Machine Callers Are Authenticated Principals]]). There is
  no platform code per CRM. The installer configures the workflow in the CRM.
- **B, optional.** A receiver inside that CRM's adapter checks the CRM's
  signature and translates the CRM's own webhook body. This is the pattern the
  platform already uses for send providers, which cannot hold a credential the
  platform issued (ADR-166 point 6). It is built only for a CRM that cannot do A.

### 4. A scheduled catch-up

Every adapter must be able to list the people changed since a given time
(contract item c). This is a hard requirement for an adapter, not an optional
capability.

The platform runs a catch-up on a schedule: nightly by default, adjustable per
installation. It applies the changes through the same path a normal sync uses,
keyed on the CRM's ID, so a change that arrives twice — once by webhook, once by
catch-up — does no harm.

The catch-up only brings the platform up to date. It never deletes; erasure is
task-411. The monitoring page shows when the last catch-up ran and how many
changes it found.

### 5. An outbox for every call the platform owes a CRM

Every outgoing call to a CRM is written to an outbox in the same transaction as
the consent event it follows from. A background worker sends it. A failed call
is retried with growing gaps for up to 3 days, adjustable per installation.

Every call is safe to repeat: finding or creating a person is keyed on the
email, and a consent write carries the platform's consent event ID.

A call that still fails after the last retry shows in monitoring as failed, with
a "try again" action. It is never dropped silently.

### 6. Credentials come from the environment, and there is no request builder

A CRM adapter's credentials come from the environment only
([[ADR-152 — Secret and Credential Handling]]). There is no screen for building
outgoing API calls. A CRM integration is developer work. A request builder a
manager could assemble calls in would bring back the canvas that
[[ADR-169 — Operational Flows Are Sequenced Variants, Not a Canvas]] rejected.

### 7. The first real adapter is Twenty, self-hosted

The first real adapter is for Twenty, self-hosted, alongside the mock adapter.
EspoCRM is the runner-up should Twenty fail later.

Twenty passed checks on a scratch install on 2026-12-13:

- find-or-create by email, case-insensitive, without creating duplicates;
- consent fields created through its API;
- a "changed since" filter for listing people;
- a workflow that watches only the consent field and sends the platform's own
  body and headers (`Authorization: Bearer …`, `X-Brand`, values taken from the
  person).

Two installation facts follow, and both belong in the installation how-to:

- To call the platform on the same host, Twenty needs
  `OUTBOUND_HTTP_ALLOWED_INTERNAL_HOSTS` set to the platform's host name. It
  blocks internal addresses by default.
- The consent workflow cannot be created by script with an API key. An installer
  builds it in Twenty's UI, which takes about five minutes.

## Consequences

### Positive

- The positioning's claim that the platform's seams sit behind written contracts
  now covers a third seam, next to the send provider and the AI provider.
- Any CRM that meets the minimum can be connected by writing one adapter; the
  rest of the platform does not change.
- Nothing is lost when the CRM is down. Outgoing calls wait in the outbox and are
  retried; incoming changes a webhook missed are picked up by the catch-up.
- Every call in both directions is safe to repeat, so retries and overlaps
  between webhook and catch-up cannot create duplicates.
- Way A needs no platform code per CRM; it reuses the integration credentials of
  [[ADR-166 — Inbound Machine Callers Are Authenticated Principals]].

### Negative

- The platform gains a background worker and a schedule it did not have before.
  Both have to run, be monitored and be explained to an installer.
- The catch-up has a delay. A change a webhook missed arrives only with the next
  run, which is up to a day later on the default schedule.
- An installer must configure a workflow by hand in the CRM. For Twenty that
  cannot be scripted.
- Way B means code per CRM, for every CRM that cannot call the platform with its
  own body and headers.
- Every installation must run one more moving part: a CRM. An adopter who wanted
  to start with the platform alone cannot.

## Notes

- Twenty has its own "Campaigns" section, which was not examined. Which tool
  sends what, when both the CRM and the platform can send, must be stated in the
  playbook.
- The minimum CRM an installation needs (point 1) is to be written into the
  playbook; this record names the requirement and the contract, not the playbook
  text.
- The 14-CRM comparison is a gitignored business draft and is not linked from
  here.
- Contract item a returns the CRM's person ID, but the recipient is still created
  only by the sync's upsert keyed on `external_id`. The return value does not
  open a second creation path, which is what keeps ADR-126 and ADR-167 intact.

## Addendum 2026-12-25 — a person without an email is keyed on an ID the platform makes

Decided by the user on 2026-12-25, when the open decision tasks were gone through one by one. The queue task is task-430, which stays open until point 4 is checked. It fills the gap [[ADR-205 — Web Push Is the First Push Provider, Taken In Server to Server and Expired Per Address]] names: a visitor who only allows push has given no email, and contract item a finds a person by email.

**1. The platform makes a random ID for such a visitor.** It travels on the outbox entry and is stored on the CRM contact. A repeated call looks for that ID before it creates anyone, so a retry makes no duplicate. That keeps point 5's rule that every call is safe to repeat.

**2. It is an optional part of the contract.** A CRM that cannot hold a contact without an email is still supported. Push there works only for people the website can already name, and the setup check says so plainly.

**3. Merging stays with the CRM.** If the visitor later signs up by email, the CRM connects the two. [[ADR-167 — Anonymous Push Recipients Originate in the Source System]] point 4 already says so.

**4. Not checked yet:** whether self-hosted Twenty can create and find such a contact by that ID through its API.

Nothing above changes, and nothing is built.

## Related ADRs

### Depends On
- [[ADR-100 — Provider Layer as Send and Feedback Adapter]]
- [[ADR-101 — Provider Capabilities Are Explicit]]
- [[ADR-120 — CRM as Customer Source of Truth]]
- [[ADR-126 — Maintain Local Recipient Projection]]
- [[ADR-152 — Secret and Credential Handling]]
- [[ADR-166 — Inbound Machine Callers Are Authenticated Principals]]
- [[ADR-167 — Anonymous Push Recipients Originate in the Source System]]
- [[ADR-169 — Operational Flows Are Sequenced Variants, Not a Canvas]]

### Enables
- [[ADR-203 — Double Opt-In Is a Server-to-Server Signup, a Guest Entry and a Self-Confirming Page]]
