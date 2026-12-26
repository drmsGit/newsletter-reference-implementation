---
id: TASK-427
title: >-
  Web Push delivery adapter: send to every live subscription, and a gone one
  marks its address expired
status: Done
assignee: []
created_date: '2026-12-15T09:49:17Z'
updated_date: '2026-12-15T12:49:17Z'
labels:
  - backend
milestone: m-3
dependencies:
  - TASK-426
type: feature
ordinal: 203040
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
**Why this exists.** Web Push is the first push provider that delivers for real (decision log, `docs/playbook-strategy.md` §5, 2026-12-13). Until now the push channel has only gone through `MockProvider`, which claims every channel and logs what it was handed (`backend/app/delivery/providers/mock.py:24-47`). The demo's push addresses are fictional tokens (`backend/app/demo/people.py:114-116`). This task is the outbound half plus its synchronous feedback. ADR-100 treats send and feedback as one adapter concept, which is why the dead-subscription handling that task-59 found missing (parked "until there is a real push provider") belongs here and not in a later task.

**Where it fits today.**
- Adapters subclass `DeliveryProvider` (`backend/app/delivery/providers/base.py:45-73`) and declare `channels`, `click_content_attribution` and `reaches_real_inboxes`.
- The factory has one `if` per provider (`backend/app/delivery/providers/factory.py:14-36`) and a second list for the picker (`factory.py:42-71`, where the `("mock", MockProvider), ("resend", ResendProvider)` tuple is duplicated). There is no separate registry, per the ADR-160 addendum.
- `ResendProvider` is the worked example to copy for error mapping. It never raises, it treats a connect error as safe to retry, and it treats a later `httpx.HTTPError` as `uncertain` (`backend/app/delivery/providers/resend.py:67-104`, task-327 and task-318).
- The push renderer returns `RenderedArtifact.fields` (`backend/app/rendering/renderers/push.py:49-105`). The fields are `push_title`, `push_body`, `push_image_url` and `push_link` (`storage/modules/push/notification.json`), and ADR-160 says the payload is about 4 KB. The adapter sends them as the encrypted JSON payload. The service worker on the website (the website task) maps them onto `showNotification`.
- The send loop's single-address path, which fan-out has to replace or extend: `backend/app/delivery/exclusion.py:148` and `backend/app/delivery/service.py:1474-1531`.

**Library.** `pywebpush` 2.5.0 is MPL-2.0, but it depends on `requests` and `aiohttp`, which the backend does not use (`backend/requirements.in`). Its two building blocks are `http-ece` 1.2.2 (MIT), which handles RFC 8291 aes128gcm payload encryption, and `py-vapid` 1.9.6 (MPL-2.0), which handles the RFC 8292 VAPID JWT. Both build only on `cryptography`. Used with the `httpx` the backend already has, they keep one HTTP client and let task-327's connect-versus-after-send distinction be reused unchanged. Licence: MPL-2.0 is file-level copyleft, so using the unmodified library as a dependency is compatible with the repository's Apache-2.0. No file of ours becomes MPL. Name it in `NOTICE`'s third-party notes if the lawyer check (task-313 follow-up) asks for a list. Pin it through `requirements.in` and `pip-compile` with hashes, like every other dependency.

**Credentials.** Per ADR-152, from the environment, never from the database or code: `VAPID_PRIVATE_KEY`, `VAPID_PUBLIC_KEY`, and `VAPID_SUBJECT` (a `mailto:` or `https:` contact that push services require). Unset, the adapter returns `success=False` with a message, the way Resend does for `RESEND_API_KEY`. Key generation is documented, not automated: one command in the deployment docs (task-347). Never read `.env` while building this.

