---
type: adr
status: accepted
topic:
  - architecture
  - consent
  - recipients
  - delivery
  - compliance
  - data-model
created: 2026-12-25
modified: 2026-12-26
source:
  - "Decided by the user in a chat session, 2026-12-25, question by question (task-135, task-231)"
  - "Carried over: AI-layer interview 2026-07-31 (Cluster 3, Q16); interview reviews of 2026-10-09; roadmap note of 2026-12-02"
depends_on:
  - "[[ADR-142 — Autonomous Workflows and the Automation Boundary]]"
  - "[[ADR-154 — Erasure and Retention]]"
  - "[[ADR-163 — Per-Channel Consent and Addressability]]"
  - "[[ADR-176 — A Negative Decision Outranks a Positive One]]"
  - "[[ADR-191 — Unsubscribe Is a Per-Message Token, a Confirm Page and One-Click]]"
  - "[[ADR-195 — A Transactional Send Skips the Opt-In Check, Never Provider Suppression]]"
---

## Status
Accepted

## Context

**"Why is this person not getting mail?" has no single answer today.** A person can be left out because they unsubscribed, because their address bounced, because they are in a reactivation cycle, or because the company may not contact them. Only the first two are recorded, and both are recorded as consent events. Queue task-135 asks for one auditable concept. Queue task-231 asks how a legal block differs from an ordinary "leave these people out" rule.

**Earlier records left this open on purpose.**

- [[ADR-142 — Autonomous Workflows and the Automation Boundary]] point 7 decided that systems can read, write and override a temporary exclusion. It left the data model and the reason codes open.
- [[ADR-163 — Per-Channel Consent and Addressability]] point 7 names suppression as stage 3 of the exclusion stack.
- [[ADR-176 — A Negative Decision Outranks a Positive One]] point 3 says there are two kinds of exclusion, editorial and legal, and that the model cannot tell them apart.
- [[ADR-195 — A Transactional Send Skips the Opt-In Check, Never Provider Suppression]] point 2 reads provider events as suppression until task-135 is decided.

**What the code does today** (read on 2026-12-25, not run).

- **Consent is an append-only event log.** The newest event counts per recipient, brand, channel and purpose (`ConsentEventDB`, `backend/app/recipients/db_models.py:39-100`).
- **Stage 3 has one rule:** a hard bounce or complaint reported by the provider, for a brand and channel, on any purpose (`backend/app/delivery/exclusion.py:257-280`). There is no manual or legal block.
- **"Stop everything from this company" writes one opt-out per brand and channel that exists at that moment** (`unsubscribe` in `backend/app/subscriptions/service.py:94-118`). Nothing stores the refusal for the company as a whole.

**Options the user was offered and did not choose.**

- *A "suppressed until" field on the person, with a separate log.* The two can disagree.
- *A field on the person, with the audit log as the history.* Erasure removes audit entries, and the history is harder to show.
- *Always an end date on a pause.* If a renewal is missed, mail goes out.
- *Companies declaring their own reason codes.*

The 2026-07-31 interview had leaned towards the field with a log. This record keeps what that interview was after, one place and always a reason, and changes the shape.

## Decision

### Decided by the user, 2026-12-25

**1. Pauses live in an append-only log of their own.**

- **It holds two kinds of event per person:** "paused" and "released".
- **Each event carries** a reason code, who did it, and an optional end date.
- **The newest event counts.** It works the way consent events do.

**2. A pause without a known end has a name and no end date.**

- **Example:** "in the reactivation cycle".
- **It holds until the system or person that set it releases it.**
- **The recipient page shows it.**

**3. The reason codes are one fixed list.**

- **The codes:** `unsubscribed`, `bounced`, `complained`, `source_block`, `fatigue`, `cycle`, `paused_by_person`, `manual`, `other`.
- **The list is the same in every installation.** New codes arrive with a release.
- **There is no free text.**
- **The list serves three things:** pauses, opt-outs and the note on a consent event.

**4. A legal block is a `source_block` entry on the person.**

- **It applies to every campaign.**
- **It cannot be overridden in an audience.**
- **Audience exclude rules stay purely editorial.** There is no second kind of rule.

