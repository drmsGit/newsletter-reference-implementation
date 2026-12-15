---
id: TASK-428
title: >-
  Web Push intake: a browser subscription becomes a push address with its own
  consent grant
status: To Do
assignee: []
created_date: '2026-12-15T09:49:17Z'
updated_date: '2026-12-15T12:26:09Z'
labels:
  - backend
milestone: m-3
dependencies:
  - TASK-426
type: feature
ordinal: 203060
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
**Why this exists.** A browser that says yes to notifications produces a `PushSubscription` (`{endpoint, keys: {p256dh, auth}}`). Nothing in the platform can receive one today. Push addresses only arrive through the CRM recipient sync, which writes a scalar through `_upsert_address` (`backend/app/recipients/service.py:350-389`) and has no place for the keys. Recipient creation is email-shaped and grants email consent by default (ADR-167 lines 146-157, as found in the 2026-12-15 sweep). [[ADR-167 — Anonymous Push Recipients Originate in the Source System]] point 2 currently forbids a "push-specific" intake. The Web Push ADR task this depends on decides whether, and how, that changes. The recommendation is a server-to-server endpoint called by the website's backend with an ADR-166 integration credential and a per-brand permission, the pattern [[ADR-203 — Double Opt-In Is a Server-to-Server Signup, a Guest Entry and a Self-Confirming Page]] set for email signup. This task builds whatever that ADR decides.

**What it has to cover, whatever the route:**
- the subscription stored as an `AddressabilityDB` row on the `push` channel (`backend/app/recipients/db_models.py:103-146`), deduplicated by endpoint, so a re-subscribe from the same browser updates the row instead of adding another and a previously expired row comes back `active`;
- the push consent grant written as its own (brand, `push`, marketing) event, since ADR-163 point 5 says it is never inferred from an email grant, with the proof the ADR names;
- an unsubscribe call (the browser's `PushSubscription.unsubscribe()` on the site) that marks the row, not deletes it, per ADR-163 point 2;
- the VAPID public key made available to the website, in whatever form the ADR decides (config served to the website's backend, or a build-time value).

ADR-203's own endpoint is not reused. It can do nothing but send the brand's confirmation mail (point 1), and that is deliberate, as task-410's spam-relay concern explains. Limits for this endpoint follow task-410's approach. If task-409's endpoint, credential and permission plumbing exists by then, reuse it.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A subscription sent through the route the ADR decides is stored as one push address per endpoint, and repeating it updates rather than duplicates
- [ ] #2 Subscribing writes a push opt-in consent event for the brand with the proof the ADR names; an email grant never counts as one
- [ ] #3 Unsubscribing marks the address and leaves its history intact
- [ ] #4 The website can obtain the VAPID public key without access to the private key
- [ ] #5 The endpoint refuses callers without the per-brand permission and is covered by tests for new, repeated, expired-then-renewed and unsubscribed subscriptions
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-15, the user chose the server-to-server route (see task-426's notes).

2026-12-15: ADR-205 accepted. The known-person path (the website names a person it knows by email or CRM id) can be built now. Push from visitors the platform does not know waits on task-430 (an email-less create in the CRM contract, ADR-202 addendum).
<!-- SECTION:NOTES:END -->
