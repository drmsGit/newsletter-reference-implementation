---
type: adr
status: accepted
topic:
  - architecture
  - security
  - access
  - rendering
created: 2026-12-25
modified: 2026-12-25
source:
  - "Decided by the user in a chat session, 2026-12-25 (task-230)"
  - "[[Variant Editor - design interview]], Cluster 4, gap 26"
depends_on:
  - "[[ADR-168 — The Manager SPA Authenticates With Its Session Cookie]]"
  - "[[ADR-183 — A Snapshot Freezes the Composition and Every Delivery Records What It Got]]"
  - "[[ADR-191 — Unsubscribe Is a Per-Message Token, a Confirm Page and One-Click]]"
  - "[[ADR-199 — Inline Personalisation Is a Brand's Expression Dictionary, Substituted After Escaping]]"
---

## Status
Accepted

## Context

**Someone without a login cannot look at a draft today.** A manager may want a colleague or an outside reviewer to see an email before it goes out. Queue task-230 found no share link anywhere, and asked who may open one.

**What exists** (read on 2026-12-25, not run).

- **A preview for signed-in users.** `GET /snapshots/variants/{variant_id}/preview` builds what planning would freeze now, in memory, and stores nothing (`backend/app/snapshots/router.py:41-72`). It can render as a chosen recipient, or as nobody in particular.
- **Neighbouring links.** The unsubscribe link holds a random stored code, and opening it writes nothing ([[ADR-191 — Unsubscribe Is a Per-Message Token, a Confirm Page and One-Click]] points 2 and 3). The personal link stops recognising its reader after a set time ([[ADR-206 — A Personal Link Recognises the Reader on the Company's Own Website]] point 3).

**Options the user was offered and did not choose.**

- *Previews for signed-in users only.*
- *No link at all.*

## Decision

### Decided by the user, 2026-12-25

**1. Anyone with the link sees one draft, read-only.**

**2. The draft shows sample data and no real recipient.**

**3. The link expires after 7 days.**

**4. The link can be withdrawn** before that.

**5. It is nice to have.** It does not block the pilot.

### Proposed by the session, not confirmed by the user

**6. The link holds a random, stored code,** as the unsubscribe link does. It is not signed, so there is no key to configure. A stored code can be withdrawn.

**7. Opening the link changes nothing.** Mail scanners open links by themselves.

**8. An expired, withdrawn or unknown link gives the same answer.** It does not say whether the draft exists.

## Consequences

### Positive

- **A reviewer needs no account** to look at a draft.
- **A forgotten link closes itself,** and a wrong one can be closed at once.
- **No recipient's data leaves the platform** through a preview.
- **The link opens one draft and nothing else.** It gives no way into the platform.

### Negative

- **Whoever holds the link sees the draft.** A forwarded link works for the next person too, until it expires or is withdrawn.
- **Unpublished content can leak,** for example a price or a launch date.
- **A copy or a screenshot outlives the link.** Withdrawing it does not undo what was seen.
- **It is a new public route without sign-in,** so it is new attack surface.
- **A reviewer cannot answer in the platform.** Comments come back by other means.
- **Sample data is not what a reader gets.** Personalised parts may look different in the real email.

## Notes

- **Accepted by the user on 2026-12-25. Nothing is built.** A final-design pass comes first.
- **The JSON API stays behind sign-in.** The link needs a public route of its own, outside the guard of [[ADR-168 — The Manager SPA Authenticates With Its Session Cookie]], as the unsubscribe page has.
- **This widens what the platform shows without a login.** [[ADR-197 — Images Are Brand Assets, Served Publicly From an Unguessable Path]] point 3 calls images the only content served anonymously. That was true when written. ADR-197's Decision is not changed.
- **An image's own address outlives the link.** If the shared page loads library images from their public address, that address keeps working after the link has expired. The signed-in preview puts the images inside the page instead.
- **Approving stays behind sign-in.** The link shows a draft and approves nothing. [[ADR-142 — Autonomous Workflows and the Automation Boundary]] point 4 keeps approval links out of email.
- **There is no sample recipient today.** With no recipient chosen, a preview shows the fallback texts ([[ADR-199 — Inline Personalisation Is a Brand's Expression Dictionary, Substituted After Escaping]] point 13). Whether that is enough as sample data is for the final-design pass.
- **Not decided here.**
  - Who may create a link, and which permission that needs. The same for withdrawing one.
  - Whether the link shows the current draft or a frozen state. With the current draft, later edits are visible to everyone who has the link.
  - Whether creating, opening and withdrawing a link is audited.
  - Whether the 7 days can be changed.
  - Whether archived blocks and blocks chosen per reader (decision slots) show example picks.
  - What the shared page does with links inside the email, such as unsubscribe.
  - Whether push drafts can be shared too. The decision speaks of a draft; the question put to the user was about an email.
- **Decision log:** `docs/playbook-strategy.md` §5, entry of 2026-12-25, point 6.

## Related ADRs

### Depends On
- [[ADR-168 — The Manager SPA Authenticates With Its Session Cookie]] — the guard this link stays outside of.
- [[ADR-183 — A Snapshot Freezes the Composition and Every Delivery Records What It Got]] — the preview built in memory and never stored.
- [[ADR-191 — Unsubscribe Is a Per-Message Token, a Confirm Page and One-Click]] — the stored random code, and a page that writes nothing when opened.
- [[ADR-199 — Inline Personalisation Is a Brand's Expression Dictionary, Substituted After Escaping]] — what a preview shows without a recipient.

### Related
- [[ADR-142 — Autonomous Workflows and the Automation Boundary]] — no approval by link.
- [[ADR-197 — Images Are Brand Assets, Served Publicly From an Unguessable Path]] — the other content served without a login.
- [[ADR-206 — A Personal Link Recognises the Reader on the Company's Own Website]] — a link that expires.
- [[ADR-207 — The Standard Package Ships Three Content Blocks as Worked Examples]] — archived blocks in a draft.
