---
id: TASK-123
title: >-
  System email: transport, templating, triggering — and which provider may be
  selected where.
status: Done
assignee:
  - '@claude'
created_date: '2026-09-27T13:57:00Z'
updated_date: '2026-12-13 16:17'
labels:
  - needs-adr
  - backend
milestone: m-1
dependencies: []
type: decision
ordinal: 200700
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
📋 **System email: transport, templating, triggering — and which provider may be selected where.** Surfaced 2026-08-02 (user), during the security-base build. Sign-in codes made system mail real, and four questions came with it that the architecture has no answer for. **(1) Should a separate transport be *forced*?** The user asked whether companies must use SMTP for system mail, may freely point it at the marketing sender, or are forced with code as the escape hatch. **Suggested fourth option: allow it, default safely, warn loudly** — `SYSTEM_MAIL_PROVIDER`/`SYSTEM_MAIL_FROM` already exist, the default is mock, and startup warns when system mail falls back to the marketing sender. Same idiom as ADR-152's write-only credentials and ADR-144's PII default: safe by construction, deliberate opt-out, never silent. Forcing contradicts the "adapt it to your setup" posture, and some deployments genuinely cannot use SMTP (cloud providers commonly block outbound port 25). **(2) Do self-hosting companies have an SMTP option?** Yes, and the worry dissolves once you notice **SMTP is a transport, not a hosting model**: a self-hosted Postfix/Exim, a Microsoft 365 or Google Workspace relay (the most likely real answer for a Mittelstand company, which already has one), or a transactional service's SMTP endpoint all speak it. One adapter serves self-hosted, cloud and SaaS-relay identically — which is exactly what makes it a good universal fallback. Caveat to document: ports 587/465 rather than 25, and SPF/DKIM/DMARC on the system subdomain. **(3) Should an SMTP/Strato provider appear in the campaign "send from" menu?** Resolved in principle — **the API-vs-SMTP framing and the gating rule are now recorded in [[ADR-101 — Provider Capabilities Are Explicit]] (addendum, 2026-08-02)**. Short version: capabilities describe the configured *provider instance*, not the protocol, because an ESP's SMTP relay still fires webhooks while generic host SMTP does not; combined with [[ADR-106 — Bounce and Complaint Feedback Is Mandatory]], a provider that cannot report bounces may not be selected for a marketing send. **What remains is the build:** capabilities are documented per adapter but not declared in a form the send path can read, and the provider selector still offers every registered name. That enforcement point is the actual work here. **(4) How are system emails built, and who triggers them?** Not from the content catalogue: [[ADR-012 — Content Records Represent Communication Units]] describes editorial content, and a login code is not one. Suggested: **dev-owned Jinja templates in the repo**, with a small set of substitutable values (product name, sender, locale) rather than a WYSIWYG — the inverse of ADR-140 §4's reasoning, since a manager should not be able to edit the email that lets people in. On triggering, [[ADR-142 — Autonomous Workflows and the Automation Boundary]] already gives the spine: **the platform owns the action, the orchestrator owns the flow** — so "send an approval notification" is a platform action and n8n decides *when*, rather than n8n composing and sending the mail itself. Otherwise every orchestrator reimplements the templates and sender config, and [[ADR-153 — Audit and Accountability]] loses the record. **Note how much of this is already implied** by ADR-101/106/012/142 — the ADR may be mostly a matter of stating the derivations and deciding (1). Source: user, 2026-08-02 (security base build).
<!-- SECTION:DESCRIPTION:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Migrated 2026-09-27 from `docs/backlog.md` line 445, section "Needs ADR", position 7 in that section (top = do next). The description is the original entry, verbatim.

2026-12-01: tier A (must be done by summer 2027) in docs/business/ROADMAP-2027.md; ordinal and milestone set from its timeline.

2026-12-13, the user's position (given in chat during task-347.2, recorded here, not yet worked through as a decision): each kind of mail gets its own subdomain of the company's domain, provided by the user for the own install: news.<domain> for marketing mail, system.<domain> for system mail (sign-in codes and the like), and later order.<domain> for anything sales-related (orders, transactional). This settles the domain split; transport, templating and triggering are still open here.

2026-12-13 interview, question 1 (may system mail fall back to the marketing sender): the user chose a, allow it and warn, as the code already does (backend/app/auth/service.py system_mail_from and the warning in deliver_code). No refusal at startup: a company with one verified domain must still be able to sign in. The own install sets SYSTEM_MAIL_FROM to an address on system.<domain>, and its runbook says why.

2026-12-13 interview, question 2 (an SMTP sender for system mail): the user chose a, later and on demand. The own install sends system mail through Resend from system.<domain>, a second verified domain under the same account. The ADR records SMTP as the intended fallback transport for system mail only; ADR-101/106 already keep it out of marketing sends because it cannot report bounces. task-76 keeps the SMTP adapter build until a company needs it.

2026-12-13 interview, question 3 (writing and triggering system mail): the user chose a. Each system email is a template file in the repository, filled with a few values (product name, sender, language, the code or link). Managers cannot edit them, because these mails decide who gets in. The platform always sends them; n8n or a CRM decides only when, by calling a platform action, and never composes or sends one itself (ADR-142), so the text and sender stay in one place and every send is audited (ADR-153).

2026-12-13: recorded as ADR-204 (Accepted). The runbook's settings table (docs/reference-deployment.md) now says to set SYSTEM_MAIL_FROM on system.<domain> and why. Left for later, not decided here: the provider-picker gate for a bounce-blind adapter (added with the first such adapter, task-76), and moving the inline sign-in HTML in deliver_code into a template file (ADR-204 point 3, first build step, not yet a task).
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Decided with the user in a three-question interview and recorded as ADR-204: system mail uses its own sender on system.<domain>, and falling back to the marketing sender is allowed and warned about, never refused; SMTP is the intended fallback transport for system mail only, built on demand (task-76); system emails are template files in the repository, which managers cannot edit, and only the platform sends them, with orchestrators deciding only when. The runbook's settings table now carries the sender rule. No code changed.
<!-- SECTION:FINAL_SUMMARY:END -->
