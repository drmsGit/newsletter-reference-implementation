---
type: adr
status: accepted
topic:
  - architecture
  - channels
  - provider
  - consent
  - recipients
  - delivery
created: 2026-12-15
modified: 2026-12-27
source:
  - "Decision log 2026-12-13, \"The push channel is proven by Web Push on the own website, not by an app\" (`docs/playbook-strategy.md` §5)"
  - "Final-design pass of 2026-12-15 (task-426); point 1 decided by the user 2026-12-15, points 2-7 are that pass's recommendations"
depends_on:
  - "[[ADR-100 — Provider Layer as Send and Feedback Adapter]]"
  - "[[ADR-101 — Provider Capabilities Are Explicit]]"
  - "[[ADR-106 — Bounce and Complaint Feedback Is Mandatory]]"
  - "[[ADR-152 — Secret and Credential Handling]]"
  - "[[ADR-161 — Channel Execution Shapes]]"
  - "[[ADR-163 — Per-Channel Consent and Addressability]]"
  - "[[ADR-164 — Channel Feedback and Signals]]"
  - "[[ADR-166 — Inbound Machine Callers Are Authenticated Principals]]"
  - "[[ADR-167 — Anonymous Push Recipients Originate in the Source System]]"
  - "[[ADR-195 — A Transactional Send Skips the Opt-In Check, Never Provider Suppression]]"
  - "[[ADR-202 — The CRM Sits Behind an Adapter Contract, Called Through an Outbox]]"
  - "[[ADR-203 — Double Opt-In Is a Server-to-Server Signup, a Guest Entry and a Self-Confirming Page]]"
---

## Status
Accepted

## Context

**The push channel has only ever gone out through the mock provider.** The demo's push recipients carry fictional device tokens, `{"token": "grathaus-device-NNNN", "platform": "apns"|"fcm"}` (`backend/app/demo/people.py:115-116`). On 2026-12-13 the user decided that the push channel is proven by **Web Push on the own website**: the browser's Push API, a service worker, and requests signed with VAPID keys (RFC 8030, RFC 8291, RFC 8292). There is no native app, no APNs and no FCM setup (`docs/playbook-strategy.md` §5, "2026-12-13 — The push channel is proven by Web Push on the own website, not by an app"). That entry calls it a business decision, not an ADR, because [[ADR-100 — Provider Layer as Send and Feedback Adapter]], [[ADR-101 — Provider Capabilities Are Explicit]] and [[ADR-105 — Provider-Specific Data Must Not Be Architecture-Critical]] already settle the mechanism. It also says an ADR follows if the final-design pass finds a decision those records do not cover.

**The final-design pass of 2026-12-15 found that the adapter itself is settled, and that five points are not** (task-426). Each either collides with an accepted record or falls between records:

- **Intake.** A subscription is made in the visitor's browser: `PushManager.subscribe()` returns `{endpoint, keys: {p256dh, auth}}`, and it has to reach the platform. [[ADR-167 — Anonymous Push Recipients Originate in the Source System]] point 2 says a push recipient becomes a contact in the source system first and arrives through the ordinary recipient sync: "There is no second intake path and no push-specific one."
- **Address shape.** A Web Push subscription has no single scalar. The adapter needs the endpoint and both keys. The send path hands it one string: `resolve_send_addresses` reduces each row to one value (`backend/app/recipients/consent.py:576-600`), and the interface is `send(address: str, artifact)` (`backend/app/delivery/providers/base.py:71-73`).
- **Fan-out.** [[ADR-163 — Per-Channel Consent and Addressability]] point 11 says push sends to every valid token, and `addresses_for` documents itself as the fan-out reader (`backend/app/recipients/consent.py:456-478`). The send path uses neither. Stage 1 resolves one address per recipient (`backend/app/delivery/exclusion.py:148`), and the loop calls the provider once per execution (`backend/app/delivery/service.py:1469`, `:1485`), with a per-execution idempotency key (`:1482-1484`).
- **Expiry.** A push service answers 404 or 410 when a subscription is gone. [[ADR-195 — A Transactional Send Skips the Opt-In Check, Never Provider Suppression]]'s provider suppression writes a `source="provider"` opt-out on the recipient's whole (brand, channel) cell (`suppress_recipient`, `backend/app/recipients/service.py:39-98`; read by `provider_suppressed_filter`, `backend/app/recipients/consent.py:615-632`; stage 3 at `backend/app/delivery/exclusion.py:231-254`). Under fan-out, one dead browser would silence every other device the person has.
- **Complaint feedback.** [[ADR-106 — Bounce and Complaint Feedback Is Mandatory]] requires bounce and complaint feedback from every production provider, and ADR-101's 2026-08-02 addendum derives from it that a provider without them may not carry marketing sends. Web Push has a bounce equivalent and no complaint report.

