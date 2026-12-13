---
type: adr
status: accepted
topic:
  - architecture
  - consent
  - compliance
  - recipients
  - crm
created: 2026-12-13
modified: 2026-12-13
source:
  - "Decided by the user in the double opt-in interview, 2026-12-12, one question at a time (task-324)"
depends_on:
  - "[[ADR-120 — CRM as Customer Source of Truth]]"
  - "[[ADR-126 — Maintain Local Recipient Projection]]"
  - "[[ADR-163 — Per-Channel Consent and Addressability]]"
  - "[[ADR-166 — Inbound Machine Callers Are Authenticated Principals]]"
  - "[[ADR-167 — Anonymous Push Recipients Originate in the Source System]]"
  - "[[ADR-169 — Operational Flows Are Sequenced Variants, Not a Canvas]]"
  - "[[ADR-191 — Unsubscribe Is a Per-Message Token, a Confirm Page and One-Click]]"
  - "[[ADR-194 — Brand Profiles Carry an Email's Look, Texts and Legal Details]]"
  - "[[ADR-195 — A Transactional Send Skips the Opt-In Check, Never Provider Suppression]]"
  - "[[ADR-202 — The CRM Sits Behind an Adapter Contract, Called Through an Outbox]]"
---

## Status
Accepted

## Context

**Double opt-in had no entry point.** Nothing in the platform receives a signup. [[ADR-191 — Unsubscribe Is a Per-Message Token, a Confirm Page and One-Click]] point 1 built unsubscribe first and split double opt-in off into task-324 for exactly that reason: a signup could come from a website form, the API or the CRM, and the platform had no way in.

**Two parts of the answer were decided earlier and are cited here, not decided again.**

- [[ADR-169 — Operational Flows Are Sequenced Variants, Not a Canvas]] point 1: double opt-in is a route, not a flow. It is a signed link, a confirmation page and a consent write.
- [[ADR-191 — Unsubscribe Is a Per-Message Token, a Confirm Page and One-Click]] set the pattern for the neighbouring route: a per-message token, a page that writes nothing on GET, and recipient-facing text kept in one place.

**The platform never creates the final person.** The CRM owns identity and consent ([[ADR-120 — CRM as Customer Source of Truth]]). Every recipient must have an external owner ([[ADR-126 — Maintain Local Recipient Projection]], [[ADR-167 — Anonymous Push Recipients Originate in the Source System]]), and `recipients.external_id` is NOT NULL. So a person who has only just typed an address into a form cannot be a recipient yet.

**Typical practice is that the website triggers the confirmation mail directly.** The path website → CRM → platform lags, and a person who signs up expects the confirmation mail within moments, not after the next sync.

**In Germany the sender must be able to prove the confirmation.** The proof has to show that this address asked, that a confirmation mail went to it, and that it was confirmed.

The user decided the open questions in the interview of 2026-12-12, one question at a time, under task-324.

## Decision

**1. The entry point is a platform endpoint that sends only the double opt-in confirmation mail.**
A general send-on-request API, where any mail is sent directly on a caller's request, is out of scope for now. It would let a caller send any content to any address, which is the spam-relay risk task-410 describes. The endpoint takes a signup request and can do nothing but send that brand's confirmation mail.

**2. It is called server to server only.**
The website's backend, or any other system, calls it with an integration credential ([[ADR-166 — Inbound Machine Callers Are Authenticated Principals]]) that holds a per-brand permission to request signups. It is never called from a browser. Limits per integration and per address are designed in task-410. This record names that seam and does not set the limits.

**3. A request carries four fixed fields, plus pass-through fields for the CRM.**

- **The fixed fields the platform uses:**
  - **email** — where the confirmation mail goes.
  - **brand** — whose signup it is.
  - **language** — picks the brand profile, and so the mail's language and look.
  - **purpose** — the consent purpose ([[ADR-163 — Per-Channel Consent and Addressability]]).
