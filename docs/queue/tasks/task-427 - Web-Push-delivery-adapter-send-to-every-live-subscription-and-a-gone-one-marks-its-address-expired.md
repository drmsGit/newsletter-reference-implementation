---
id: TASK-427
title: >-
  Web Push delivery adapter: send to every live subscription, and a gone one
  marks its address expired
status: To Do
assignee: []
created_date: '2026-12-15T09:49:17Z'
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
- [ ] #1 A web push adapter is selectable only for the push channel, declares its capabilities in its own file, and the provider picker offers it for push variants
- [ ] #2 A send encrypts the push fields as the payload and signs with VAPID keys read from the environment; with the keys unset it fails with a clear message and sends nothing
- [ ] #3 A recipient with several active subscriptions gets the notification on each, recorded as the ADR decides
- [ ] #4 A 404 or 410 from the push service marks that subscription expired and leaves the recipient consent history and other subscriptions untouched
- [ ] #5 A connect failure is retryable and a lost answer after sending is recorded uncertain and never resent, as for Resend
- [ ] #6 Tests cover success, gone subscription, unset keys, push-service errors and fan-out without any network call
- [ ] #7 task-59 is closed by this work or updated to say what remains
<!-- AC:END -->
