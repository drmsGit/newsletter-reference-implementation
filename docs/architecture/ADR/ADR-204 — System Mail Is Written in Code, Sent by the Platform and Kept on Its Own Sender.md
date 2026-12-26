---
type: adr
status: accepted
topic:
  - architecture
  - provider
  - security
  - system-mail
created: 2026-12-13
modified: 2026-12-26
source:
  - "Decided by the user in the system-mail interview, 2026-12-13 (task-123)"
depends_on:
  - "[[ADR-012 — Content Records Represent Communication Units]]"
  - "[[ADR-101 — Provider Capabilities Are Explicit]]"
  - "[[ADR-106 — Bounce and Complaint Feedback Is Mandatory]]"
  - "[[ADR-142 — Autonomous Workflows and the Automation Boundary]]"
  - "[[ADR-151 — Authentication and Sessions]]"
  - "[[ADR-152 — Secret and Credential Handling]]"
  - "[[ADR-153 — Audit and Accountability]]"
---

## Status
Accepted

## Context

**System mail is mail the platform sends by itself, not a campaign.** It goes to the company's own operators, not to customers, so it carries no consent question and no unsubscribe. Today there is exactly one: the sign-in code, sent from `deliver_code` in `backend/app/auth/service.py`. Its text is inline HTML inside that function. The playbook decision log (2026-08-02, entry 13) already named approval notifications and AI-suggestion alerts as later consumers, which is why the settings read `SYSTEM_MAIL_*` rather than `AUTH_*`.

**What separates it from other mail is the circular failure.** If marketing or transactional delivery degrades, a customer misses a newsletter or a receipt. If system delivery degrades, nobody can sign in, including the person who would fix the cause (playbook 2026-08-02, entry 13).

**What is in place today.**

- `SYSTEM_MAIL_PROVIDER` defaults to mock, so a sign-in code is shown rather than mailed until real system mail is switched on. It is never inferred from a key that happens to be present; that inference once mailed a live test address.
- `SYSTEM_MAIL_FROM` falls back to the marketing sender when unset, with a warning at startup and in the log on send.
- The providers in `backend/app/delivery/providers/` are mock and resend. Each declares `channels`, `click_content_attribution` and `reaches_real_inboxes` (`base.py`). There is no SMTP adapter.

**Earlier records already settle part of the question.**

- [[ADR-101 — Provider Capabilities Are Explicit]], addendum 2026-08-02: a capability declaration describes the configured provider instance, not the protocol. Together with [[ADR-106 — Bounce and Complaint Feedback Is Mandatory]], a provider that cannot report bounces and complaints may not be selected for a marketing send. The same addendum named system mail as the first consumer of a provider with none of those capabilities.
- [[ADR-012 — Content Records Represent Communication Units]]: content records are editorial communication units. A sign-in code is not one.
- [[ADR-142 — Autonomous Workflows and the Automation Boundary]]: the platform owns the action, the orchestrator owns the flow.
- [[ADR-153 — Audit and Accountability]]: what the platform does is recorded.

**The playbook pointed toward a separate transport.** Entry 14 of 2026-08-02 noted that a separate domain on the same provider still leaves one failure path (an outage, suspension or quota at that provider), and suggested the hosting provider's own SMTP. It logged the open questions as a Needs-ADR item, now task-123: whether to force a separate path, whether such a provider may be chosen for campaigns, and how system emails are templated and triggered.

**The user's position (2026-12-13):** each kind of mail gets its own subdomain of the company's domain. `news.<domain>` carries marketing, `system.<domain>` carries system mail, and later `order.<domain>` carries sales and transactional mail.

**Out of scope: the double opt-in confirmation.** [[ADR-203 — Double Opt-In Is a Server-to-Server Signup, a Guest Entry and a Self-Confirming Page]] point 5 makes it the brand's own mail, sent under the brand's transactional profile. It is not system mail and nothing here applies to it.

The user decided the open questions in an interview on task-123, 2026-12-13.

## Decision

**1. System mail goes out from its own sender, on its own subdomain.**

- **System mail uses `system.<domain>`, separate from marketing on `news.<domain>`.** Sales and transactional mail later gets `order.<domain>`. Transactional sends themselves stay open in task-134 and are not decided here.
- **Falling back to the marketing sender is allowed and warned about, never refused.** A company with only one verified domain must still be able to sign in. The warning stays loud, at startup and on every send that falls back.
- **The reference deployment sets `SYSTEM_MAIL_FROM` to an address on `system.<domain>`,** and its runbook says why.

**2. SMTP is the intended general fallback transport for system mail only, and it is not built now.**

