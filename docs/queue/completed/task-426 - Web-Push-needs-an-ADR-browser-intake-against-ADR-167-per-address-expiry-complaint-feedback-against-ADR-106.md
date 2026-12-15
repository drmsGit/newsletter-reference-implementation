---
id: TASK-426
title: >-
  Web Push needs an ADR: browser intake against ADR-167, per-address expiry,
  complaint feedback against ADR-106
status: Done
assignee: []
created_date: '2026-12-15T09:49:07Z'
updated_date: '2026-12-15T12:26:16Z'
labels:
  - needs-adr
  - backend
  - docs
milestone: m-3
dependencies: []
references:
  - docs/playbook-strategy.md
type: decision
ordinal: 203020
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
**Why this exists.** The user decided on 2026-12-13 that the push channel is proven by Web Push on the own website: the browser Push API, a service worker, and VAPID-signed requests. There is no native app, no APNs and no FCM setup (`docs/playbook-strategy.md` §5, entry "2026-12-13 — The push channel is proven by Web Push on the own website, not by an app"). That entry says no ADR is needed for the mechanism, because ADR-100, ADR-101 and ADR-105 already settle the provider as a send and feedback adapter. The final-design pass on 2026-12-15 confirmed that for the adapter itself. It also found five places where Web Push collides with Accepted ADRs, or falls between them. Each needs a recorded decision before any code is written, because the build tasks depend on the answers.

