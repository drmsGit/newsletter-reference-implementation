# Positioning — gate state

**Status: statement adopted 2026-12-03** (task-375; decision log in
`docs/playbook-strategy.md` §5, 2026-12-03). Gate 1 is closed, with a
condition on public use below.

## The adopted statement (2026-12-03)

> For agencies and freelancers who build email marketing for mid-sized
> companies, [Product] is a single-tenant platform that runs on the client's
> own infrastructure and keeps the core in the client's hands: content and
> campaigns, and each automated content choice with a written reason. The
> client's CRM stays the customer record; consent is checked before every
> marketing send, per brand. The sending service and the AI sit behind
> written contracts, with one real provider and a mock each. The design
> decisions behind the code are written down, so the agency can tailor it
> and explain it to the client.

`[Product]` is the name the naming round (task-376) chooses; until then
`product.json` holds the working title.

**Conditions on public use:**
- ~~"tailor" is not said in public until the licence grants that right
  (task-313).~~ **Lifted 2026-12-03:** the code is Apache-2.0 and the docs
  CC BY 4.0 (`LICENSE`, `docs/LICENSE`), which grant it.
- **The demo must not contradict the consent clause:** task-404 (the demo's
  unsubscriber stays reachable) is fixed before the statement is shown
  beside a demo.
- **Wording that may grow only with code:** "per brand" becomes "per brand
  and channel" when a second channel sends for real; "one real provider and
  a mock each" changes when a second real provider exists. "Before every
  marketing send" is deliberate: transactional profiles skip the opt-in
  check (ADR-195).

**What it answers, and what it does not.** It survived two rounds of
`positioning-critic` (2026-12-03). The first draft claimed consent stayed
in the client's system and the CRM was a replaceable part, which
contradicts [[ADR-120 — CRM as Customer Source of Truth]]: the CRM owns
consent, the platform enforces it. The remaining strongest objection is
maturity ("Mautic is licensed, self-hosted and proven today"); it is not
fatal because the statement claims no maturity, and its differentiators
(a stored reason per automated pick, a written design record) are ones
Mautic does not offer. The drafts and both critiques are in the gitignored
`docs/business/decisions/positioning-drafts-2026-12.md`.

## What is settled
The *axis* is decided, even though the sentence is not. Recorded across
`docs/playbook-strategy.md` §5 and `docs/business-interview.md` (2026-07-12):

- Compete on **control, transparency, portability, teachability**.
- Do **not** compete on production speed. Klaviyo plus an AI agent wins that
  outright, and the small-shop-wants-speed persona is deliberately ceded.
- One speed **is** claimed: time to the first working integration, "a weekend,
  not half a year" (ADR-160 point 6; decided 2026-10-09, P2-F3). It is a developer
  claim, not campaign speed, and under rule 2 it must be demonstrable in the repo.
- The differentiators that survived the Klaviyo/MCP market shift: recipient-projection
  ownership, consent and suppression as a provider-independent enforcement point,
  provider independence, explainable decisioning, and the architecture itself as a
  teaching artifact.
- Since 2026-08-12 there is a candidate sharpening: the product is **content
  management and orchestration for any API-reachable channel**, not an email tool.
  This is the strongest available expression of pillar 3 for the Mittelstand
  segment — an adopter can connect a local letter shop no SaaS vendor will ever
  integrate. The omni-channel interview **closed 2026-09-01 (25/25)** and is
  written up as ADR-160–164, accepted 2026-09-12, with
  [[ADR-165 — Core Scope Is Channel-Neutral Content Orchestration]] superseding
  ADR-001 to make channel-neutral orchestration the formal core scope.
  **It is designed and accepted, not built** — only email is implemented.
  **Decided 2026-09-12: that does not clear rule 2 below, so this sharpening
  stays out of the headline claim until there is code.** The rule's bar is
  *demonstrable in the repo*, and accepted ADRs demonstrate a design, not a
  capability. Revisit when a second channel actually sends.
- **AI claims are bounded by what is built (decided 2026-10-09, P2-H3).** Until an
  EU-hosted AI provider adapter exists, a statement may claim "a swappable AI
  provider contract, with one worked example and a free mock", never "GDPR-friendly
  AI demonstrated" or "EU-hosted AI". The only real adapter today is a US vendor's
  (`backend/app/ai/adapters/factory.py`). The EU adapter stays deferred.

## What a candidate statement must satisfy
1. Names the primary audience (agencies and freelancers serving mid-market),
   not the end customer, since that is the economic buyer.
2. Makes no claim that cannot be demonstrated in the repo today — check against
   `docs/backlog.md` and the roadmap status table before adopting.
3. Survives `positioning-critic` without the strongest objection being fatal.
4. Does not drift onto the production-speed axis.

## Process
Draft options in `docs/business/decisions/`, one file, several statements, no
winner picked in the same pass. Stress-test each with the `positioning-critic`
agent. Adopt by writing the chosen statement into this file with a date, and
superseding rather than editing when it changes.

## History
- 2026-08-20 — file created; gate still open. `CLAUDE.md` had pointed here since
  before the file existed.
- 2026-09-12 — corrected the stale claim that the omni-channel interview was
  deferred; it closed and its ADRs were accepted. Rule 2 was tested against the
  result and **held**: designed-and-accepted does not count as demonstrable, so
  the omni-channel sharpening stays out of the headline. Gate still open — no
  statement adopted.
- 2026-12-03 — statement adopted (draft D3 of four, after two critic rounds),
  agencies first as rule 1 says, the demo's "the company keeps the core" as
  the claim. Gate 1 closed. To change it, supersede: write the new statement
  with its date above and move this one here.