- **Pass-through fields** (for example first name, country, source page) are for the CRM. The platform does not read them. They are kept only on the guest entry, handed to the CRM adapter when the person is created, and deleted with the guest. [[ADR-126 — Maintain Local Recipient Projection]] forbids CRM-owned data in the projection, so they never reach a recipient row.

**4. A guest entry, not a recipient, holds a pending signup.**
One clock governs both the link and the guest: 7 days by default, adjustable per installation. When it runs out, the guest is deleted. At most a dated, non-identifying "a signup was not confirmed" remains.

**5. The confirmation mail goes through the brand's own sending.**
It uses the brand's transactional brand profile ([[ADR-195 — A Transactional Send Skips the Opt-In Check, Never Provider Suppression]]; [[ADR-194 — Brand Profiles Carry an Email's Look, Texts and Legal Details]]): the brand's domain, look and legal footer, addressed to the guest entry. It is not system mail. System mail's own transport is still open in task-76 and task-123, and double opt-in does not wait on it.

**6. The confirm page confirms by itself.**

- **The link opens a page that sends the confirmation as it loads.** To the person it feels like one click.
- **Most link scanners in company mail systems only fetch pages and do not run scripts,** so they do not confirm on the person's behalf.
- **With scripts off, the page shows a Confirm button.**
- **Only that confirming request writes.** A GET of the page alone writes nothing.
- **It is not watertight.** Some scanners do run scripts. The proof records which way the confirmation came, automatic or by button (point 10).

**7. On confirmation the platform records consent at once and redirects at once.**

- **The consent is written immediately:** opted in, source `double_opt_in`. The person is redirected without waiting for the CRM.
- **The platform then creates the person in the CRM** through the CRM adapter, via its outbox with retries ([[ADR-202 — The CRM Sits Behind an Adapter Contract, Called Through an Outbox]]).
- **The final recipient arrives through the CRM sync,** keyed on the CRM's ID.
- **The guest is then deleted.** The consent event, which is the proof, stays.

**8. The redirect target is the brand's website address, or a return path on the same domain.**
A new per-brand "website address" setting is the default target. The signup request may name a return path. It is accepted only on that same brand domain; otherwise the brand's website address is used. There is no open redirect.

**9. Links that no longer work say so in the brand's look.**

- **A reused link** (already confirmed) shows "you're already signed up", with the way on to the brand's website. Nothing is written twice.
- **An expired link** shows, in the brand's look, that the link ran out and that the person should sign up again on the website. The platform cannot resend: the guest's data is gone.

**10. The proof of a confirmation keeps three things.**

- **The request:** when, which integration, brand and purpose.
- **The confirmation mail:** when it was sent, and which text version.
- **The confirmation:** when, and whether it was automatic or by button.

**No IP address is kept.** An IP address is personal data of its own, and the proof does not need it. Adding it later is a small change if a company's counsel wants it.

**11. A repeat signup always gets the same neutral answer.**
The endpoint answers "received" every time, so it cannot reveal who is subscribed.

- **Already opted in for that brand and purpose:** no mail is sent.
- **Still pending:** a new confirmation mail replaces the old one, the old link stops working, and the 7-day clock restarts. How often this may happen per address is task-410's limit.
- **Unsubscribed earlier:** the person goes through double opt-in again, like anyone new.

**12. Every installation needs a CRM.**
[[ADR-202 — The CRM Sits Behind an Adapter Contract, Called Through an Outbox]] makes a CRM part of every installation. Double opt-in on an installation without a CRM is not supported.

## Consequences

### Positive