**1. Intake: how a browser subscription reaches the platform. This collides with ADR-167 point 2.** [[ADR-167 — Anonymous Push Recipients Originate in the Source System]] point 2 says an app install that wants push "becomes a contact in the source system first" and reaches the platform "through the ordinary recipient sync … There is no second intake path and no push-specific one." A Web Push subscription is created in the visitor's browser (`PushManager.subscribe()` returns `{endpoint, keys: {p256dh, auth}}`) and has to get to the platform somehow. There are three possible routes:
- (a) Browser → website backend → CRM → recipient sync. This complies with ADR-167 as written. But it is the lag the user rejected for double opt-in on 2026-12-13 (decision log point 3: "website → CRM → platform lags"). It also needs the CRM (Twenty, ADR-202) to hold a push subscription, which is not on the minimum-CRM list.
- (b) Browser → website backend → a server-to-server platform endpoint, called with an ADR-166 integration credential. This is the ADR-203 pattern: [[ADR-203 — Double Opt-In Is a Server-to-Server Signup, a Guest Entry and a Self-Confirming Page]] point 2 says "It is never called from a browser". ADR-203's endpoint itself does not fit, because it can only send the email confirmation mail (point 1).
- (c) Browser → a public platform endpoint directly. This needs CORS, abuse limits (task-410's concern), and an answer to who the subscriber is without a CRM `external_id`.
Route (b) is the recommendation. It mirrors ADR-203's reasoning and keeps the machine key off the browser. It still contradicts ADR-167 point 2's "no push-specific" intake, so it needs a new ADR that supersedes or narrows ADR-167 point 2, and it has to say how the person gets an `external_id` (ADR-126 requires one; ADR-167 point 1). Two cases need an answer: an existing subscriber, where the website knows their email, and an anonymous visitor who only wants push. Supersessions are rare (ADR-165, ADR-186), so this one should be named out loud.

**2. Address shape, and what the addressed interface hands the adapter.** [[ADR-163 — Per-Channel Consent and Addressability]] point 2 puts every address in `AddressabilityDB.value` as JSON (`backend/app/recipients/db_models.py:103-146`). The comment at `db_models.py:126-127` documents push as `{"token": …, "platform": "apns"}`, and the demo seeds `{"token": "grathaus-device-NNNN", "platform": "apns"|"fcm"}` (`backend/app/demo/people.py:114-116`). `ADDRESS_KEYS` maps `push` to `token` (`backend/app/recipients/consent.py:510-513`). `resolve_send_addresses` turns each row into one scalar string (`consent.py:576-600`). The provider interface is `send(address: str, artifact)` (`backend/app/delivery/providers/base.py:71-73`). A Web Push subscription has no single scalar: the adapter needs the endpoint and both keys. A shape that keeps everything else working is `{"token": <endpoint URL>, "platform": "webpush", "p256dh": …, "auth": …}`. The endpoint stays the identity, which search (`backend/app/recipients/search.py:78-80`), dedupe and the 404/410 all refer to, and `platform` is the discriminator ADR-163's shape already has. The ADR must then decide how the keys reach the adapter:
- either `send` takes the whole address value instead of a string, which widens ADR-161 point 1's addressed interface (`letter` will need the same, since a postal address has no scalar either; see the comment at `consent.py:498-509`);
- or the adapter is handed the address row id and looks the keys up itself.
It must also say how a `push` row whose `platform` this provider cannot carry is treated (APNs and FCM tokens next to Web Push subscriptions on one channel), since ADR-101 and ADR-161 declare capabilities per provider, not per platform.

**3. Fan-out is decided but not built.** ADR-163 point 11 and ADR-167 say push buzzes every live token, and `addresses_for` documents itself as the fan-out reader (`consent.py:455-477`). The send path uses neither. The exclusion stack resolves one address per recipient (`backend/app/delivery/exclusion.py:148`), and the loop calls `provider.send(gate.addresses[recipient_id], …)` once per execution (`backend/app/delivery/service.py:1474`, `:1485`). The idempotency key is per execution (`service.py:1481-1483`), and so is `provider_message_id`, which is unique on the execution. The ADR must say how one execution records several deliveries:
- whether the per-address results live in `delivery_record`;
- what counts as sent (at least one accepted?);
- how `uncertain` (task-327 and task-318: never resend) combines across addresses;
- whether the idempotency key becomes per address. Web Push has no idempotency header, so a retry may duplicate; the `Topic` header only collapses undelivered messages.

**4. Expiry: a 404/410 marks the address, not the person. This sits apart from ADR-195.** A push service answers a send synchronously. HTTP 404 or 410 means the subscription is gone (the user revoked permission, cleared site data, or it expired). ADR-164 (around line 91) already expects push non-delivery "as an API response to the send". ADR-195's provider suppression (`suppress_recipient`, `backend/app/recipients/service.py:39-83`; read by `provider_suppressed_filter`, `consent.py:615-632`; stage 3 at `exclusion.py:231-254`) writes a `source="provider"` opt-out on the recipient's whole (brand, channel) cell. With fan-out, one dead browser would silence every other device that person has. The recommendation is to set `AddressabilityDB.status = "expired"` on that row instead. ADR-163 point 2 made the status column for exactly this, and ADR-167's Notes point to "point 2's mark-invalid path". The recipient then drops out at stage 1 (addressability) once no active subscription is left, with no consent event written. This is the half task-59 found missing. The ADR should record it as the push reading of ADR-195, with the reason it is not ADR-195's mechanism, and define which other statuses are retried (429 and 5xx) or failed outright (400 and 413, which are our fault).

**5. Complaint feedback: ADR-106 makes it mandatory, and Web Push has none.** [[ADR-106 — Bounce and Complaint Feedback Is Mandatory]] requires bounce and complaint feedback from every production provider. ADR-101 (lines 94-100) says a provider without them should not carry marketing sends, though nothing enforces that yet (lines 102-107). Web Push has a bounce equivalent (404/410) and no complaint. The closest signal is that revoking permission in the browser makes the next send come back 410. The ADR must say whether the 410 counts as both bounce and complaint for Web Push, so the provider declares both and stays marketing-eligible, or whether ADR-106 gets a dated addendum that exempts it.

**Also to settle in the same record:**
- **Consent proof.** ADR-163 point 5 says per-channel consent is captured, never inferred, and an absent grant fails closed. The ADR must say whether the browser's permission grant plus the soft ask's wording counts as the (brand, push, marketing) opt-in event, and what proof is kept. ADR-203's proof model covers email only.
- **The VAPID public key.** The private key is an outbound credential and lives in the environment, like `RESEND_API_KEY` ([[ADR-152 — Secret and Credential Handling]]; `backend/app/delivery/providers/resend.py:42`). The public key (the `applicationServerKey`) has to reach the browser, and no ADR covers exposing it.
- **Clicks.** A notification click arrives through the service worker's `notificationclick`. The push module's `push_link` field (`storage/modules/push/notification.json`) can carry a tracked link the way an email does. ADR-182 point 4's `click_content_attribution` is declared per provider.

Take the ADR number from `ls docs/architecture/ADR/`. ADR-203 was the highest on 2026-12-15. Write it with the adr-author agent once the user has decided the points above.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 An ADR, numbered from the directory, records the intake route of a browser subscription and states whether it supersedes or narrows ADR-167 point 2
- [x] #2 The ADR fixes the push address shape for a Web Push subscription and how the endpoint and keys reach the adapter through the addressed interface
- [x] #3 The ADR states how one delivery execution records a fan-out to several subscriptions, including what counts as sent and how uncertain combines
- [x] #4 The ADR states that HTTP 404/410 marks that address expired rather than writing a provider suppression, and which other push-service statuses retry or fail
- [x] #5 The ADR settles how Web Push meets ADR-106's complaint requirement, or appends a dated addendum to ADR-106
- [x] #6 The ADR names the push consent proof and how the VAPID public key reaches the browser
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-15, the user decided the intake route: server-to-server (route b). The website's backend forwards the browser subscription to a platform endpoint with an ADR-166 integration credential, like ADR-203. The ADR therefore narrows or supersedes ADR-167 point 2; that choice and points 2-5 are still to be written up.

2026-12-15: drafted as [[ADR-205 — Web Push Is the First Push Provider, Taken In Server to Server and Expired Per Address]] (Proposed). Point 1 is the user's decision; points 2-7 are the design-pass recommendations awaiting the user's review. The draft also found that ADR-202's find-or-create by email does not cover an email-less push-only contact (ADR-202 addendum likely), and corrected some line citations in this task: suppress_recipient is service.py:39-98, the address lookup is delivery/service.py:1469, addresses_for is consent.py:456-478. After acceptance: dated addendum to ADR-167 (and ADR-106 if the user prefers that over point 6's reading).

