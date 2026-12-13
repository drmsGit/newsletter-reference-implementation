---
id: TASK-324
title: 'Double opt-in has no entry point: nothing in the platform receives a signup'
status: Done
assignee:
  - '@claude'
created_date: '2026-10-09T11:26:00Z'
updated_date: '2026-12-13 09:29'
labels:
  - needs-adr
  - backend
milestone: m-0
dependencies: []
type: decision
ordinal: 200500
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
**Decision: double opt-in has no entry point, because nothing in the platform receives a signup.** Split out of task-56 on 2026-10-09 by the user's decision in its interview (ADR-191, Decision point 1): unsubscribe was built first as the compliance gap, and double opt-in became its own task.

**What is already decided.** [[ADR-169 — Operational Flows Are Sequenced Variants, Not a Canvas]] point 1: double opt-in is a route, not a flow: a signed link, a confirmation page and a consent write. ADR-191's mechanics carry over: a per-message random token, a confirm page where only a POST writes, recipient-facing text kept in one place.

**What is not decided: where a signup comes from.** The CRM is the source of truth for who agreed ([[ADR-120 — CRM as Customer Source of Truth]]), and the platform has no signup form or public signup API. The options:
1. **A public signup endpoint** that a company's website form posts to (address, brand, channel and purpose). It creates or finds the recipient, records consent as pending, and sends the confirmation mail. Confirming writes opted_in with source "double_opt_in". The platform then holds consent the CRM did not assert, so it has to be relayed outward (task-135 / task-128).
2. **The CRM does double opt-in itself**, and the platform only receives the confirmed consent through the existing CRM sync. Then no route is needed here at all; ADR-169 point 1 still holds, with the route living in the CRM.
3. **Both**, depending on the company: the endpoint is optional.

**Also open:** which mail carries the confirmation (system mail, with its own transport, task-76, or the marketing provider); what a pending recipient may receive (nothing until confirmed); how long a confirmation link stays valid (unlike unsubscribe, a stale double opt-in link probably should expire); and abuse (a public endpoint that sends mail to any address is a spam relay unless it is rate-limited and sends only the confirmation).

Related: task-56 (unsubscribe, the other half), task-135 (suppression and the CRM relay), task-294 and task-119 (data-in).
<!-- SECTION:DESCRIPTION:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-10-11, the user set the November 2026 presentations as the focus (docs/business/PRESENTATIONS-2026-11.md): at least the decision on double opt-in is wanted before the presentations (the build is for the own project later). Moved to the head of the Needs-ADR range.

2026-12-01: tier A (must be done by summer 2027) in docs/business/ROADMAP-2027.md; ordinal and milestone set from its timeline.

2026-12-12, interview with the user (one question at a time). Not yet written as ADRs; two ADRs will be drafted by the adr-author agent once the CRM adapter interview is finished: one for double opt-in, one for the CRM adapter, the first citing the second.

DOUBLE OPT-IN, decided:
1. The website (or any system) calls a platform endpoint that sends only the confirmation mail; a general send-on-request API is out of scope for now (spam relay risk, task-410).
2. No completely different approach fits better: sending stays in the platform, where consent is checked and recorded.
3. The confirmation goes through the brand's sending, using its transactional profile (ADR-195 skips the opt-in check there), addressed to a guest entry, not a recipient record.
4. One 7-day clock, adjustable per installation, for the link and the guest entry; after it the guest is deleted and at most a dated, non-identifying not-confirmed remains.
5. Every installation needs a CRM; the platform never creates the final person (ADR-126, ADR-167, external_id NOT NULL). The own install runs a small self-hosted CRM, which becomes the first real CRM adapter. The playbook states the minimum CRM needed (we are not a CRM light).
6. Two ADRs: double opt-in, and the CRM adapter.
7. Server to server only: the website's backend calls with an integration credential (ADR-166) and a per-brand permission to request signups; limits per integration and per address are task-410's.
8. A signup carries four fixed fields (email, brand, language, purpose) and pass-through fields for the CRM, kept only on the guest entry, handed to the CRM adapter at creation, then deleted with the guest.
9. The click lands on a new per-brand website address setting; an optional return path is accepted only on the same domain (no open redirect).
10. One click as it feels to the person: the confirm page confirms by itself as it loads (most link scanners do not run scripts), with a Confirm button only when scripts are off. A reused link says you are already signed up; an expired one says the link ran out, sign up again on the website.
11. The proof keeps the request (when, which integration, brand, purpose), the confirmation mail (when, which text version) and the confirmation (when, automatic or by button). No IP address.
12. A repeat signup always gets the same neutral answer. Already opted in: no mail. Still waiting: a new mail replaces the old, the old link stops working, the clock restarts. Unsubscribed earlier: double opt-in again.
On the click the platform records the consent and redirects at once; it creates the person in the CRM afterwards through the CRM adapter with retries; the final profile comes back through the CRM sync.

CRM ADAPTER, decided:
A1. A CRM's own changes reach the platform two ways: A (default) a CRM workflow calls the existing endpoints with an integration key, no code per CRM; B (optional) a per-CRM receiver checks the CRM's signed webhook and translates it, built only where a CRM cannot do A.
A2. A scheduled catch-up (nightly by default, adjustable) reads people changed since T from every adapter (a hard requirement) and applies them through the normal sync path, keyed on the CRM's ID; it never deletes (erasure is task-411). Monitoring shows the last run and its count.
A3. An outbox for every call the platform owes a CRM, written in the same step as the consent, sent by a worker, retried with growing gaps for up to 3 days (adjustable); every call is safe to repeat (find or create by email; consent write carries the platform's event ID); a call that still fails shows in monitoring with try again.

OPEN, to continue: question 4, the contract and the first CRM. Proposed: find or create a person by email (with pass-through fields, returns the CRM ID); write a consent (status, source, timestamp, event ID); list people changed since T; optional webhook receiver; plus a mock adapter. Writing arbitrary attributes into the CRM is left out (ADR-126). Twenty named as intended first real CRM, adopted by a dated addendum only after three checks on a scratch install (reaching the platform on the same host, variables in its workflows, which field it matches when finding a person); EspoCRM is the runner-up.

Research: the CRM comparison (14 CRMs) and the minimum-CRM list are in the gitignored docs/business/decisions/crm-choice-and-minimum-crm.md, written by a side session; nothing in it is adopted.

Noted for a task of its own, not part of this one: the brand website address as the fallback when a content record has no link, with the editor still saying the link is missing.

2026-12-13: question 4 decided (the contract as proposed; the first real adapter is Twenty, self-hosted, plus the mock; Twenty passed the scratch-install checks the same day). Both ADRs written by the adr-author agent and reviewed against the interview: ADR-202 (the CRM adapter, outbox, catch-up) and ADR-203 (double opt-in). ADR-202 adds one clarification: the CRM ID returned by find-or-create does not create the recipient; only the sync's upsert does. Business positions logged in the playbook decision log 2026-12-13. The build is task-409.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Decided: a signup comes to the platform server to server and the platform sends the confirmation through the brand's transactional sending; the person is created in the CRM through a new CRM adapter with an outbox; every installation needs a CRM, Twenty self-hosted first. Recorded in ADR-202 and ADR-203 and the playbook decision log (2026-12-13); task-409 builds it.
<!-- SECTION:FINAL_SUMMARY:END -->
