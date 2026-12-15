---
id: TASK-428
title: >-
  Web Push intake: a browser subscription becomes a push address with its own
  consent grant
status: Done
assignee: []
created_date: '2026-12-15T09:49:17Z'
updated_date: '2026-12-15T12:58:45Z'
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
- [x] #1 A subscription sent through the route the ADR decides is stored as one push address per endpoint, and repeating it updates rather than duplicates
- [x] #2 Subscribing writes a push opt-in consent event for the brand with the proof the ADR names; an email grant never counts as one
- [x] #3 Unsubscribing marks the address and leaves its history intact
- [x] #4 The website can obtain the VAPID public key without access to the private key
- [x] #5 The endpoint refuses callers without the per-brand permission and is covered by tests for new, repeated, expired-then-renewed and unsubscribed subscriptions
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Final-design pass 2026-12-15, built to ADR-205 points 1, 2 and 7. Known people only; unknown visitors wait on task-430.
1. Permission `recipients.push_subscribe` (permissions.py), brand-scoped: it writes consent events, which carry a brand. Admin gets it through ensure_builtin_roles; Manager does not (no UI surface, machine callers only, like recipients.consent).
2. Routes in recipients/router.py, policy rows above the broad `/recipients/` prefix: POST /recipients/push-subscriptions (subscribe), POST /recipients/push-subscriptions/unsubscribe, GET /recipients/push-subscriptions/vapid-public-key (in MACHINE_READS under the same permission). Server to server only; the brand is the working brand (X-Brand), as for the consent route.
3. Service app/recipients/push.py: find the person by external_id, or by an active email address (several people sharing it -> 409, none -> 404 that says the person must exist in the CRM first). Validate the subscription: https endpoint, p256dh a 65-byte P-256 point, auth 16 bytes.
4. Address: one push row per endpoint, value {token: endpoint, platform: webpush, p256dh, auth} (ADR-205 pt 2). A repeat updates keys and sets active. An endpoint held by another person moves: their row is marked invalid, never deleted (ADR-163 pt 2).
5. Consent: a (brand, push, marketing) opted_in event with source "web_push", written only when the latest push consent is not already opted_in; the note carries the soft-ask wording version, the audit row names the integration (actor_of), the event its time. No IP (ADR-205 pt 7, ADR-203 pt 10).
6. Unsubscribe marks the row expired, writes no opt-out: other devices keep their push, the same reading as a 410 (ADR-205 pt 5).
7. VAPID public key from the environment; 503 when unset.
8. Tests: new, repeated, moved, expired-then-renewed, unsubscribed, unknown person, ambiguous email, invalid keys, permission refusal, key endpoint. Regenerate schema.d.ts from the exported schema if the tooling allows without a server on :8000.
Not built: task-410 limits; unknown-visitor intake (task-430).
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-15, the user chose the server-to-server route (see task-426's notes).

2026-12-15: ADR-205 accepted. The known-person path (the website names a person it knows by email or CRM id) can be built now. Push from visitors the platform does not know waits on task-430 (an email-less create in the CRM contract, ADR-202 addendum).

2026-12-15: built as planned. tests/test_push_intake.py (16, through the JSON API with an integration credential): new, by email (case-insensitive), repeated endpoint, second device without a second consent, expired-then-renewed, a browser moving to another person (old row invalid), re-grant after an opt-out, unsubscribe (expired, no opt-out, other device untouched, unknown endpoint harmless), unknown person 404, shared email 409, both/neither name 422, three undeliverable subscriptions 422, recipients.manage alone 403, public key 200 / 503. test_permission_split.py updated for the nineteenth key. Full suite 2354 passed, ruff clean. schema.d.ts regenerated from the exported schema (additions only). Not built: task-410 limits; unknown visitors (task-430).
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
A browser's Web Push subscription now reaches the platform server to server (ADR-205 points 1, 2, 7). POST /recipients/push-subscriptions, called by the website's backend with an integration holding the new brand-scoped permission recipients.push_subscribe, finds the person by CRM id or email, stores one push address per endpoint ({token, platform: webpush, p256dh, auth}) and writes a push opt-in (source web_push, soft-ask wording in the note, the integration in the audit row) only when the latest push consent is not already a grant. POST /recipients/push-subscriptions/unsubscribe marks the address expired without an opt-out. GET /recipients/push-subscriptions/vapid-public-key hands out the key. Unknown visitors get 404 until task-430; no rate limits yet (task-410).
<!-- SECTION:FINAL_SUMMARY:END -->