The same pass also had to settle the consent proof for a push subscription and how the VAPID public key reaches the browser.

**Three intake routes were weighed.** Browser → website backend → CRM → recipient sync complies with ADR-167 as written. It was set aside because it is the lag the user already rejected for double opt-in (decision log 2026-12-13, point 3: "website → CRM → platform lags", the reasoning of [[ADR-203 — Double Opt-In Is a Server-to-Server Signup, a Guest Entry and a Self-Confirming Page]]), and because it needs the CRM to hold a push subscription, which is not in the minimum CRM. A public platform endpoint called directly from the browser was set aside because it needs CORS and abuse limits (task-410's concern), and because it still has to answer who the subscriber is without a CRM `external_id`. The route taken is the third: browser → website backend → a server-to-server platform endpoint.

**Point 1 below was decided by the user on 2026-12-15.** Points 2 to 7 are the design pass's recommendations, recorded so the user can accept or change them. That is why this record is Proposed.

## Decision

**1. A browser subscription reaches the platform server to server (decided by the user, 2026-12-15).**

- **The website's own backend forwards it.** The browser hands its `PushSubscription` (`endpoint`, `keys.p256dh`, `keys.auth`) to the website's backend. The backend forwards it to a platform endpoint, calling with an integration credential ([[ADR-166 — Inbound Machine Callers Are Authenticated Principals]]) that holds a per-brand push-subscribe permission. The endpoint is never called from a browser. This mirrors [[ADR-203 — Double Opt-In Is a Server-to-Server Signup, a Guest Entry and a Self-Confirming Page]] point 2.
- **ADR-203's endpoint is not reused.** By its point 1 it can do nothing but send a brand's confirmation mail.
- **A subscription that names an existing person attaches to that person.** When the website knows the visitor's email or CRM id, the push address is added to that recipient.
- **For a visitor the platform does not know, the CRM creates the person.** The endpoint asks the CRM to find or create the person through the CRM adapter and its outbox ([[ADR-202 — The CRM Sits Behind an Adapter Contract, Called Through an Outbox]]). The push address is held until the CRM's id comes back through the sync, and then lands on the recipient that sync creates. This is the shape of ADR-203 point 7: a pending entry first, then creation in the CRM, then the recipient by the sync, keyed on the CRM's id.
- **This narrows [[ADR-167 — Anonymous Push Recipients Originate in the Source System]] point 2, and only for Web Push subscriptions.** "No second intake path and no push-specific one" no longer holds for them. It does not supersede ADR-167. Points 1, 3, 4 and 5 stand unchanged: every recipient still carries an `external_id` from the CRM, the platform still creates no anonymous or device-only recipient, and it still does no identity resolution. ADR-167 gets a dated addendum pointing here once this record is Accepted.

**2. A Web Push subscription is a `push` address row, and the endpoint is its identity.**

- **The value is** `{"token": <endpoint URL>, "platform": "webpush", "p256dh": <key>, "auth": <secret>}` in `AddressabilityDB.value` (`backend/app/recipients/db_models.py:123-135`), on channel `push`. This is the shape ADR-163 point 2 already documents for push (`db_models.py:126`), with `platform` as the discriminator and two keys added.
- **The endpoint is what everything refers to:** deduplication, search (through `ADDRESS_KEYS` mapping `push` to `token`, `backend/app/recipients/consent.py:510-513`; `_by_address` in `backend/app/recipients/search.py:75-84`), and the 404 or 410 a push service answers.
- **One row per endpoint.** A repeat subscribe with the same endpoint updates the row's keys and sets it `active`.

**3. The addressed interface hands the adapter the whole address value.**

- **`send(address, artifact)` receives the stored JSON value, not a scalar.** An email adapter reads `address["email"]`; a Web Push adapter reads the endpoint and both keys.
- **This stays within [[ADR-161 — Channel Execution Shapes]] point 1.** It names one addressed interface for email, push, SMS, WhatsApp and letter, and never required the address to be a string. The interface still says what `base.py`'s docstring says it says: "deliver this, to this address". Letter needs the same, since a postal address has no scalar (`backend/app/recipients/consent.py:498-509`).
- **A provider declares which push `platform`s it can carry.** The Web Push provider carries `webpush` only. This is a provider capability under [[ADR-101 — Provider Capabilities Are Explicit]] and its 2026-09-12 addendum, declared beside `channels` (`base.py:55-57`).
- **A push row whose platform the selected provider cannot carry is unaddressable for that send.** Stage 1 excludes it with a recorded reason ([[ADR-163 — Per-Channel Consent and Addressability]] points 7 and 8). The demo's `apns` and `fcm` tokens are therefore never handed to a Web Push provider.

**4. One execution per recipient, one provider call per address.**

- **One delivery execution per recipient stays.** The send calls the adapter once for each active address of that recipient the provider can carry (ADR-163 point 11, through `addresses_for`).
- **Each address's result is recorded in the execution's `delivery_record`.**
- **The execution's status combines them:**
  - `sent` if at least one address accepted;
  - `uncertain` if none accepted and at least one was uncertain, and like every uncertain execution it is never sent again (task-318, task-327);
  - `failed` otherwise.
- **`provider_message_id` is the first accepted address's id.**
- **The idempotency key gains the address row id.** Web Push has no idempotency header, so this key protects only against the platform's own repeat, not at the push service. An uncertain address is never retried.

**5. A 404 or 410 marks that address expired, never the person.**

- **The push service answers the send synchronously,** which [[ADR-164 — Channel Feedback and Signals]] Notes already expect for push ("an API response to the send").
- **On 404 or 410 the row's `status` becomes `expired`.** This is ADR-163 point 2's "a status you can mark invalid beats a value you overwrite", and the mark-invalid path ADR-167's Notes point to. The status column exists for it (`backend/app/recipients/db_models.py:129-131`).
- **No consent event and no provider suppression are written.** ADR-195's suppression opts out the recipient's whole (brand, channel) cell. Under fan-out that would silence every other device the person has, for one dead browser.
- **A recipient with no active subscription left drops out at stage 1, addressability,** with that stage's recorded reason.
- **Other answers:**
  - **429 and 5xx** are a failed attempt for that address, which may be retried;
  - **400, 401, 403 and 413** are failures caused by the platform (a bad payload, a wrong VAPID configuration), and are logged as such.
- **This is the push reading of ADR-195, recorded here.** It does not amend ADR-195: provider suppression still applies to every push send, for any provider that reports a person-level refusal.

**6. ADR-106 is met by the 410 (decided by the user, 2026-12-15).**

- **Web Push has no complaint report.** A visitor who wants no more pushes revokes the browser permission or unsubscribes, and the next send to that subscription returns 410 (or 404).
- **The platform cannot tell revocation from expiry, and treats both the same** (point 5).
- **The adapter declares bounce feedback and complaint feedback as both arriving through that synchronous answer.** Under ADR-101's 2026-08-02 addendum it may therefore carry marketing sends.

**7. Subscribing writes its own consent, and the VAPID keys live in the environment.**

- **A subscription writes a (brand, push, marketing) opt-in event.** ADR-163 point 5: per-channel consent is captured, never inferred from an email grant.
- **Its proof is kept as ADR-203 point 10 keeps it, with no IP address:** the time, the integration that forwarded it, and the version of the soft-ask wording the visitor accepted.
- **Unsubscribing marks the row; it does not delete it.**
- **The VAPID private key, public key and subject** (a `mailto:` or `https:` contact) **come from the environment** ([[ADR-152 — Secret and Credential Handling]] point 1 and its 2026-10-09 addendum), like `RESEND_API_KEY` (`backend/app/delivery/providers/resend.py:42`).
- **The public key is not a secret.** The platform hands it to the integration caller, which passes it to the browser as the `applicationServerKey`.

## Consequences

### Positive

- **Push gets one worked example, as email has Resend.** A real provider delivers through the same adapter seam, with no app and no store account.
- **Dead subscriptions stop being sent to.** This closes the half of task-59 that found nothing marks a dead push token.
- **Per-address expiry keeps a person's other devices.** One revoked browser does not silence the phone.
- **No new tables.** The address row, its status column, the consent events and `delivery_record` already exist.
- **Fan-out, decided in ADR-163 point 11, is finally built,** and letter can use the same widened interface.

### Negative

- **This narrows an accepted record's Decision.** It is the third time a later record overrides a sentence of an accepted Decision, after the supersessions [[ADR-165 — Core Scope Is Channel-Neutral Content Orchestration]] (over ADR-001) and [[ADR-186 — In the Composer an Override Is the Default and a Catalogue Edit Is Explicit]] (over ADR-178). Narrowings of a reading, as ADR-195 made of ADR-194, have happened more often, but those filled a question the earlier record had left open. ADR-167 point 2 closed this one explicitly.
- **The platform asks the CRM to create contacts with no email.** ADR-202's contract item a is "find or create a person by email", and its point 5 makes that call safe to repeat by keying it on the email. An email-less create fits neither. Twenty has to be checked for it, and the contract and its repeat key need a further item. An installation whose CRM cannot hold an email-less contact cannot take push from visitors it does not know; it can still take subscriptions that name a known person.
- **`send` changes signature for every adapter and for the mock.** Resend, the mock and every test that calls `send` with a string move to the address value.
- **Point 6 reads ADR-106 generously.** A 410 tells the platform that a subscription is gone, not that the person complained. The user chose this reading over a dated ADR-106 addendum exempting Web Push (2026-12-15), so ADR-106 stays as it is; the cost is that the word "complaint" means less for Web Push than for email.
- **Push services have no idempotency.** A retry after a 429 or 5xx can duplicate a notification if the first attempt had in fact got through; only a retry after a connection error, where nothing reached the service, is safe.
- **Revoked and expired cannot be told apart.** A person who withdrew and a browser that cleared its data look the same, so no report can say how many visitors actively turned push off.

## Notes

- **Library choice belongs to the implementation tier.** task-427 names http-ece (MIT) and py-vapid (MPL-2.0) over httpx, and rejects pywebpush because it pulls in requests and aiohttp.
- **The site decisions are not in this record.** Whether the iOS Home Screen step is built now, and the soft ask before `Notification.requestPermission()`, are business decisions for the decision log and task-429.
- **Clicks.** A notification's `push_link` (`storage/modules/push/notification.json`) is tracked like an email link. Whether a click credits content (`click_content_attribution`, [[ADR-182 — A Click Credits Content Only When the Link Names It]] point 4) is declared per provider in task-427.
- **Left to the final-design pass before the build:** where the held push address and its consent event live before the recipient exists (ADR-203 Notes leave its guest table's shape to the same pass); how an email-less CRM create is made safe to repeat; the name and shape of the push-subscribe permission key; and the limits per integration, which are task-410's.
- **Addenda follow acceptance, not this draft.** Accepted 2026-12-15, and ADR-167 carries the dated addendum pointing to point 1 here, while ADR-106 needs none, since the user kept point 6's reading (2026-12-15). ADR-202 likely needs one for the email-less create. No other record is edited by this draft.
- **Not a supersession.** ADR-167 keeps four of its five points in full, and its point 2 still holds for every push source other than a Web Push subscription.
- **Tasks:** task-426 (this record), task-427 (the delivery adapter), task-428 (the intake), task-429 (the website's service worker, soft ask and subscribe flow).

## Addendum 2026-12-26 — the time of the visitor's click proves a fresh opt-in

Decided by the user on 2026-12-26, prompted by Codex's review note doc-47.

**The problem.** A website's backend may repeat a subscription, because a reply was lost or the browser's keys changed. Today `subscribe` (`backend/app/recipients/push.py`) writes a grant whenever the latest push consent is not `opted_in`. A repeat after an unsubscribe therefore opts the person in again. This was reproduced on 2026-12-26 in the test database.

**The rule, for a push subscription handed in by a website.**

- **The website sends the time at which the visitor accepted the soft ask.** It saves that time once, at the click, and sends the same time on a retry.
- **Click later than the person's last refusal:** a new grant is written.
- **Click earlier than it:** the refusal stands.
- **No click time:** the refusal stands. A person with no earlier refusal can still sign up, so older callers keep working.
- **A click time in the future** is refused as an error.
- **The browser's address and keys are updated in every case except the error.** Only consent stays off.
- **It applies to every refusal,** an ordinary unsubscribe as well as the company-wide one ([[ADR-208 — A Pause Is an Event on the Person, With a Reason Code]] point 6).
- **The platform trusts the website's server for this time,** as it already does for the call (point 1).

**What this changes in the Decision.** Point 7 says a subscription writes an opt-in event. That no longer holds when an earlier refusal stands: the address is stored and no opt-in is written. Point 2's rule for a repeated subscription is unchanged. The recorded wording in point 7 shows what the visitor accepted. It does not show when, so it cannot prove a fresh opt-in.

Not built. The build is task-447.

## Addendum 2026-12-26 — only a later yes moves a browser or turns it back on

Decided by the user on 2026-12-26 (task-448).

**The problem.** A website repeats an old subscription. If a second person has since subscribed in that browser, it goes back to the first person, whose notifications then appear for whoever uses it. If the person had turned the browser off, it comes back on. The addendum above does not cover this, because it stores the address in every case. Both were reproduced on 2026-12-26 in the test database.

**The rule.**

- **The time of the visitor's yes (`accepted_at`) is kept in the address value,** beside the keys. This needs no migration.
- **Another person's browser moves only for a yes later than every yes known for that browser.** Otherwise it stays where it is. The person named in the request gets a row marked `invalid`, and the answer shows that status.
- **A browser that was turned off (`expired`) comes back for the same person only with a later yes.** The same holds after a push service's 404 or 410 (point 5), which sets the same status.
- **The current holder's own repeat** updates the keys, and the stored time if it is newer. It changes nothing else.
- **No time sent, or none stored:** the last subscription wins, as before. Without a time, a repeat cannot be told from a new sign-up. Leaving the browser with the first person was considered and not chosen: the second person would get nothing and keep seeing the first one's notifications.
- **Consent is decided separately,** by the addendum above.

**What this changes.** Point 2 says a repeat subscribe "updates the row's keys and sets it `active`". That no longer holds for an older yes, so the addendum above no longer holds where it calls point 2's rule unchanged. Its sentence "The browser's address and keys are updated in every case except the error" still holds for the keys, but not for who holds the browser or whether it is on.

**Consequence.** Rows stored before this have no time, so one repeat can still move them or turn them back on.

Built with task-448.

## Addendum 2026-12-27 — a sign-up already recorded never lifts a refusal (task-464)

Decided by the user on 2026-12-27, prompted by a review finding.

**The problem.** A website's clock may be up to a minute ahead. Someone accepts, opts out seconds later, and the website repeats the first request. Its time still lies after the refusal, so it counted as a new yes. The first addendum of 2026-12-26 (task-447) did not cover this. It also happened with a second device: its yes writes no consent event, because the person had already agreed, so its time is only on the address. Both were reproduced by tests.

**The rule.** After a refusal, a yes counts only when all three hold:

- **It is later than the refusal,** as before.
- **Its time is not already recorded** in a consent event of that person, brand, channel and purpose.
- **It is later than the last yes known from this person in this browser.**

A new yes has a new time, so it still opts the person in. A repeat still updates the browser's keys. Who holds the browser follows the second addendum of 2026-12-26 (task-448), unchanged.

**What this changes.** The task-447 addendum says a click later than the last refusal writes a new grant. That is no longer enough on its own.

**Not chosen.** Accepting the minute as a known limit was offered to the user and not chosen.

**Left open.** A first request that never arrived cannot be recognised. Its repeat after an opt-out still counts, within the minute the clock may be ahead.

- **A second device whose browser address changed:** if the repeat comes with a new endpoint, its time is found in neither place, so it still counts within that minute.
- **One click for two brands:** the time in the browser is stored without a brand. Someone who refused both brands and then accepts once for both, in one browser and with one time, is opted in for the first brand only. This errs towards no notifications.
- **The minute itself** was not recorded here before: "a click time in the future is refused" (addendum of task-447) means more than a minute ahead.

No migration. The rule is in `_is_fresh_opt_in` (`backend/app/recipients/push.py`), its tests in `backend/tests/test_push_repeat.py`. Built with task-464.

## Related ADRs

### Depends On
- [[ADR-100 — Provider Layer as Send and Feedback Adapter]] — the provider as a send and feedback adapter.
- [[ADR-101 — Provider Capabilities Are Explicit]] — capabilities per configured provider, the platform declaration of point 3, and the marketing gate of point 6.
- [[ADR-106 — Bounce and Complaint Feedback Is Mandatory]] — the requirement point 6 meets.
- [[ADR-152 — Secret and Credential Handling]] — the VAPID keys come from the environment.
- [[ADR-161 — Channel Execution Shapes]] — the single addressed interface point 3 widens.
- [[ADR-163 — Per-Channel Consent and Addressability]] — the address row, its status, fan-out, the exclusion stack and per-channel consent.
- [[ADR-164 — Channel Feedback and Signals]] — push non-delivery as an answer to the send.
- [[ADR-166 — Inbound Machine Callers Are Authenticated Principals]] — the integration credential that forwards a subscription.
- [[ADR-195 — A Transactional Send Skips the Opt-In Check, Never Provider Suppression]] — the provider suppression point 5 does not use for an expired subscription.
- [[ADR-202 — The CRM Sits Behind an Adapter Contract, Called Through an Outbox]] — creating an unknown visitor in the CRM.
- [[ADR-203 — Double Opt-In Is a Server-to-Server Signup, a Guest Entry and a Self-Confirming Page]] — the server-to-server pattern and the proof model.

### Narrows
- [[ADR-167 — Anonymous Push Recipients Originate in the Source System]] — point 2, for Web Push subscriptions only.

### Related
- [[ADR-105 — Provider-Specific Data Must Not Be Architecture-Critical]] — named by the decision log as settling the mechanism.
- [[ADR-182 — A Click Credits Content Only When the Link Names It]] — click attribution, declared per provider.
