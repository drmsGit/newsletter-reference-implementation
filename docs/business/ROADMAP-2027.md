# Roadmap 2027 — ready for the first pilot by summer

Written 2026-12-01, after the pilot demo ([[DEMO-2026-12-01]]) and the
decision of the same day in `playbook-strategy.md` §5. Replaces the dated
scope in [[BETA-SCOPE]] and the November list in [[PRESENTATIONS-2026-11]]
as the working plan. Which gates block public exposure is still recorded only
in [[LAUNCH-GATES]].

## The deadline, and what "ready" means

- **The pilot's implementation starts around summer 2027** (target here:
  2027-07-01). Q2 2027 holds the planning and business-case workshops with the
  client, including the talk with their IT about self-hosting.
- **By that date everything is ready:** the starter package as a released
  version, the own install running, the website and the playbook written, the
  brand and the marketing plan done.
- **Public launch comes at the pilot's go-live** (likely autumn 2027), so the
  launch can show a real case. Decided by the user 2026-12-01.
- **Client-specific integration is not on this roadmap.** Triggers from the
  CDP, push and in-app through their provider, the data exchange with the CDP
  and web interest are part of the implementation project (§5, 2026-12-01,
  point 3).

The queue follows this file: `backlog task list --status "To Do" --sort ordinal --plain`
reads in the order below. Tier A carries a milestone per window, tier B the
label `nice-2027`, tier C the label `after-golive`. Tier C sits in the new
ordinal range 4xxxxx.

## Tier A — must be done by summer 2027

In the order they have to land. The critical path is
**positioning → name → brand identity → website and socials**: naming
clearance has legal lead time nobody here controls.

### December 2026 — decide what the client and the agencies asked

| What | Task |
|---|---|
| The demo's open bugs | task-402, task-403, task-404, task-405, task-406 |
| Positioning statement drafted, tested against the demo feedback (gate 1) | task-375 |
| Licence for code and docs — the first thing an agency or client IT asks | task-313 |
| Install and implementation sketch, including where the data lives and the IT effort | task-374 |
| The answer on journeys and automated triggering | task-373 |
| Double opt-in: where a signup comes from | task-324 |

### January–February 2027 — install and the rules for real people's data

| What | Task |
|---|---|
| Run the reference deployment: install, health checks, logging, tested backup and restore (unparked) | task-347 |
| System mail: transport decided (ADR-204); the sign-in mail as a template file, sent from its own subdomain | task-123, task-436 |
| An integration-fired send measured end to end (the CDP triggers will use this path) | task-363 |
| Supply-chain review of the least-known packages | task-238 |
| Deletion and retention policy — decided 2026-12-25 ([[ADR-209 — Catalogue Items Are Archived, and Person-Related Records Are Pruned on a Schedule]]) | done: task-136 |
| Suppression and opt-out reason model, and the exclusion/blocklist split it blocks; includes a blocking flag from the source as an exclusion — decided 2026-12-25 ([[ADR-208 — A Pause Is an Event on the Person, With a Reason Code]]) | done: task-135, task-231 |
| Customer master data: which fields are stored, which stay in the CRM or CDP, which are carried or pulled. The intake document's questions follow from it — decided 2026-12-26 (ADR-212); the setup file is the build | task-294, task-422 |
| What a consent note may hold: a reason code, decided 2026-12-25, to be built. The stance on open tracking: each company's choice, off on the own install | task-246; done: task-353 |
| When and how the frozen Jinja UI goes — a package someone else runs should have one UI. Decided 2026-12-25: screen by screen, starting with an inventory | task-440; done: task-312 |
| Naming round and clearance, started as soon as the statement is adopted | task-376 |

### March–April 2027 — what real subscribers need; the Q2 workshops begin

| What | Task |
|---|---|
| Benchmark at 10k–100k recipients — a B2C client's IT will ask. It no longer decides about the send engine (task-127): the user moved that forward on 2026-12-26, because the pilot client mails over a million people | task-106, task-234 |
| Declared attributes: which CRM fields an installation stores, and how audience rules use them | task-422 |
| Double opt-in endpoint, built | task-409 |
| Pauses on the person with reason codes, and a source block no audience can override | task-437 |
| A daily clean-up of old sends, opens, clicks and login failures | task-438 |
| Erasure of a person, built to the policy | task-411 |
| Abuse protection for a public signup form | task-410 |
| Sending domain: SPF, DKIM, DMARC, public webhook URL | task-412 |
| End-to-end browser tests of the core flow, so upgrades can be checked by the client's IT | task-302 |
| Playbook: two or three client cases mapped to the pillars, the pilot anonymised as one (gate 9) | task-414 |
| Brand identity, once the name is cleared | task-416 |
| Intake document: what a company fills in before its implementation, master data included — ready for the Q2 workshops | task-420 |