- **It is built when a company needs it.** Queue task-76 holds the build.
- **Its caveats are known.** It submits on ports 587 or 465, not 25, and the system subdomain needs SPF, DKIM and DMARC.
- **Until then the reference deployment sends system mail through the same Resend account,** from `system.<domain>` as a second verified domain.
- **An adapter that cannot report bounces must declare it.** That is a capability flag, per [[ADR-101 — Provider Capabilities Are Explicit]], and the provider picker for marketing sends must exclude such an adapter, per [[ADR-106 — Bounce and Complaint Feedback Is Mandatory]]. The flag is added with the first such adapter, not before.

**3. Every system email is a dev-owned template file in the repository, composed and sent only by the platform.**

- **The template is filled with a small set of values:** product name, sender, language, and the code or link.
- **Managers cannot edit system mail in the manager.** These mails decide who gets in. That is the inverse of the reasoning for editable campaign content: campaign text is the marketer's to shape, while a sign-in mail's text and sender are part of access control.
- **The platform always composes and sends system mail itself.** An orchestrator (n8n) or a CRM decides only *when*, by calling a platform action. It never composes or sends a system email itself. This keeps the text and the sender in one place and every send in the audit record.
- **The first build step is moving today's inline sign-in HTML out of `deliver_code` into such a template.** It is not done yet.

## Consequences

### Positive

- **Marketing reputation cannot lock operators out.** A complaint wave or a blocklisting on `news.<domain>` does not reach the sender that carries sign-in codes, once `system.<domain>` is configured.
- **No install is locked out by configuration alone.** The fallback means a company with one verified domain still signs in.
- **The capability rule stays honest.** A bounce-blind adapter declares itself and is kept off marketing sends by the existing ADR-101/ADR-106 gate, without a special case for SMTP.
- **One place for the text, the sender and the record.** Because only the platform composes and sends system mail, there is no second copy of a sign-in mail in an orchestrator or CRM, and every send is in the audit record ([[ADR-153 — Audit and Accountability]]).
- **Nothing is built ahead of need.** The SMTP adapter and its capability flag wait for the first company that needs them.

### Negative

- **A company without a mail service the platform supports cannot send sign-in codes** until the SMTP adapter exists.
- **Rewording a system email needs a code change.** A manager cannot fix a typo or a tone.
- **The fallback leaves a gap that only a warning covers.** A misconfigured install that sends system mail from the marketing sender can still hurt its sign-in deliverability.
- **The reference deployment keeps one failure path.** System mail on the same Resend account as marketing is a separate domain, not a separate transport, so an outage, suspension or quota at that provider still blocks sign-in until the SMTP adapter exists.

## Notes

- **Decision:** queue task-123. **SMTP build:** task-76. **Transactional sends and their sender (`order.<domain>`):** task-134, also [[ADR-195 — A Transactional Send Skips the Opt-In Check, Never Provider Suppression]] Notes, task-134 (b).
- **The playbook direction is kept, not dropped.** Entry 14 of 2026-08-02 leaned toward a separate transport. This record keeps SMTP as the intended fallback for exactly that reason, and defers the build; the remaining single failure path is named under Negative.
- **"Allow it, default safely, warn loudly"** is the idiom the playbook already used for system mail (2026-08-12, entry 16). Point 1's fallback follows it, and so does the mock default for `SYSTEM_MAIL_PROVIDER`.
- **The reserved test domain rule is unchanged.** [[ADR-151 — Authentication and Sessions]], addendum 2026-11-26, still sends codes for reserved domains to the log, whichever sender is configured.
- **Secrets for a later SMTP adapter** (host credentials) follow [[ADR-152 — Secret and Credential Handling]]; nothing new is decided about them here.
- **The reference deployment (`docs/reference-deployment.md`) is documentation, not an ADR.** Its runbook carries point 1's configuration and the reason for it.
- **Not decided here:** the template format and where the files live, how languages are selected beyond "language is one of the values", and the platform actions an orchestrator calls for later system mails (approvals, AI-suggestion alerts). These belong to the final-design pass before the build.

## Addendum 2026-12-24 — the template files, their language and their audit entry

Decided by the user on 2026-12-24, in the final-design pass for queue task-436 (the sign-in mail as a template file). It settles what the Notes left to that pass: the template format, where the files live and how the language is chosen. It also settles what the audit record holds. Task-436 builds it. Nothing above changes: point 1's sender rule stands, and SMTP stays on demand (point 2, task-76).

**1. One Jinja file per mail and language, holding subject and text together.** The files live in `backend/app/system_mail/templates/` and are named `<mail>.<language>.html`. The first is `sign_in_code.en.html`. The folder is deliberately outside `backend/app/templates/`, which holds the old server-rendered pages, so retiring those (task-312) cannot remove a system mail.