- **The brand's own sending and the proof stay in the platform,** where consent is enforced. The mail carries the brand's domain, look and legal footer, and the proof sits next to the consent event it explains.
- **No CRM lag for the person.** The confirmation mail goes out on the website's request, and the confirmation takes effect and redirects at once.
- **Scanner-safe enough without a second click.** Most scanners do not run scripts, so they cannot confirm, and the person still confirms in what feels like one step.
- **Nothing personal is kept longer than needed.** The guest and its pass-through fields are deleted on confirmation or after the clock runs out, and no IP address is stored.
- **No spam relay.** The endpoint can send only the brand's confirmation mail, only to a caller holding the brand's signup permission.
- **The endpoint does not reveal who is subscribed.** Every request gets the same answer.

### Negative

- **New surface: a public-facing confirm page and a guest table.** The confirm page is reachable without authentication, like the unsubscribe page, and the guest table is a new place where personal data lives, if only briefly.
- **The self-confirming page is not watertight.** A scanner that runs scripts can still confirm on a person's behalf. The proof records how each confirmation came, but it does not prevent this.
- **Consent is ahead of the CRM for a while.** A person confirmed in the platform exists in the CRM only after the outbox delivers. This is platform-ahead drift, which the existing consent-drift view already names ([[ADR-163 — Per-Channel Consent and Addressability]], addendum 2026-09-12, point 4).
- **The brand needs a website address setting.** It is new, and the redirect depends on it.
- **Double opt-in needs a CRM.** An installation without one cannot use it.
- **task-410's limits must exist before any public form is used.** Without them, a compromised or careless caller could send confirmation mails to any address at volume.

## Notes

- **"A signed link" in ADR-169 is not a token design.** As [[ADR-191 — Unsubscribe Is a Per-Message Token, a Confirm Page and One-Click]] Notes already record, ADR-169 point 1 is about routes versus flows. ADR-169's point holds unchanged: double opt-in is still a link, a page and a consent write. This record does not choose the token's form, and neither supersedes nor edits ADR-169.
- **This record does not supersede ADR-191.** It applies the same rule, that opening a page alone writes nothing, and adds a self-confirming page on top of it. ADR-191 point 3 rejected a write on GET because scanners open every link; point 6 here keeps that, and adds the scripted confirm as a separate request.
- **The send-on-request API stays open.** Point 1 sets it aside for now; it is not rejected for good. task-410 holds the spam-relay concern that keeps it out.
- **Not decided here:** the limits per integration and per address (task-410), the token's form and storage, the guest table's shape, and the wording of the page and the mails. These belong to the final-design pass before the build.
- **No dedicated decision-log entry.** `docs/playbook-strategy.md` §5 records only that double opt-in was split off from unsubscribe (task-324) and lists "a decision on double opt-in" among the November presentation items. The reasoning above is from the 2026-12-12 interview.

## Related ADRs

### Depends On
- [[ADR-120 — CRM as Customer Source of Truth]] — the CRM owns identity and consent, so the platform never creates the final person.
- [[ADR-126 — Maintain Local Recipient Projection]] — every recipient has an external owner, and CRM-owned data stays out of the projection.
- [[ADR-163 — Per-Channel Consent and Addressability]] — the consent purpose, and the drift view that names platform-ahead consent.
- [[ADR-166 — Inbound Machine Callers Are Authenticated Principals]] — the integration credential that calls the signup endpoint.
- [[ADR-167 — Anonymous Push Recipients Originate in the Source System]] — recipients originate in the source system.
- [[ADR-169 — Operational Flows Are Sequenced Variants, Not a Canvas]] — point 1: double opt-in is a route.
- [[ADR-191 — Unsubscribe Is a Per-Message Token, a Confirm Page and One-Click]] — the neighbouring route, and the rule that a page alone writes nothing.
- [[ADR-194 — Brand Profiles Carry an Email's Look, Texts and Legal Details]] — the confirmation mail's look, texts and legal footer.
- [[ADR-195 — A Transactional Send Skips the Opt-In Check, Never Provider Suppression]] — the confirmation mail is sent under a transactional profile.
- [[ADR-202 — The CRM Sits Behind an Adapter Contract, Called Through an Outbox]] — creating the person in the CRM, and the requirement that every installation has a CRM.