This resolves what ADR-176 point 3 left inexpressible.

### Decided earlier, carried over

**5. From 2026-07-31.**

- **Consent is a hard floor.** Nothing overrides it.
- **Other suppression is soft.** An explicit, logged act can override it. Point 4 is the exception for a legal block. Provider suppression is discussed in the Notes.
- **A pause is not a consent status, and not an audience rule block.** It belongs to the person and holds across campaigns.

**6. From 2026-10-09: a refusal of everything from the company is stored company-wide.** Later automated grants, such as a CRM sync or an import, must check it. A fresh opt-in by the person still wins.

**7. From 2026-10-09: the emergency opt-out of one person from the recipient page belongs here,** as one audited act.

**8. From 2026-12-02: a blocking flag supplied by the source becomes an exclusion** in stage 3 of ADR-163's stack.

### Proposed by the session, not confirmed by the user

**9. The explicit, logged act that overrides a soft pause is a "released" event.** It lifts the pause. It is not an exception for one send.

**10. "The newest event counts" is read per pause, not across all of them.** A person can be in a cycle and be fatigued at the same time. Releasing one must not end the other, and must never lift a `source_block`.

**11. Only the source, or whoever is allowed to act for it, releases a `source_block`.**

## Consequences

### Positive

- **One place answers why a person is paused,** since when, by whom, and until when.
- **State and history cannot disagree,** because the state is read from the history.
- **A legal block is safe from editorial work.** Nobody can remove it by editing an audience.
- **A forgotten renewal does not send mail.** A named pause holds until it is released.
- **Codes hold no personal text,** so they can be shown, counted and kept in minimised form.
- **Reports compare across installations,** because every installation uses the same codes.

### Negative

- **A named pause can last forever.** If the system that set it stops running, nobody releases it. The recipient page shows it, but somebody has to look.
- **`other` explains nothing by itself.** Without free text, the reason behind it is not recorded.
- **A company with a reason of its own must use `manual` or `other`** until a release adds a code.
- **"Why no mail?" still reads two logs,** consent and pauses. The code list is shared, the storage is not.
- **Every send and every audience count reads one more log.**
- **The log is personal data.** It says something about a person's behaviour, or that a legal block exists.

## Notes

- **Accepted by the user on 2026-12-25. Nothing is built.** A final-design pass comes first.
- **Legal review is needed before real people's data is used.** The reason codes, `source_block` and the consent note are on that list. This record draws no legal conclusion.
- **An unsubscribe remains a consent event.** The code `unsubscribed` labels it. It does not move into the pause log ([[ADR-191 — Unsubscribe Is a Per-Message Token, a Confirm Page and One-Click]]).
- **Tension with ADR-142's addendum of 2026-09-24 on soft suppression.** That addendum says a system suggestion such as fatigue is better written as an exclusion segment than as a flag per recipient. It also says the override is removing that segment from the group. Point 3 puts fatigue on the person's log instead.
  - **This record governs how pauses are stored.**
  - **How a soft pause is overridden for one send is therefore open again.** Point 9 is a proposal and lifts the pause for all sends.
  - **The rest of that addendum stands:** a legal block is overridable by nobody.
- **Bounces and complaints do not become overridable.** ADR-195 point 2 stands: provider suppression applies to every send. The codes `bounced` and `complained` name the reason. They do not make it a soft pause.
- **The interim reading of provider events is due to be replaced.** ADR-163's addendum of 2026-10-11 says so once a store is decided, and ADR-195's Notes say the same. This record decides the log. How the provider's events reach it is not decided, so the current reading stays until the build replaces it.
- **ADR-176 is not superseded.** Its point 3 described the state of the model and asked for this record. Its point 2 still holds: the refusal wins.
- **The consent note** is recorded in ADR-163's addendum of 2026-12-25 (task-246). The same addendum drops the drift direction `crm_ahead` (task-314).
- **The accepted push wording is not a reason code.** Today it is stored only in the consent note. It needs a field of its own before the note is restricted (ADR-163, addendum 2026-12-25).
- **Not decided here.**
  - Whether soft pauses and `source_block` also stop transactional mail.
  - How a soft pause is overridden for one send only.
  - Whether a pause can be limited to a brand or a channel. Provider suppression is per brand and channel today, while a pause is on the person.
  - Whether bounces and complaints are written to the pause log, or stay consent events that carry the code.
  - Where the company-wide refusal of point 6 is stored, and what counts as a fresh opt-in by the person.
  - What the emergency opt-out of point 7 writes: a consent opt-out, a pause, or both.
  - How a source's flag arrives and how its removal releases the block.
  - Who may set and release a pause, and which permission that needs.
  - Who names a pause. A freely typed name could carry personal data, which point 3 rules out for codes.
  - Which code a consent grant carries. The list names reasons for not sending.
  - What erasure does to the log. [[ADR-154 — Erasure and Retention]] point 2 removes everything connected to the person by default. If the block goes too, a later import could bring the person back unblocked.
  - Passing pauses on to the CRM.
