# Web Push

## Purpose

Web Push lets a website send a notification to a visitor's browser, even when the site is closed.

The visitor allows notifications once. The browser then hands the site a subscription: an address at the browser vendor's push service, plus two keys.

The platform sends each push to that address, encrypted for that one browser and signed with the installation's own key. The site's service worker receives it and shows the notification.

On iPhone and iPad (Safari 16.4 and later) this works only for a site added to the Home Screen.

## Why Was It Chosen?

### The push channel needed one real provider

Until December 2026 push only ever went out through the mock. The user decided to prove the channel on the own website with Web Push rather than with an app (decision log, 2026-12-13). How it fits the platform is recorded in [[ADR-205 — Web Push Is the First Push Provider, Taken In Server to Server and Expired Per Address]].

### It is open standards, not a vendor account

Web Push is three IETF standards: RFC 8030 (the push service), RFC 8291 (payload encryption) and RFC 8292 (VAPID, the signature). There is no account to open, no app store, no Apple certificate and no Firebase project. The installation generates its own key pair.

### Two small libraries, and the HTTP client the backend already has

The adapter uses `http-ece` (MIT) for the encryption and `py-vapid` (MPL-2.0) for the signature. Both build only on `cryptography`. The request itself goes out through `httpx`, like the Resend and Claude adapters, so the same rules apply: a connection that never opened is a plain failure, and a lost answer is uncertain and never resent (task-327).

MPL-2.0 is copyleft per file. Using the library unmodified as a dependency is compatible with the repository's Apache-2.0 licence, and no file of ours becomes MPL.

## Alternatives Considered

### pywebpush

The usual Python library for Web Push, also MPL-2.0. It wraps the same two libraries, but it sends with `requests` and also requires `aiohttp`. Neither is used anywhere else in the backend. A second HTTP client would have meant a second set of error types to map onto the send rules.

### A hosted push service (OneSignal, Firebase Cloud Messaging as a gateway)

These offer a dashboard and their own subscriber lists. They would have put a second owner of push subscribers next to the platform, and a vendor account in front of an open standard. The provider layer exists so that such a service can be added later as another adapter if a client wants one.

### A native app

Rejected as a business decision, not a technical one: no app store, no APNs or FCM setup, and the site copy leads with "no app needed" (decision log, 2026-12-13).

## How Is It Used?

The adapter is `backend/app/delivery/providers/webpush.py`. It declares channel `push` and platform `webpush`, so APNs and FCM tokens on the same channel are never handed to it.

A subscription is stored as a `push` address: `{"token": <endpoint>, "platform": "webpush", "p256dh": …, "auth": …}`, with `accepted_at` when the website sent it.

The website's backend hands a browser's subscription in through `POST /recipients/push-subscriptions` with an integration credential holding `recipients.push_subscribe` (`backend/app/recipients/push.py`, task-428). That stores the address and the push opt-in. For now this works only for people the platform already knows (task-430). `GET /recipients/push-subscriptions/vapid-public-key` gives the website the key to subscribe with.

The website also sends `accepted_at`: when the visitor accepted the soft ask, with a time zone. Its server saves that time once, at the click, and sends the same time on every repeat. It matters after an unsubscribe:

- Accepted later than the last unsubscribe: the person is opted in again.
- Accepted earlier, at the same moment, or no time sent: the unsubscribe stands. A person who never unsubscribed can still sign up without a time.
- More than a minute in the future, or without a time zone: refused, and nothing is stored.

The same time decides who has a browser and whether it is on (task-448). Only a later yes moves a browser from one person to another, or turns it back on after it was turned off. An older one updates the keys and nothing else. If no time is sent, the last sign-up wins, so a website should always send it. Requests for the same browser wait for each other, so two that arrive together still leave one holder (task-459). The answer's `status` is `active` when the browser is this person's and on.

The keys are stored in the first two cases. The answer's `consent_status` says whether the person is opted in now, so the website never shows "subscribed" to someone who is not. The time is kept in the consent record, beside the wording (ADR-205 addendum 2026-12-26, task-447).

The send loop calls the adapter once for every live subscription a person has. A push service's 404 or 410 marks that one subscription `expired`.

The keys come from the environment: `VAPID_PRIVATE_KEY`, `VAPID_PUBLIC_KEY` and `VAPID_SUBJECT`. `backend/scripts/generate_vapid_keys.py` prints a fresh set. Generate it once: a new pair strands every existing subscription.

The tests fake the push service and decrypt what the adapter sent with a simulated browser's key (`backend/tests/test_webpush.py`).

## Architectural Impact

Web Push supports:

- A real push channel with no app and no vendor account
- Dead subscriptions that stop being sent to, without opting the person out
- One key pair per installation, held in the environment like every other credential
- A browser-side part (service worker, subscribe flow, iOS Home Screen step) that lives on the website, not in this repository (task-429)