### May–June 2027 — release and launch preparation

| What | Task |
|---|---|
| AI setup session: a prepared prompt that works through the intake document, bounded by ADR-201, tried on the own install in May | task-421 |
| Marketing strategy: messages, channels, content calendar, launch sequence | task-417 |
| Own website on the own install, signup through double opt-in | tracked outside this repository since 2026-12-24 (was task-418) |
| Playbook written (Phase 4C), ready to publish at go-live | task-415 |
| Starter package v1.0: release tag, changelog, upgrade notes, a page of what is in and out, the intake document and the setup instructions | task-419 |

### The setup session, and what it may change

Added 2026-12-02 at the user's suggestion: no click-through wizard, but a
prepared prompt. The company fills in the intake document (task-420), posts
it with the prompt to its AI assistant, and the assistant works through it
and opens a first setup session that turns the starter package into the
company's setup. Without an AI, the company's IT works through the same
document. [[ADR-201 — An Adopter's Setup Session Changes Only the Installation's Seams]]
(accepted 2026-12-25) keeps the result upgradeable: the session changes only the
installation's seams, and a need no seam meets becomes a written gap.

### Marketing, roughly

The positioning statement feeds everything; the brand follows the name. The
working assumption for channels, to be decided in the marketing-strategy task:
LinkedIn as the main channel (agencies and mid-market marketing leads are
there), a short screen-recorded demo, and the own newsletter sent from the own
install — the product used on itself. Accounts and handles are secured once
the name is cleared, and stay quiet until go-live; a "building in public"
warm-up before then is an option that task decides, not a plan.

## Tier B — nice to have, done along the way

Picked up between tier-A work when there is room. None blocks the pilot.

- **Demo polish:** task-407, task-408, task-390, task-391, task-394,
  task-395, task-396, task-397, task-398, task-399, task-400, task-401,
  task-361, task-393, task-108, task-92.
- **How-tos:** task-379 first (content across brands — the pilot is
  multi-brand), then task-364, task-380, and the integration guide for a
  website, a CRM and n8n (task-413, scoped by task-119).
- **Product:** task-348 (preference centre — decide in April whether the
  client wants it at go-live), task-442 (shareable preview link), task-80
  (A/B; brand profiles make design tests cheap), task-89 (bulk remove).
- **Cleanups and small decisions:** task-308, task-309, task-310, task-311,
  task-102, task-103, task-65, task-439 (archive instead of delete),
  task-314, task-441 (AI subject and reader-chosen blocks), task-366.
- **Playbook 4D:** how a company works with and evolves the package, the
  "AI-open" guide.

## Tier C — after go-live, or when a client asks or pays

**Belongs to an implementation project, not to the product before it:**
task-59 (inbound push), task-299 (follow-up sends), task-120, task-84 (sales and conversion
data; the client's field mapping itself goes in its intake document), task-66, task-335 (more
channels).

**By go-live it should be clear whether the starter package needs it, or only
some business models:** task-207
(facets), task-90, task-96, task-95, task-86, task-83, task-93 (audience and
AI refinements that need real signal data first), task-85 (DWH export),
task-104 (send-hygiene bundle), task-134 (transactional model), task-124,
task-126, task-114, task-130, task-225, task-226, task-336, task-107,
task-305, task-82.

**Only if a client asks or pays:** task-76 (an SMTP adapter for system
mail), task-99 (passkeys), task-131 (sponsored
slots), task-68, task-74, task-75, task-77, task-79, task-81 (AI cost and
model refinements), the second, EU-hosted AI adapter.

**Likely to be dropped — each to be confirmed by the user before it is
archived:** task-94 (brand and theming, which ADR-194's brand profiles appear
to have absorbed), task-87 (a tiebreak variant nobody has
asked for).

## Gaps this file opened as tasks

2026-12-01: sending domain (task-412); abuse protection for a public form
(task-410); the double opt-in build (task-409); the erasure build
(task-411); the integration guide (task-413); playbook cases (task-414) and
writing (task-415); brand identity (task-416); marketing strategy
(task-417); the own website (task-418); the v1.0 release (task-419).

2026-12-02: the intake document (task-420), the AI setup session
(task-421), declared attributes (task-422), and ADR-201.

2026-12-25, from the round of open decisions: task-437 to task-442. Closed:
task-117, task-125, task-135, task-136, task-230, task-231, task-312, task-353,
task-362, task-388. Dropped, confirmed by the user: task-128.