- **Decision log:** `docs/playbook-strategy.md` §5, entry of 2026-12-25, point 3.

## Addendum 2026-12-26 — each pause ends on its own, and erasure leaves no block behind

Decided by the user on 2026-12-26, in answer to questions this record had left open.

**1. Points 10 and 11 are confirmed.** Ending one pause ends only that pause, and the person gets mail again once all of them have ended. Only the source, or someone allowed to act for it, lifts a `source_block`. Point 9 is still a proposal.

**2. Erasure removes the pause log with the person, legal blocks and the company-wide refusal included.** Nothing stays behind to recognise the person by. The full reasoning is in [[ADR-154 — Erasure and Retention]], addendum 2026-12-26.

**The consequence.** If a source supplies an erased person again, they arrive as a new person. They are blocked only if the source supplies the block again.

This closes one item under "Not decided here" in Notes: what erasure does to the log. The others stay open. Nothing is built.

## Addendum 2026-12-26 — for push, a fresh opt-in is a click later than the refusal

Decided by the user on 2026-12-26, prompted by Codex's review note doc-47.

**For a push subscription handed in by a website, the time of the visitor's own click proves a fresh opt-in.** It wins over the company-wide refusal of point 6 only if the click is later than that refusal. If the click is earlier, or no click time is sent, the refusal stands. The full rule is in [[ADR-205 — Web Push Is the First Push Provider, Taken In Server to Server and Expired Per Address]], addendum 2026-12-26.

**Proposed by the session, not decided by the user:** a double opt-in confirmation is the person's own act on the platform's page ([[ADR-203 — Double Opt-In Is a Server-to-Server Signup, a Guest Entry and a Self-Confirming Page]]), so it needs no click time from a website.

This closes, for push only, one item under "Not decided here" in Notes: what counts as a fresh opt-in by the person. Where the company-wide refusal is stored stays open. The wording of point 6 is unchanged.

Not built. task-447 builds the test for an ordinary unsubscribe, and task-437 applies the same test to the company-wide refusal.

## Related ADRs

### Depends On
- [[ADR-142 — Autonomous Workflows and the Automation Boundary]] — the interface for temporary exclusion (point 7), whose data model this record decides.
- [[ADR-154 — Erasure and Retention]] — erasure reaches the log, and the consent proof is kept in minimised form.
- [[ADR-163 — Per-Channel Consent and Addressability]] — the consent event pattern and stage 3 of the exclusion stack.
- [[ADR-176 — A Negative Decision Outranks a Positive One]] — the refusal wins, and point 3's two kinds of exclusion.
- [[ADR-191 — Unsubscribe Is a Per-Message Token, a Confirm Page and One-Click]] — the unsubscribe, and "everything from the company".
- [[ADR-195 — A Transactional Send Skips the Opt-In Check, Never Provider Suppression]] — provider suppression applies to every send.

### Related
- [[ADR-188 — Audience Rules Are Flat, and May Read Engagement History]] — its wording already keeps legal opt-outs out of the exclude section.
- [[ADR-202 — The CRM Sits Behind an Adapter Contract, Called Through an Outbox]] — the path to and from the CRM.
- [[ADR-209 — Catalogue Items Are Archived, and Person-Related Records Are Pruned on a Schedule]] — the clean-up, which does not name this log.