2026-12-15, the user decided point 6 of ADR-205: keep the 410 reading (Web Push meets ADR-106 through the synchronous 404/410); no ADR-106 addendum. Points 2-5 and 7 still await review; ADR-205 stays Proposed.

2026-12-15: renumbered from ADR-204 to ADR-205. ADR-204 was taken on the other machine the same day by the system-mail record (task-123), which reached origin first.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Recorded as [[ADR-205 — Web Push Is the First Push Provider, Taken In Server to Server and Expired Per Address]], accepted by the user 2026-12-15. Point 1 is the intake route: server to server from the website's backend, narrowing ADR-167 point 2 for Web Push only. ADR-167 now carries a dated addendum (2026-12-15). Point 2: a subscription is a push row {token: endpoint, platform: webpush, p256dh, auth}. Point 3: send() receives the whole address value, and providers declare the push platforms they carry. Point 4: one execution per recipient, one call per address, with sent, uncertain and failed combined. Point 5: a 404 or 410 marks the address expired, with no ADR-195 suppression. Point 6: the 410 meets ADR-106, and ADR-106 gets no addendum. Point 7: push opt-in proof without IP; VAPID keys from the environment, the public key handed to the website. Open follow-up, not created: ADR-202's find-or-create by email does not cover an email-less push-only contact (an addendum, and a check that Twenty can hold one). task-427 and task-428 are now unblocked; task-429 also waits on task-418.
<!-- SECTION:FINAL_SUMMARY:END -->
