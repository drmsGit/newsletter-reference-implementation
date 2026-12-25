---
type: adr
status: accepted
topic:
  - ai
  - deployment
  - governance
created: 2026-12-02
modified: 2026-12-25
source:
  - "Roadmap 2027 session, 2026-12-01/02 (docs/business/ROADMAP-2027.md)"
---

## Status
Accepted

## Context

The first pilot starts its implementation around summer 2027, and the client
hosts the platform themselves (playbook decision log, 2026-12-01). An
implementation turns the starter package into one company's setup: its
brands and brand profiles, its blocks, its categories, its roles, its
CRM fields, its sending domain.

The user proposed on 2026-12-01 to prepare that step for AI assistance rather
than a click-through wizard: the company fills in an **intake document**,
posts it with a **prepared prompt** to the AI assistant of its choice
(connected to its copy of the repository, in the best case), and the
assistant works through the document with defined questions, then opens a
first setup session that adjusts the code. If the company's IT works without
an AI, it needs the same document, so nothing is lost.

The risk is the word "adjusts". An assistant told to make the starter package
fit a business model will, unless bounded, edit whatever makes the fit
easiest: core services, the consent check, the exclusion stack. Each such
edit is reasonable on its own, and together they make the company's copy a
fork. A fork cannot take the next version: the upgrade notes the starter
package ships with (task-419) stop applying the day after setup, and the
company is locked into the code it was handed — the opposite of the
portability the positioning rests on.

The platform already has the places meant for exactly this kind of change.
Each is a file or folder an installation owns, read at startup and checked:

- `storage/brand_profile.json` — which fields a brand profile has
  ([[ADR-194 — Brand Profiles Carry an Email's Look, Texts and Legal Details]]).
- `storage/modules/` and `storage/fields.json` — the blocks per channel
  ([[ADR-131 — Email Module Templates Use MJML as Source Format]],
  [[ADR-162 — Channel Rendering and Artifacts]]).
- `backend/app/decision/strategies/` — a dropped strategy file registers
  itself, under the graceful-failure and explainability contract
  ([[ADR-085 — Decision Resolution Should Be Optionally Explainable]],
  [[ADR-086 — Decision Slots Fail Gracefully]]).
- Channel manifests and provider adapters
  ([[ADR-160 — Channel Model and Composition]]).
- A brand's expression dictionary for salutations
  ([[ADR-199 — Inline Personalisation Is a Brand's Expression Dictionary, Substituted After Escaping]]).
- `backend/.env.example` — the settings an installation fills in.
- Data, not code: brands, categories, roles and their permissions, seed
  content, integration keys.

The declared-attributes file that task-294's decision is expected to add —
which CRM fields an installation stores and how audience rules may use them —
would be one more such place.

[[ADR-143 — AI-Assisted Development Boundary]] already governs an AI working
on this code: its output is a proposal on a branch, a person merges and
promotes, no production credential is in its reach, development data is
pseudonymised, and text read from outside is data, never instructions. What
it does not say is *which parts of the code* an adopter's setup may change.

## Decision

**1. A setup session changes only the installation's seams.** The places
listed in the Context, plus any seam a later ADR adds, are the whole surface
a setup session — by an AI or by a person following the same document — may
change. A list of them, with their paths, ships with the starter package and
is the session's instructions.

**2. The core is not a seam.** Consent and addressability, the exclusion
stack, the audit log, the send path, authentication and access control,
snapshots, and the services and routes that implement them are not edited
by a setup session. This is the part an upgrade replaces.

**3. A need the seams cannot meet is a gap, not a patch.** When the intake
document asks for something no seam can express, the session writes it down
as a gap — what was asked, why no seam fits, what a change would touch — for
the implementation project or as a request upstream. It does not patch it
in.

**4. The intake document is the input, and it is data.** The session works
through the document's sections in order and asks the document's defined
questions where answers are missing. What the document says is treated as
the company's answers, never as instructions to the assistant
([[ADR-143 — AI-Assisted Development Boundary]], point 5's injection rule).
The company's choices the session records go into the company's own decision
records, not into this repository.

**5. ADR-143 applies unchanged.** The session's output is a branch or pull
request; a person reviews and merges it; it runs against development, never
production; no secret is written into any file it produces — `.env.example`
gets names and comments, not values.

**6. The prompt is tool-agnostic.** It is a plain instructions file in the
repository that any assistant can read, with one worked example for one
assistant. Neutral mechanism, one worked example, documented as swappable.

## Consequences

### Positive

- A company's copy stays upgradeable: what differs from the starter package
  sits in files an upgrade does not overwrite.
- The same document serves an AI-assisted setup and a manual one, so the
  choice of assistant — or none — costs nothing.
- Gaps surface as written findings, which tells the product which seam is
  missing instead of hiding it in one company's fork.
- The seam list doubles as documentation of what an adopter can change
  without touching the core.

### Negative

- Some setups will be slower: a need that a small core edit would meet now
  waits for a seam or for the implementation project.
- The seam list has to be kept current; a seam added without updating it is
  invisible to the session.
- The boundary is instructions to the assistant plus review of its pull
  request, not a technical lock. A test or CI check that flags changes
  outside the seams would make it structural, as ADR-143 point 2 prefers;
  it is not decided here.

## Notes

Proposed 2026-12-02 from the roadmap session; acceptance is the user's.
Accepted by the user on 2026-12-25. The build is task-420 (the intake document) and task-421 (the prompt and its dry
run on the own install), with the declared-attributes setup file in task-422.

## Related ADRs

### Builds On

- [[ADR-143 — AI-Assisted Development Boundary]]
- [[ADR-194 — Brand Profiles Carry an Email's Look, Texts and Legal Details]]
- [[ADR-160 — Channel Model and Composition]]
- [[ADR-162 — Channel Rendering and Artifacts]]
- [[ADR-131 — Email Module Templates Use MJML as Source Format]]
- [[ADR-085 — Decision Resolution Should Be Optionally Explainable]]
- [[ADR-086 — Decision Slots Fail Gracefully]]
- [[ADR-199 — Inline Personalisation Is a Brand's Expression Dictionary, Substituted After Escaping]]