**2. English only for now.** The manager app is English and accounts have no language. Because the language is in the file name, a further language is one more file per mail, plus the setting that chooses it. That setting is not designed.

**3. Every real attempt to send a system mail writes one audit entry, sent or failed.**

- **What it says:** the kind of mail and the account, by its internal identifier. Never the code and never an email address ([[ADR-153 — Audit and Accountability]] point 5).
- **The actor is the system,** since nobody is signed in.
- **Weighed against ADR-153 point 6,** which refuses one row per failed sign-in attempt because an unauthenticated attacker could flood the log. Here the number is bounded. A code is mailed only to an existing active account, and at most five codes per address are issued in fifteen minutes. [[ADR-151 — Authentication and Sessions]] point 2 requires that limit; its addendum of 2026-09-29 states the numbers.
- **The development path writes no entry.** There the code goes to the server log and nothing is sent.

**4. The sign-in mail's text.** It names the product, gives the code and how long it is valid, and says what to do if you did not ask for it. It has no link, and the code is not in the subject.

**5. A template that is missing or cannot be filled counts as a failed delivery.** It never raises an error to the person signing in, and it never shows the code.

**Still open:** the platform actions an orchestrator calls for later system mails (approvals, AI-suggestion alerts).

## Addendum 2026-12-26 — send alerts as built (task-127.10)

Prompted by the build of the mails that report a send that needs a person. The user approved the plan on 2026-12-26. When an alert is written is in [[ADR-213 — Large Sends Run in Portions Through a Worker]], addendum of the same day. Nothing in the Decision text is edited.

**The mails**

- **There is a second kind of system mail: send alerts.** There are four, with one template each and a shared file, in `backend/app/system_mail/templates/`.
- **The text stays in code.** Managers cannot edit it (point 3).
- **They go to every active person with `sends.execute` in the brand,** one mail each.
- **They have a link,** to the send or to the request. The sign-in mail has none. A link is safe here because opening it decides nothing: a person still has to be signed in.

**What people's mail rules can rely on**

- **The start of each subject is fixed:**
  - `Send alert: did not go out`
  - `Send alert: waiting for approval`
  - `Send alert: standing still`
  - `Send alert: finished with errors`
- **Two headers are fixed too:** `X-Send-Alert` holds the kind of alert, `X-Send-Alert-Brand` the brand's key.
- **These are a contract and are never changed.** People build rules on them that the platform does not know about. The guide `docs/how-to-choose-your-send-engine.md` lists them, and a test pins both.
- **The product name is left out of the subject on purpose,** because it may change.

**When a mail fails**

- **It is tried again after 5, 15 and 60 minutes, then given up.** Every try carries the same unique key, so a provider that recognises the key does not mail twice.
- **Every real attempt is one audit entry,** sent or failed, with the internal account id.
- **With the mock provider or a reserved domain** the alert is logged, not mailed, and there is no entry.

**Shared with the sign-in mail**

- **The hand-over, the sender and the choice of provider moved** to `backend/app/system_mail/transport.py`. Both kinds of mail use it.

**What this closes, and what stays open**

- **Closed, for sends only:** the approvals part of "Still open" above. The platform itself decides when an alert goes out, so no orchestrator action is needed.
- **Still open:** alerts for other held requests, and for AI suggestions.

## Related ADRs

### Depends On
- [[ADR-012 — Content Records Represent Communication Units]] — a sign-in code is not a content record, so system mail is not edited as content.
- [[ADR-101 — Provider Capabilities Are Explicit]] — capabilities describe the configured instance; the flag for a bounce-blind adapter.
- [[ADR-106 — Bounce and Complaint Feedback Is Mandatory]] — a provider that cannot report bounces is excluded from marketing sends.
- [[ADR-142 — Autonomous Workflows and the Automation Boundary]] — the orchestrator decides when, the platform composes and sends.
- [[ADR-151 — Authentication and Sessions]] — the sign-in codes this mail carries.
- [[ADR-152 — Secret and Credential Handling]] — credentials for any system-mail transport.
- [[ADR-153 — Audit and Accountability]] — every system-mail send is recorded.

### Referenced By
- [[ADR-195 — A Transactional Send Skips the Opt-In Check, Never Provider Suppression]] — task-134 (b), separate reputation for marketing, transactional and system mail.
- [[ADR-203 — Double Opt-In Is a Server-to-Server Signup, a Guest Entry and a Self-Confirming Page]] — its confirmation mail is the brand's own mail, not system mail.
