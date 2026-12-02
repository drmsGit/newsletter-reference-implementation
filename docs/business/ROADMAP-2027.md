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
| System mail: decide transport, then build it on its own domain | task-123, task-76 |
| An integration-fired send measured end to end (the CDP triggers will use this path) | task-363 |
| Supply-chain review of the least-known packages | task-238 |
| Deletion and retention policy | task-136 |
| Suppression and opt-out reason model, and the exclusion/blocklist split it blocks | task-135, task-231 |
| What a consent note may hold; the stance on open tracking | task-246, task-353 |
| When and how the frozen Jinja UI goes — a package someone else runs should have one UI | task-312 |
| Naming round and clearance, started as soon as the statement is adopted | task-376 |

### March–April 2027 — what real subscribers need; the Q2 workshops begin

| What | Task |
|---|---|
| Benchmark at 10k–100k recipients — a B2C client's IT will ask; it also decides whether batching (task-127) becomes a must | task-106, task-234 |
| Double opt-in endpoint, built | new |
| Erasure of a person, built to the policy | new |
| Abuse protection for a public signup form | new |
| Sending domain: SPF, DKIM, DMARC, public webhook URL | new |
| End-to-end browser tests of the core flow, so upgrades can be checked by the client's IT | task-302 |
| Playbook: two or three client cases mapped to the pillars, the pilot anonymised as one (gate 9) | new |
| Brand identity, once the name is cleared | new |

### May–June 2027 — release and launch preparation

| What | Task |
|---|---|
| Marketing strategy: messages, channels, content calendar, launch sequence | new |
| Own website on the own install, signup through double opt-in | new |
| Playbook written (Phase 4C), ready to publish at go-live | new |
| Starter package v1.0: release tag, changelog, upgrade notes, a page of what is in and out | new |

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
  task-361, task-362, task-393, task-108, task-92.
- **How-tos:** task-379 first (content across brands — the pilot is
  multi-brand), then task-364, task-380, and a new integration guide for a
  website, a CRM and n8n.
- **Product:** task-348 (preference centre — decide in April whether the
  client wants it at go-live), task-230 (shareable preview link), task-80
  (A/B; brand profiles make design tests cheap), task-89 (bulk remove).
- **Cleanups and small decisions:** task-308, task-309, task-310, task-311,
  task-102, task-103, task-65, task-117, task-314, task-125, task-366,
  task-388.
- **Playbook 4D:** how a company works with and evolves the package, the
  "AI-open" guide.

## Tier C — after go-live, or when a client asks or pays

**Belongs to an implementation project, not to the product before it:**
task-59 (inbound push), task-299 (follow-up sends), task-294, task-119,
task-120, task-84 (CDP, sales and conversion data), task-66, task-335 (more
channels).

**By go-live it should be clear whether the starter package needs it, or only
some business models:** task-127 (batching — the benchmark decides), task-207
(facets), task-90, task-96, task-95, task-86, task-83, task-93 (audience and
AI refinements that need real signal data first), task-85 (DWH export),
task-104 (send-hygiene bundle), task-134 (transactional model), task-124,
task-126, task-114, task-130, task-225, task-226, task-336, task-107,
task-305, task-82.

**Only if a client asks or pays:** task-99 (passkeys), task-131 (sponsored
slots), task-68, task-74, task-75, task-77, task-79, task-81 (AI cost and
model refinements), the second, EU-hosted AI adapter.

**Likely to be dropped — each to be confirmed by the user before it is
archived:** task-94 (brand and theming, which ADR-194's brand profiles appear
to have absorbed), task-128 (syncing contacts to the sending provider, when
the CRM or CDP is the source of truth), task-87 (a tiebreak variant nobody has
asked for).

## Gaps this file opened as tasks

Sending domain; abuse protection for a public form; the double opt-in build;
the erasure build; the integration guide; playbook cases (4B) and writing
(4C); brand identity; marketing strategy; the own website; the v1.0 release.