The open design points (address shape, how the keys reach `send`, fan-out recording, 404/410 marking the address and not the person, ADR-106's complaint requirement) are decided in the Web Push ADR task this one depends on. Build to that ADR and hold the usual final-design pass first.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 A web push adapter is selectable only for the push channel, declares its capabilities in its own file, and the provider picker offers it for push variants
- [x] #2 A send encrypts the push fields as the payload and signs with VAPID keys read from the environment; with the keys unset it fails with a clear message and sends nothing
- [x] #3 A recipient with several active subscriptions gets the notification on each, recorded as the ADR decides
- [x] #4 A 404 or 410 from the push service marks that subscription expired and leaves the recipient consent history and other subscriptions untouched
- [x] #5 A connect failure is retryable and a lost answer after sending is recorded uncertain and never resent, as for Resend
- [x] #6 Tests cover success, gone subscription, unset keys, push-service errors and fan-out without any network call
- [x] #7 task-59 is closed by this work or updated to say what remains
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Final-design pass 2026-12-15, built to ADR-205. Shape mirrors the email (Resend) and AI (Claude) adapters: base contract + mock + one vendor file with env credentials over httpx + an explicit factory list.
1. Dependencies in their own commit (ADR-189): http-ece (MIT) and py-vapid (MPL-2.0) in backend/requirements.in, pip-compile --generate-hashes; brings cryptography (Apache-2.0 OR BSD-3).
2. base.py: send(address: dict, artifact) receives the stored address value (ADR-205 pt3); push_platforms: frozenset (empty = every platform, mock only) + carries(channel, value); SendResult.address_gone for a 404/410.
3. resend.py reads address["email"]; mock.py logs the address scalar, never keys. Callers that build an email by hand (test sends delivery/service.py:942 and :1016, sign-in code auth/service.py:685) pass {"email": to}.
4. webpush.py: VAPID_PRIVATE_KEY / VAPID_PUBLIC_KEY / VAPID_SUBJECT from env (ADR-152); payload = JSON of the push fields, encrypted aes128gcm (RFC 8291), VAPID JWT (RFC 8292); 201/202 accepted, 404/410 gone, 429/5xx failed-retryable, 400/401/403/413 failed (our fault), connect error failed, later HTTPError uncertain (task-327). Oversized payload refused before sending.
5. factory.py: one AVAILABLE_DELIVERY_PROVIDERS list like AVAILABLE_AI_PROVIDERS, used by get_provider and providers_for_channel (removes the duplicated tuple); label "web push (real)".
6. consent.py: FAN_OUT_CHANNELS = {"push"} beside ADDRESS_KEYS (the one place a channel's address shape is taught); resolve_send_targets(ids, channel, platforms) returns the rows to deliver to: all active carried rows on a fan-out channel, the resolved one otherwise. resolve_send_addresses stays for display/search.
7. exclusion.py stage 1 uses targets, takes optional platforms (send path passes the provider's); unaddressable reason names the platform when rows exist but none can be carried. ExclusionStackResult gains targets.
8. delivery/service.py send loop: one execution, one provider call per target; idempotency key gains the address id on fan-out channels; gone -> address status "expired"; combine sent / uncertain / failed; delivery_record["addresses"] on fan-out channels.
9. Tests: test_webpush.py (no network), fan-out and expiry through the send loop, factory lists; update fakes for the dict address.
10. Docs: delivery.md, channels.md checklist, how-to-swap-send-provider.md contract, .env.example, reference-deployment.md env table, a docs/implementation/WebPush.md explainer; scripts/generate_vapid_keys.py.
Not touched: inbound providers/ (no webhook for push), audience counts (platforms=None keeps today's answer), the own-install compose secrets (follow-up with task-347).
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-15: built as planned. Verified: tests/test_webpush.py (20, no database; the request body is decrypted with a simulated browser key, so the payload a service worker gets is proven) and tests/test_webpush_send.py (6, through the send loop: fan-out with per-address idempotency keys, a 410 expires only that address and writes no provider consent event, all gone then excluded at stage 1, an APNs token never handed to web push, uncertain+failed = uncertain, email unchanged). Full suite 2338 passed, ruff clean. The conftest vendor guard now also refuses the browsers' push service hosts. Not verified: a real push to a real browser (needs VAPID keys and the website's service worker, task-429). click_content_attribution stays False until push_link is a tracked link (follow-up). The own-install compose does not pass the VAPID variables yet (with task-347).
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Web Push is the first real push provider (ADR-205). backend/app/delivery/providers/webpush.py encrypts the push fields (RFC 8291, http-ece) and signs with VAPID (RFC 8292, py-vapid) over httpx, keys from the environment. send() now receives the stored address value (a dict) for every adapter; providers declare push_platforms, and stage 1 only counts addresses the chosen provider can carry. FAN_OUT_CHANNELS beside ADDRESS_KEYS makes a push go to every live subscription, one call and one idempotency key per address, combined into sent / uncertain / failed with per-address results in delivery_record. A 404/410 marks that address expired, never the person. Factory lists providers once (AVAILABLE_DELIVERY_PROVIDERS), like the AI factory. scripts/generate_vapid_keys.py, docs/implementation/WebPush.md, env docs. Follow-ups: tracked push_link for click attribution; VAPID variables in the own-install compose (task-347); task-59 now covers APNs/FCM only.
<!-- SECTION:FINAL_SUMMARY:END -->
