---
type: moc
topic:
  - architecture
  - code-map
  - onboarding
created: 2026-07-27
modified: 2026-07-27
---

# MOC - System Overview

> **New here? Start on this page.** This is the code-level onboarding map for the
> Omnichannel Orchestration Reference backend — enough to take the codebase over: what each
> module owns, how they connect, and *what to check when you change one thing*.
> It sits next to the [[MOC - Omnichannel Orchestration Reference]] (the *why* — ADRs) and
> [[MOC - Reference Implementation]] (what's built vs. deferred). This one is the
> *how the code is wired* view.

---

## How the documentation is layered

There are four places code is documented. Each answers a different question —
know which one to open:

| Layer | Answers | Where |
|---|---|---|
| **Technology explainers** | "What *is* this thing, why is it here, and what was rejected instead?" | `docs/implementation/` |
| **Module & flow pages** (this folder) | "How do the parts connect? What owns what? If I change X, what else breaks?" | `docs/architecture/Code/` (Obsidian) |
| **Swagger / OpenAPI** | "What HTTP endpoints exist, with what request/response shape?" | Run the app → `http://localhost:8000/docs` |
| **Docstrings & comments** | "How does *this function* work internally, and why?" | The code itself |

**The first row was missing from this table until 2026-09-20**, and the tier it
names had been unreferenced since it was written — no index, no CLAUDE.md line,
no link from anywhere. It assumes no prior architecture knowledge, which is the
one reader these pages do not serve: this folder's own stated audience is an
engineer ready to take the codebase over.

**Design rule that keeps this low-maintenance:** we document at the **module
level**, not the function level. There are hundreds of functions — a page per function
would rot the day someone renames one. Module boundaries and the flows between
them change rarely, so these pages stay true. Function internals live in
docstrings (the source of truth); we do **not** re-transcribe them here. The
endpoint list lives in Swagger, generated from the code — never hand-maintained.

---

## The system at a glance

The backend is a FastAPI modular monolith, one package per module. Data flows
left-to-right: content and recipients come in, get composed into a campaign,
personalized per recipient, rendered to HTML, sent through a provider, and the
resulting engagement feeds back as signals that shape the next decision.

```mermaid
graph LR
  subgraph Sources
    CONTENT[content]
    RECIP[recipients]
  end
  subgraph Compose
    CAMP[campaigns]
    MODREG[modules]
  end
  subgraph Personalize
    DEC[decision]
    OVR[overrides]
  end
  AUD[audience]
  subgraph Render
    REND[rendering]
    SNAP[snapshots]
  end
  subgraph Deliver
    DEL[delivery]
    PROV[providers]
  end
  INS[insight]

  CONTENT --> CAMP
  MODREG --> CAMP
  CAMP --> DEC
  DEC --> OVR
  RECIP --> AUD
  AUD --> DEL
  OVR --> REND
  DEC --> REND
  REND --> SNAP
  SNAP --> DEL
  DEL --> PROV
  PROV --> INS
  INS --> DEC
```

*Cross-cutting, not shown as flow nodes:* [[settings]] (app config, e.g. the send
cap), [[manager-client]] (the React SPA a manager uses) and [[frontend]] (the
older Jinja UI it is replacing).

---

## Modules by layer

Each links to its module page. One line = what it owns. Full detail is on the page.
[[brand]] is the exception: a cross-cutting concern with no directory of its own.

> `backend/app/automation/` and `backend/app/privacy/` contain no code and have no page.
> Their ADRs are accepted-but-unimplemented — a business finding, not a missing module.

### Sources — bring the raw material in
- [[content]] — the content catalog: reusable content records, categories, versions. Source of truth for *what can be said*.
- [[recipients]] — a **local projection** of CRM contacts (the CRM stays authoritative) plus consent status.

### Compose — assemble an email
- [[campaigns]] — a campaign (= one newsletter) with its variants, module instances, and decision slots. The structure, not the content.
- [[modules]] — the registry of email module templates (JSON manifest + HTML), drop-a-file plugin style. Defines what a "hero" or "img_left" module is.
- [[channels]] — the channel registry: a manifest per channel, and the cardinality rule that is the only genuinely channel-level fact. Channel is an attribute on the *variant*.

### Personalize — decide what each person sees
- [[decision]] — resolves a decision slot to actual content per recipient via pluggable **strategies**. The personalization engine.
- [[overrides]] — a manager's field-level edits on top of a resolved module, logged against the system's original pick (trust-building audit).

### Audience — decide who receives it
- [[audience]] — audience groups built from live **rule blocks** + manual pins; `resolve_audience()` turns them into a consent-gated recipient list.

### Render — turn structure + content into HTML
- [[rendering]] — the HTML render pipeline: CMS + static modules, rich text, inlined brand CSS (Outlook-safe).
- [[snapshots]] — freezes the render state (context + HTML) so a send is reproducible and auditable. A snapshot ≠ a send.

### Deliver — send it, through a swappable provider
- [[delivery]] — send instances + per-recipient delivery executions; orchestrates the actual send loop.
- [[providers]] — the provider boundary: outbound send adapters (mock, Resend) *and* inbound webhook normalization (engagement → canonical events).

### Learn — feed engagement back
- [[insight]] — turns engagement (clicks/opens) into per-category **signal contributions** (append-only, decay-on-read). Closes the loop into [[decision]].

### Cross-cutting
- [[settings]] — app configuration (e.g. `max_send_recipients`), editable in the UI.
- [[manager-client]] — the React SPA in the top-level `frontend/` directory ([[ADR-170 — The Manager Client Is a Plain React SPA, Not Next.js]]): one screen per area, typed against the JSON API from the OpenAPI schema.
- [[frontend]] — the older Jinja/Bootstrap admin UI in `backend/app/frontend/`. **all in one file, frozen** — documented as a [[frontend#Route index|route index table]], not per-route pages. Not the React client, despite the name.
- [[auth]] — who is calling, and may they do this here: brands, users × roles × brands, passwordless sessions, machine principals, and the one route→permission policy table. Every other module is ignorant that users exist.
- [[audit]] — the append-only accountability log. Deliberately separate from the domain history the product needs to function.
- [[ai]] — the AI capability layer: discovered tasks, manager-owned prompts, vendor adapters, and the token ledger that gates spend. Proposes; never applies.
- [[brand]] — **a concern, not a module** (there is no `backend/app/brand/`): the scope column that cuts across twelve modules, what carries it, what deliberately does not, and what leaks if a filter is dropped.

---

## End-to-end flows

The journeys that cut across modules. Read these to understand *behavior*; read
module pages to understand *structure*.

- [[Flow - Send a campaign]] — plan an audience → personalize → render → send → record. The spine of the system.
- [[Flow - Engagement to signal]] — a click webhook → correlated to a delivery → per-category signal.
- [[Flow - Audience resolution]] — rule blocks + pins → consent-gated recipient list.
- [[Flow - Decision and rendering]] — a decision slot → resolved content → rendered HTML.
- [[Flow - Override lifecycle]] — create → active → reset, with counterfactual audit.

---

## The special case: `frontend/router.py`

One file holds what is left of the Jinja admin UI ([[ADR-210 — The Jinja UI Is Retired Screen by Screen]]), frozen since task-50 (no new routes;
`backend/tests/test_jinja_freeze.py`). Documenting it per-route would be a page
per route, and those rot. Instead [[frontend]] carries a **route
index table grouped by feature** (Campaigns, Audience, Deliveries, …),
each row: method, path, what it does. The Jinja templates it renders live in
`backend/app/templates/`.

---

## Keeping this map honest (anti-drift)

- **[[Module dependency map]]** — a small, re-runnable script
  (`backend/scripts/gen_module_map.py`) reads the `import` graph and regenerates
  the "depends on / depended on by" edges, so the relationships on module pages
  are checked against the actual code, not memory. Re-run it after changing
  module boundaries:
  ```bash
  cd backend && python scripts/gen_module_map.py
  ```
- **Swagger is generated**, not written — the endpoint reference can't drift from
  the routes.
- If you rename a module or move a boundary, update *its* page and this map. If
  you change a function's internals, update the **docstring** — not these pages.

## Related
- [[MOC - Omnichannel Orchestration Reference]] — the ADR-backed *why*
- [[MOC - Reference Implementation]] — implemented / partial / deferred status
- [[MOC - Interview Prep Baseline]] — the review questions behind many decisions
