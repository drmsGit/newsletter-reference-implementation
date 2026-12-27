# Playbook & Architecture Strategy — Working Notes

**Purpose:** Running log of strategic decisions about the playbook/architecture project (positioning, monetization, design philosophy). Not an ADR — this is business/product strategy, not a technical architecture decision. Update as thinking evolves.

---

## 1. Project Vision

- Core output: a **playbook** (free website and/or ebook) teaching a vendor-neutral email marketing architecture.
- Explicit stance: **teach, don't sell a finished product.** Code ships "usable as-is, but meant to be tailored" — not a polished SaaS.
- Possible productized layer on top: a "fancy version" sold as a starter package (e.g. €199) for people who want a head start without building from the ADRs themselves.
- Monetization ladder (not required to work immediately):
  1. Free playbook/architecture → reach, community, credibility
  2. Productized starter package → low-friction entry revenue
  3. Workshops & consulting → main revenue path, especially for agencies
  4. Long-term hope: existing freelance consulting work gradually shifts into this project rather than needing to be a separate income stream from day one

## 2. Target Audience

- **Primary (economic buyer in practice):** agencies/freelancers serving mid-market clients — they have the technical capacity to act on the architecture and would attend workshops.
- **Secondary (the actual end customer / story):** German Mittelstand (KMU) companies that have outgrown Mailchimp but don't want Salesforce Marketing Cloud's cost and lock-in.
- Validation signal: already has real clients (as freelance consultant) and at least one agency expressing interest in this direction.

## 3. Core Pillars (client pain → architectural answer)

Derived from recurring client complaints, mostly from companies using Salesforce:

| Client pain                                                       | Architectural answer                                                                                                                              | Key ADRs                                                          |
| ----------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------- |
| "I can't see what and why the system is doing it"                 | Explainable decision resolution, snapshot reconstruction, signals instead of black-box ML                                                         | ADR-085, ADR-062, ADR-110–113                                     |
| "Anything complex (dynamic content, AI) needs developers"         | Modular, convention-based extension points — drop a file following a contract, the system picks it up (plugin-style, not no-code)                 | ADR-040/041 (override/guideline layer), decision strategy modules |
| "Standards don't fit my workflow, I build workarounds everywhere" | Architecture built on principles, not a fixed tech stack — IT can implement in whatever language/stack fits, as long as the contracts are honored | Cross-cutting; modular monolith approach                          |

This mapping is the spine of the playbook: every chapter should open with the client quote, then the principle, then the ADR, then code, then the deliberate extension point ("Ausblick"), then a real case study. *(Revised 2026-12-12, §5: the vision leads and each article is a principle; no opening quote, no "Ausblick".)*

## 4. Design Philosophy: Modularity = Convention-Based Extension, Not No-Code

Clarified 2026-06-24: the "I need developers" pain point is NOT solved by removing developers entirely. It's solved by making extension mechanical and well-contracted:

- **Templates/email rendering:** drop a new `2col_product.html` file with declared variables into a folder, it shows up in the frontend. Design language is extensible by convention.
- **Decision engine:** one file per strategy (`top_score.py`, `recipient_top_score.py`, etc.). BI teams already using Python/BigQuery for things like CLV can contribute new strategies as new files.
- **Audience/segmentation:** "intelligence decides who needs what" is the default; managers get bounded guidance/override options rather than full manual control.

**Open priority flagged:** for the decision-engine extension point to be safely "bring your own strategy," the plugin contract needs to be explicit and enforced — input/output shape, required graceful-failure behavior (return `None`, never raise — currently violates ADR-086), and how confidence/explainability is reported back. This is documentation + interface hardening work, not new features.

## 5. Decision Log

### 2026-06-24 — Override/Guideline Layer Philosophy

**Context:** ADR-040/041 (override layer) was flagged in the drift report as architecturally weak (overrides crammed into a JSON blob, no clean separation from structural config). This layer turns out to be doing double duty — it's both the content-override mechanism AND the human-governance guardrail over AI-driven segmentation. Decided to design this deliberately rather than patch it.

**Idealized position:** in a perfect world, there would be no override function at all — just clear guidance fed into the AI/algorithm so the output is inherently approvable and within guidelines. Trust the system, don't let humans hand-tweak it.

**Pragmatic reality:** this is unrealistic for the target market.
- Most marketing managers want to do the work themselves, not less of it. Only a minority are happy to "let the system decide" and accept imperfect pixels.
- Most manual tweaks marketing managers make are on details that don't materially affect outcomes — but the *psychological need to act* is real and must be designed for, not dismissed.
- Segmentation has the same dynamic: most companies choose audiences based on what they *believe* is right, not what the data says is right. True data-driven segmentation-acceptance is the minority case, not the norm — even though it's architecturally the "correct" default.
- A solution that says "you cannot override anything, not even a headline" will not be adopted by this audience, regardless of architectural correctness.

**Resolution (2026-06-24):** Don't frame this as "override vs. no override" — separate the override's *cost* from its *visibility*, and make every override feed back into the system as data. This turns the override layer into the engine of the core sales narrative: **managers do less and less over time, and trust the system more, because the system proves itself to them.**

Design principles adopted:

1. **Overrides are a "pin," not a rewrite.** A manager can override *which* content record fills a slot, or force-include a segment/recipient — but the underlying rendering/personalization logic stays system-governed. They get control over the thing they care about without breaking the structure/content separation the architecture depends on (ADR-013, ADR-031).

2. **Every override is logged with what the system would have chosen instead.** Not punitive — this is the foundation of the trust-building feedback loop. Goal: be able to show a client "you overrode 4% of sends; in 70% of those, the system's original pick performed equally well." This is the proof-point that justifies trusting the system more over time, and it doubles as the ADR-085 explainability audit trail for free.

3. **Friction is tiered by stakes.** Headline/CTA-level content overrides: cheap, one click, no friction (lets people keep the feeling of ownership where it doesn't hurt anything). Segmentation/audience overrides: slightly more friction (optional reason field, a visible "this differs from system recommendation" flag) — because that's the one place a wrong manual call can cause real damage (wrong audience, compliance, brand risk).

4. **"Let the system decide" is the default with a visible escape hatch, not a wall.** Pitch is never "you cannot." It's "the system proposes, you can always override anything — and over time we'll show you how often that was worth doing." This is the specific narrative that lands with Mittelstand decision-makers: smooth transfer of ownership from manager to system, never a forced jump.

**Data model implication:** instead of cramming overrides into `ModuleInstanceDB.module_data` (current state, flagged in drift report against ADR-040/041), introduce a dedicated override/event record: what was overridden, the system's original recommendation (content/segment it would have picked), who did it, optional reason, and downstream performance outcome once available. Small, well-scoped model — not a big lift — but it's the artifact that produces the proof-points the consulting pitch depends on.

**Related future concept (not yet to be designed, just captured):** a "co-occurrence recommendation" feature — e.g. "swap this content for that one; tracking shows these two perform well together when used in the same email." This is a natural extension of the same trust-building loop: the system doesn't just defend its own picks passively, it proactively surfaces opportunities while a manager is still actively building. Park this for later, but it belongs to the same design family as the override/recommendation loop above.

**Status:** design direction settled. Next concrete step: sketch the override-event data model (fields, relations to existing models).

### 2026-07-05 — Business-Assumption Triage Resolutions

**Context:** A business-strategy review (`docs/business-interview-baseline.md`) flagged 21 places where the ADRs/implementation quietly encode a business assumption rather than a neutral technical choice. Six of them were judged urgent enough to resolve now, ahead of near-term implementation work (override redesign, content versioning, decision-strategy config, the signal layer, system-suggested audience, and the still-open Snapshots/Rendering/Email-Modules review). Resolved in a dedicated business-decider-style conversation, not a technical one — decisions below, implementation left to the relevant technical sessions.

1. **Audience proposals are part of the same trust-building override mechanism as content — but the "do we need a shadow variant" question resolves differently for each, and only partially.** Workflow: manager builds the email/cycle → system proposes the audience → manager either trusts-and-sends, or adjusts (adds people manually and/or removes some of the proposed group, including partial removal when multiple criteria produced the proposal). **Audience overrides via addition (or full acceptance):** everyone in question actually gets sent to, and because engagement is tracked per recipient, the adjusted cohorts within one real send serve as their own natural comparison group — no system-built "shadow variant" is needed here. **Audience overrides via deletion/exclusion:** people the system proposed but the manager removed never get sent anything, so there's no real engagement data for them — the same open problem content overrides have, below. Flagged as a real gap but expected to be rare in practice (deletion happens far less than addition), so it's noted, not solved, for now. **Content overrides:** unresolved. If a manager replaces the system's chosen content, the system's rejected pick is never sent to anyone — there's no way to get real engagement data proving "the system's pick would have done just as well" without an actual shadow send (or equivalent), so the conflict this raises with [[ADR-021 — Variants Are Human Created Versions]] (variants are always human-created) remains genuinely open — not resolved by this session. Approval flow, separately: manual bulk sends always need an explicit "go ahead"; automated/recurring cycles need that approval once, at setup, with a "correct your proposal" adjustment path afterward rather than re-approving every cycle. Underlying reason this matters at all: left unchecked, marketing defaults to "this is interesting for everyone" nine times out of ten — as content volume grows, that becomes recipient fatigue. The system's job is to prove that a narrower, genuinely-interested audience outperforms "send to everyone," so managers adopt narrower targeting willingly rather than being forced into it.

2. **Overrides (content and audience both) should stay as low-friction as possible, on purpose — not tiered by category.** The original design (2026-06-24 entry above) tiered friction by category: content edits cheap, audience/segment edits given more friction "because that's the one place a wrong manual call can cause real damage." That's superseded: friction should be low across the board, because the trust-building feedback loop (showing managers "here's what would've happened") only works if people actually use the override freely. The real friction trigger is **scale/anomaly**, not category — a manager drastically overriding an *already-trusted* system proposal (e.g. inflating a 500-person segment to 200k) is the actual risk case worth a "why are you doing this" prompt, regardless of whether it's a content or audience override.

3. **MJML remains the right call for email module templates, confirmed deliberately.** New modules are built rarely — mostly once at initial setup, then only when marketing requests a genuinely new feature; full branding refreshes happen roughly once every five years. The team currently doesn't know MJML, but "fix once (accessibility updates, Gmail rendering quirks), apply everywhere" against years of low module churn justifies the one-time learning cost. Also confirmed: this never creates a frontend-lock-in problem for the *marketing manager* composing an email, because that person never touches MJML (or raw HTML) either way — only the developer/technically-skilled-designer team building reusable modules does, which was always MJML's intended audience. The current 100%-raw-HTML implementation state reflects prioritization (hasn't been urgent), not a reversal.

4. **A lightweight approval/roles stand-in belongs in the POC now; full roles-and-rights is later.** Confirmed a real approval concept is wanted (not just a one-click "publish") — prospective clients will ask for this regardless. Two-person approval ("maker-checker") should be an **optional toggle**, so a small team can have one person both build and approve without the system forcing a second reviewer that doesn't exist on their team.

5. **Personalization should generally win by default, with a named escape hatch for commercial priority.** Default: "what this person seems to like." For cases where personalization should be overridden entirely — sales pushing a last-minute must-show item, or partner content with a contractual minimum-placement guarantee — a **new, distinct concept** is needed rather than tuning the personalization-weighting formula: a "guaranteed placement" slot that sits outside personalization ranking. This is deliberately not the same mechanism as a manager override (different trigger — a business/contractual guarantee, not a one-off judgment call; often a different owner — sales/partnerships, not the person building the email). Not yet designed; captured in `docs/business-interview-baseline.md` §M1.

6. **Engagement signals: open, click, and conversion all count as positive interest; unsubscribe counts as a genuine negative signal.** Conversion tracking availability depends on the adopting company's own capability; open and click are always available (click weighted more heavily, open treated as the least reliable signal). Unsubscribe and spam-complaint are treated as the same event (providers already normalize both to "unsubscribe"), and are deliberately scored as *negative* interest — philosophy is "better to stop emailing someone who's checked out than keep pushing," not squeeze every last send out of a disengaged recipient. Related idea surfaced, explicitly flagged as likely beyond POC scope: a "pause/snooze" option (temporarily stop, re-approach later) as a softer alternative to a hard unsubscribe — captured in `docs/business-interview-baseline.md` §M2. Signal weighting itself: ship sensible defaults, let companies retune once they trust the system and understand the intelligence behind it — same pattern as the decision-strategy weighting question above.

**New concepts captured, not yet scoped:** guaranteed placement / sponsored slots (item 5); pause/snooze subscription (item 6). Both logged to `docs/backlog.md` for future design work, not near-term builds.

**Status:** five of six business assumptions resolved as decisions; the sixth (item 1, override-outcome validation) is only partially resolved — settled for audience overrides via addition, still open for audience deletions and, more importantly, for content overrides, where the shadow-variant/ADR-021 conflict remains unresolved and needs its own follow-up decision. Implementation (override schema redesign, content versioning/approval gate, decision-strategy config shape, signal layer, system-suggested audience flow, MJML compiler wiring) is separate follow-up work, tracked in `docs/backlog.md` and the ongoing `/interview-review` pass — not done in this session.

### 2026-07-11 — Business-Assumption Triage Resolutions (continued)

**Context:** All four technical `/interview-review` clusters are now fully cleared, unblocking a return to `docs/business-interview-baseline.md`'s remaining 🟡 deferred findings via the new `/business-review` command.

1. **AI governance level becomes per-capability configuration, not a fixed architectural stance ([[ADR-080 — Human-governed Taxonomy Before AI Selection]] / [[ADR-081 — AI Ranks Within Governed Candidate Sets]] / [[ADR-082 — AI May Recommend but Not Publish]]).** These three ADRs are really three separable gates — (1) does AI need a human-built taxonomy to work within, (2) does AI only rank within a given candidate set or can it also expand it, (3) does AI's output need human approval before it takes effect. Rather than one fixed governance philosophy, each gate becomes a config setting. The current ADR-080/081/082 posture (human-governed, human-approved) is the **default**, matching the target Mittelstand buyer persona — but a company with fewer people and more trust in AI can loosen individual gates via config, without forking the code. Underlying tension this resolves: different customer segments genuinely want different amounts of AI autonomy (more trust/fewer people vs. more control/more risk-aversion about miscommunication), and an open-source architecture meant to be extended shouldn't force one posture on everyone.

2. **AI capabilities become separate pluggable extension points — content categorization, content generation, and audience/recipient analysis are not one monolithic "the AI."** These are genuinely different ML problems best served by different models/approaches. This directly reuses the pattern already established for the provider layer (see provider-plugin-strategy decision) — keep the architecture model-agnostic, ship one worked reference implementation per capability for the playbook/proof-of-concept, and let real adopters bring their own model rather than maintaining a library of AI-vendor integrations. The always-available fallback ("a marketer can just export the catalog and use an external AI tool manually") stays true regardless of what's built, but that's exactly the *ungoverned* pattern pillar #1 of the strategy ("I can't see what and why the system is doing it") exists to replace — it's the fallback, not a reason to skip building the governed version.

**Status:** Directional decision only — doesn't unblock building this now, since it's still gated behind Phase 3C (signal layer) → 3D (AI-based audience selection). Changes *what* gets built when that phase arrives: a per-capability guard-config layer over pluggable AI extension points, not a single fixed AI philosophy baked into the architecture. Full classification detail in `docs/business-interview-baseline.md` §E1.

3. **"Email must not be sent if no meaningful content remains" ([[ADR-086 — Decision Slots Fail Gracefully]]) needs no architecture rethink or company-level policy toggle — challenged and closed.** The "cadence matters more than relevance" counter-case is narrower than it first reads (mostly just pure news-style newsletters, which almost always have enough content anyway, and non-engagement is itself useful preference signal, not pure loss). More importantly: **the composition model already guarantees content by construction if a company wants it** — a `ModuleInstanceDB` bound directly to a `content_record_id` (not a decision slot) always renders regardless of decision-slot outcomes, so including one static content block alongside dynamic modules is a zero-new-architecture guarantee. A fully-empty email requires every module in a variant to be decision-slot-driven *and* all resolve to nothing — a composition the marketer chose. Even then, a company can write its own decision strategy that never returns `None`, using the existing strategy-plugin system. Only surviving item: a small, optional defensive safety-net check (refuse/alert if a rendered email ends up with zero content modules, purely to catch accidental misconfiguration) — logged to `docs/backlog.md`, not treated as a business-policy question because it isn't one. Full classification detail in `docs/business-interview-baseline.md` §E3.

4. **A minimal, CRM-synced consent gate belongs in this architecture — not a CRM replacement, but not fully deferrable to "CRM ↔ provider" either ([[ADR-004 — Privacy Operations as a First-Class Architectural Concern]] / [[ADR-122 — Minimal Consent Model Required]]).** `RecipientDB` gets a flat `consent_status` field sourced from the CRM (already permitted — [[ADR-126 — Maintain Local Recipient Projection]] explicitly lists "communication preferences" as an allowed projection field), plus a consent-sync log to detect drift if CRM↔platform sync ever fails ("CRM says no, platform still says yes" needs to be detectable, not silent). Reason this can't just be "trust the CRM↔provider connection": some providers (e.g. Selligent) ignore opt-outs entirely on API-triggered sends, treating them as transactional — relying on the provider to enforce consent means a provider-specific workaround, exactly what the provider-abstraction layer exists to avoid. **Filtering happens at audience-resolution time, before decision/rendering run at all**, for two converging reasons: legally, GDPR's definition of "processing" is broad enough that running decision-engine scoring against a non-consenting recipient's data could itself require its own legal basis, not just the final send (needs real legal review for production, this is architectural reasoning, not legal advice); and — the sharper business reason — as decisioning increasingly routes through paid AI models or automation platforms (e.g. n8n), running a decision pass for people who'll never receive anything is wasted spend, not just wasted compute, and that only gets worse as AI/token costs rise. A related, separate idea — the decision engine giving cost/token feedback before running an AI-driven batch — is tracked as its own new concept (`docs/business-interview-baseline.md` §M3), not folded into this decision. Full classification detail in `docs/business-interview-baseline.md` §F1.

5. **Sender reputation ([[ADR-106 — Bounce and Complaint Feedback Is Mandatory]]) is essentially universal for this architecture's real adopters, not a narrow commercial-marketing bet — the original "context-specific, low-volume/internal use exempt" framing was too hedged.** Domain/IP reputation is typically shared across everything sent from that domain unless deliberately isolated onto separate subdomains, so marketing complaints can block transactional mail on a shared domain; and even isolated transactional-only sending isn't safe, since recipients marking those as spam degrades that stream's own reputation regardless of the sender's own classification. More fundamentally, this architecture already assumes campaign-scale sending (ADR-125's minimal path requires a CRM + Content Catalog before a single email goes out) — a genuinely tiny/personal-scale sender wouldn't be using this system, they'd call a transactional API directly. What's genuinely still deferred is pure implementation sequencing (no real provider adapter exists yet to receive bounce/complaint webhooks), already tracked. **New, concrete addition now that F1 (consent) is resolved:** a bounce/complaint event should update the recipient's `consent_status` and relay back to the CRM if there's no direct CRM↔provider webhook, and separately feed the Insight layer as a content-quality signal — two distinct reactions to the same event, folded into the existing provider-adapter-layer Feature in `docs/backlog.md`. Full classification detail in `docs/business-interview-baseline.md` §F2.

6. **A real provider integration is required before public launch — not optional, not context-specific ([[ADR-100 — Provider Layer as Send and Feedback Adapter]] / [[ADR-101 — Provider Capabilities Are Explicit]] / [[ADR-105 — Provider-Specific Data Must Not Be Architecture-Critical]]).** "Provider independence, no vendor lock-in" is a core pitch claim and is currently untested against any real vendor (only `MockProvider` exists). Deliberately sequenced late in POC development — after remaining frontend work — specifically because it costs real money (paid ESP account, sending-domain setup). Asymmetry confirmed: outbound (send) is close to easy, the adapter pattern already exists via `DeliveryProvider`/`MockProvider`; inbound (webhook/engagement) is more involved — that adapter contract doesn't exist at all yet, and needs webhook signature verification, retry/idempotency handling, and a stable public HTTPS endpoint beyond just data-shape translation. POC will use an existing domain rather than register a fresh one purely for this, accepting warmup happens on that domain — open follow-up on whether a dedicated fresh domain makes more sense given it'll be needed for the architecture's own public playbook/marketing anyway (domain warmup has real calendar lead-time independent of code). Full classification detail in `docs/business-interview-baseline.md` §H1.

### 2026-07-31 — AI Layer Design (Clusters 1, 2, 5 → ADR-140 / ADR-141 / ADR-144)

**Context:** A forward-design interview (`docs/architecture/interview-prep/AI Layer - design interview.md` — 5 clusters, one per planned ADR) worked through *what* the AI layer is before writing it, building directly on the 2026-07-11 directional decisions (per-capability AI governance config; AI capabilities as pluggable extension points). Clusters 1 (foundational), 2 (Mode A in-app actions) and 5 (data/model/cost governance) are now settled and written up; Clusters 3 (Mode B autonomous workflows) and 4 (Mode C dev-time) remain open.

1. **The trust layer is reframed ([[ADR-140 — AI Capability Layer]]).** "AI proposes, human governs" is realized as **direct write by default — reversible + audited + a human can interfere — NOT "everything is a pending proposal."** Routing every AI action through the override queue would force it to evaluate *all* campaigns (token/performance cost) and bury managers in approvals. Approval is instead a **per-task setting** (auto-apply vs require-approval), enabling graduated trust. AI plugs in behind the existing seams (provider-adapter + plugin-registry), stays optional per capability, and always has a global kill switch. Prompts are **frontend-editable, content-style versioned, manager-owned** — the dev owns only a thin per-task scaffold; a global "DON'T EVER" guardrail file holds negative constraints. Audit logs the standard fields + the published prompt-version id.

2. **Mode A — in-app assistive actions ([[ADR-141 — In-App Assistive AI Actions]]).** A task-plugin contract (scaffold declares inputs / output / where-it-lands + references to the manager-owned prompt, model, guards, approval mode); build 2–3 tasks concretely, then extract the registry. First three, built 2 → 1 → 3: **subject/preheader** (easiest first win), **auto-tag** (ADR-080 propose-govern), **content-suggestion-with-reasons** (ADR-081 ranks-within-governed-sets). One reused accept/reject inbox (the same approval surface Mode B will use). AI output is an **unpublished draft**; publishing is the governed step. **Architectural guard:** AI generates a bounded set of *shared* variants, **never per-recipient content on the fly** — per-recipient personalization stays with the decision engine + merge variables, so the approval surface can't explode.

3. **Cross-cutting data / model / cost governance ([[ADR-144 — AI Data and Model Governance]]).** An `AIProvider` adapter (mirrors the send adapter; ship Claude + one EU worked example so "GDPR-friendly is possible" is demonstrated). **No residency warning flag** — we take no data-protection liability; the company chooses provider/residency, we default to minimization. **PII line:** per-task, default no raw PII to the model (personalize via merge variables, ADR-005), opt-up under a DPA and logged. **Cost cap:** warn → hard stop, per role/user, enforced as a **pre-call gate** — each task's worst-case total (`count_tokens(input)` + its output ceiling) is computed before running, and any task that wouldn't fit under the remaining cap is refused *before it starts* (so a near-limit stop lands between tasks, never mid-task; a running task that hits its own output ceiling still shows the partial). Buffer is **configurable and role/permission-bound**. Per-run estimate dropped from the UI. Phase-1 MVP stops here; an opt-in "keep going, pay per token" overage mode + richer controls = future "AI extra package".

**Also:** [[ADR-003 — Human-Guided Marketing, AI-Optimized Delivery]] updated to reference this realization and moved proposed → accepted.

**Status:** Clusters 1/2/5 decided and written as ADR-140/141/144 (accepted as design decisions; phased implementation with the Mode-A build). Full question-by-question record in `docs/architecture/interview-prep/AI Layer - design interview.md`.

### 2026-07-31 — AI Layer Design, Part 2 (Cluster 3 → ADR-142)

**Context:** Same-day continuation of the AI-layer interview — Mode B, autonomous workflows and the automation boundary — written up as [[ADR-142 — Autonomous Workflows and the Automation Boundary]].

1. **The boundary is organisational before it is technical.** Automation is usually **not marketing's department**: the automation/IT team owns the flows and "just wants the system to send the right email", while marketing owns the platform and "just wants the platform to do the flow". Flows always need real orchestrator-side expertise, and there is no way to "prompt" a flow into existence from this architecture. **Principle adopted: whatever lets the platform work independently wins** — every orchestrator-triggerable action must also be triggerable in-app, and the platform stays fully usable with *no* orchestrator at all.

2. **Approval: the platform holds the pending action; approving executes it.** The flow calls an action, receives "pending", and finishes — no long-running orchestrator state. Reuses Mode A's draft→publish and the same approval inbox. **Email/push notify only — never one-click approve links**, because scanners prefetch links in email (the same bot behaviour ADR-132 already accounts for), so a link could approve a full-audience send unattended. Pending actions expire; an action history (approved/rejected/expired) is required.

3. **Ship one worked example, not a workflow library** — and **no custom n8n node** (the connector *is* the documented REST API). Two artifacts, two value stories: a **deliverability-anomaly alert** (read-only quick win — "it improves daily business too", and it addresses the real gap that with current platforms you often never learn a deliverability problem exists) and the **automated audience suggestion → approval inbox** (the marketer's value story). Everything else is documented as vendor-neutral call sequences.

4. **Champion/challenger at the email level was evaluated and dropped.** You cannot A/B a *rendering* when personalization produces N renderings per send, so "how much system-generated content before the test stops making sense?" has no answer by construction. **Testing moves up to the strategy level** — the same audience-suggestion workflow with a different goal and prompt, which doubles as a live demonstration of ADR-140's frontend-editable prompts. Plain human-driven A/B testing stays a normal product feature (new backlog item). Consequence: the parked shadow-variant/counterfactual item lost its candidate solution — noted there so it isn't re-proposed.

5. **Fatigue is deterministic, not predicted** — a downward trend in engagement **rate relative to the recipient's own baseline** (not an absolute "below X%", which punishes someone whose normal is every tenth email), computed from *undecayed* contribution counts and needing both the signal and delivery tables. Thresholds, window and exclusion duration are manager-adjustable settings.

6. **New restraint principle — don't over-commit ADRs to unvalidated detail.** "AI tunes the system's own parameters" is named and documented but **deliberately not built**: a general capability claim needs no proof implementation, and committing an ADR to a detailed mechanism before 1.0 runs and a beta has happened risks locking in something a real deployment invalidates.

**Also spun off (`docs/backlog.md`):** a suppression / opt-out **data-model ADR**, and an **A/B component + random split** POC feature. **[[ADR-021 — Variants Are Human Created Versions]] clarified** — it constrains *granularity*, not *authorship*; it had been misread twice as forbidding AI-drafted variants.

**Status:** Cluster 3 settled and written as ADR-142.

### 2026-07-31 — AI Layer Design, Part 3 (Cluster 4 → ADR-143) — interview closed

**Context:** Final cluster — Mode C, AI-assisted *development*. Unlike the other four this one is **evidence-based rather than speculative**: the architecture has been built this way for months, so the decisions come from lived practice (including a guardrail that was violated and corrected).

1. **The audience is not only developers.** The realistic risk case is a **marketer vibecoding** against a dev environment. Any boundary assuming a disciplined engineer on the other side is designed for the wrong user.

2. **Enforcement must be structural, not procedural.** "The AI is *told* not to touch prod" depends on compliance and fails under a mistake or an injected instruction — it *did* fail once here (a `backend/.env` grep, caught and corrected). The robust form is that **the production credential isn't present in the environment the AI can reach**; rules are the backup layer, never the primary one.

3. **"Dev environment" usually means "a copy of production" — so a rule isn't enough, we build a guard.** Every company the user has worked in or for ran a *pseudo*-dev environment with copied live data, which forces permanent caution inside the environment that exists so nobody has to be cautious. Under Mode C that also silently breaches ADR-144. Decided: **deterministic pseudonymization** (not hashing — a hash protects the data and destroys the reason to have a dev environment), **schema-declared PII fields** (the same metadata ADR-144's per-task filter already needs — one declaration, two consumers), an **exempt-domain allowlist** (multiple domains, so provider and campaign testing still work) with **non-routable addresses for everyone else**, and a **loud DEV assertion that reports what it exempted**. Chosen over a third `dev → testable → prod` environment, which costs infrastructure and merely relocates the risk. Bonus: it also closes the gap that **environment separation cannot contain outbound email**, since DEV then holds no deliverable customer addresses.

4. **Deployment stays vendor-neutral by the same rule as everything else.** Code moves dev→prod, configuration doesn't; two code stages are handled by **pointing each environment at a version** (DEV tracks `main`, PROD pinned to a tag), so promotion and rollback are pointer changes rather than hand-edits. **Git is a protocol, not a vendor** — lock-in would come only from making one provider's CI the sole promotion path, so: neutral mechanism + one worked example + documented as swappable. The ADR requires only that a **human-gated promotion exists and the AI has no path to it**.

5. **Supported dev tasks are first-class; ad-hoc is best-effort** — where "supported" means a declared contract + a worked in-repo example + tests that verify it. The insight: **the seams AI can generate against are the same seams a human can extend**, so the supported list is just the seam list the playbook publishes anyway — and if AI can't generate against a seam, that seam is probably underspecified for humans too.

6. **Same discipline as human code, plus an ADR-flagging duty — and that duty is a capability, not a guardrail.** AI must flag when a request contradicts an ADR rather than silently implementing it (already codified in `docs/CLAUDE.md`). **A human developer will never track 60+ ADRs as reliably as an assistant holding them all in context — silent violations happen with humans too, probably more often.** This is what turns the ADR set from aspirational documentation into an actively enforced constraint, and makes `docs/CLAUDE.md` the live artifact behind the "AI-open package" idea in §4D below.

**Also spun off (`docs/backlog.md`):** the **dev-data pseudonymization guard**; and the existing send-guardrail item gained a second rationale (Mode-C containment, not just accident prevention). **Deferred to a separate Security chapter:** secret-storage services, GDPR/ISO, login/SSO, user roles.

**Status: the AI-layer interview is closed.** All five clusters are decided and written up as **ADR-140 / 141 / 142 / 143 / 144**. Implementation is phased, starting with Mode A.

---

### 2026-08-02 — Security Chapter, Part 1 (tenancy, access, brands) — interview OPEN

**Context:** The Security chapter was promoted from "parked" to next-up because it is the only named blocker on 4C (write & publish), and because user/role authentication has the widest blast radius left — cheaper to define before more surface is built. Worked as a design interview, one question at a time. **These are recorded decisions, not yet an ADR;** the interview is still open (see Status below).

1. **Single-tenant, definitively.** One install = one company. Several brands of the *same* company may share an install, but no agency runs multiple clients on one system — the agency helps a company host on the company's own servers and helps operate it. Consequence: no tenant filter on any query, and GDPR separation is a deployment boundary rather than a code one. Multi-tenancy is the one thing that cannot be retrofitted, so it is being ruled out deliberately rather than by omission.

2. **Three seeded roles over a permission model, not a role enum.** Admin (settings, users, keys, provider/AI config) · Manager (campaigns, content, audiences, sends, AI actions) · Viewer (read-only). The three ship as a **preset**; roles and permissions are rows, so a company can add roles or manage sub-level permissions without touching code — same convention-based-extension posture as the strategy and template plugins. Explicitly **not** modelling the average company's org chart: companies mostly run everything as admin, or bring their own scheme. Assignment is **(user × role × brand)** — one mechanism serving both role and brand scoping rather than two systems side by side. The **agency operator is not a role**: they are an external Admin or Manager, distinguished by audit accountability, not capability.

3. **Brands are a scope, not a hierarchy** — "like categories". A switcher in the top navigation; content and branding differ per brand, most everything else carries over. **The GDPR-separation case gets no option at all:** if a company must keep brand A's and brand B's people apart, they run *two installs*. Shipping a mixed-but-supposedly-separated mode would imply we had judged it compliant — exactly the liability [[ADR-144 — AI Data and Model Governance]] §3 refuses. A company that wants it anyway changes its own code. **The visual-only case must stay degenerate:** a company using brands purely as a skin needs only theme selection, so one implicit default brand exists and the machinery stays invisible until a second brand is created.

4. **Consent splits by purpose, not by brand.** The transactional question forces the restructure regardless — marketing opt-in and transactional basis are different permissions on the same person — so the axis is *purpose*, with brand carried alongside on the grant rather than partitioning the data. The **selectable audience derives from the permission table**. This absorbs a substantial part of the transactional-sends Needs-ADR item (flagged there as a possible adoption dealbreaker). **Known cost:** `RecipientDB.consent_status` is a single field today, with the consent gate built on it in `resolve_audience` and `execute_decision_slot` — this makes it a relation, a real change to shipped, working code, and far cheaper now than after brands exist.

5. **Signals are shared at person level; content candidates are scoped.** Brands are presentation, so engagement is engagement — and a recipient moving from brand A to brand B arrives with useful history rather than as a stranger. The accident to prevent is *content* leaking across brands via those shared signals, so candidates **default to the sending brand**. Safe by construction, with widening a deliberate and visible act — the same idiom the architecture already uses for the mock-provider default, ADR-144's PII line, and the governed model list.

6. **`recipient.brand` is the sending brand (navigation context), not an intrinsic person attribute.** A person connected to brands A and B "is" brand A in the context of a send from brand A. Brand affiliation may additionally arrive from the CRM as a projected attribute (consistent with [[ADR-120 — CRM as Customer Source of Truth]] / [[ADR-126 — Maintain Local Recipient Projection]]) feeding the permission table — a source of the data, not a competing concept. **Brand as a decision-strategy candidate filter** (own brand / a named list / all brands) is expressible through the existing `candidate_filter_fields` manifest, so it needs no new machinery. **Explicitly demonstrate, don't build:** not POC or standard-package scope, but the playbook must show *that* and *how* it is possible.

### 2026-08-02 — Security Chapter, Part 2 (authentication, secrets, audit, erasure)

7. **Passwordless authentication with a typed code — not a magic link.** Removes password storage entirely, and with it a whole class of Art. 32 risk. The code-over-link choice is deliberate: corporate mail scanners and Apple MPP **pre-fetch links**, consuming a single-use token before the human clicks — the same pre-fetch behaviour the signal layer already accounts for, here producing "this link has already been used" as a routine support case. Short TTL, single-use, rate-limited per address *and* per IP, and an identical response whether or not the address exists so the login form is not an account-enumeration oracle. Sessions rotate on login, carry absolute plus idle timeouts, and are server-side revocable.

8. **SSO/SCIM is documented, not built.** Passwordless solves *authentication*; SSO solves *lifecycle governance* — they are different problems, and only the second is what Mittelstand procurement actually asks about. For the standard package, offboarding is **admin deactivation plus a visible access list** (last login, external flag); SSO/SCIM is the well-documented upgrade path for companies needing automatic deprovisioning. This is a real residual risk accepted knowingly: nothing tells the system when an external agency operator leaves the agency, and a stale external Admin is the most valuable thing on the box — hence the access list is part of the decision, not decoration.

9. **Secrets: the environment is the interface; deployment decides how it is populated.** The application reads `os.environ` and never learns where a value came from, so the existing code pattern is already correct and the problem is documentation: `.env` is **dev-only**, production populates the environment via Docker/Compose secrets, systemd credentials or Kubernetes secrets, with a managed store (Vault, Infisical, Scaleway Secret Manager) as the documented seam. Rotation is "update the environment, restart" — true today by accident, now by design. **Credentials are write-only in the UI:** an Admin may set or replace a key and see that one exists, never read it back, and the API must never return one. This follows directly from the agency-operator decision — otherwise "the agency helps operate it" quietly means the agency can exfiltrate the company's sending and AI credentials.

10. **One append-only audit log for actor-attributed events, alongside the existing domain records.** The domain logs (`AIRunDB`, `ContentOverrideDB`, `ConsentSyncLogDB`, delivery history) are *history* — the product needs them to work. The audit log serves **accountability**: who asked, when, from where. The overlap is worth paying for: one screen for "what did this operator do", one export for a company's SIEM, and somewhere to put events that have no domain record at all (login success/failure, role assignment, deactivation, credential change). The actor must be able to be a **system or integration**, not only a person — ADR-142 already requires machine-initiated actions in the same history, so it is cheaper to build in now than to retrofit when Mode B lands. **Scope: writes, plus exports and bulk reads** — anything moving personal data out of the system or pulling it in volume — but **not individual page views**, which would drown the signal without catching a different risk.

11. **Erasure separates identity from activity.** Audit entries, delivery executions, signal contributions and engagement events reference the **internal recipient id** ([[ADR-054 — Use Internal Recipient Identifiers]] already set this up), never the email address. An Art. 17 erasure deletes or irreversibly anonymises the *identity* row while activity records keep an id that now points to nobody — accountability survives, the person is genuinely gone, and there is no tombstone that is secretly still personal data. **The enforcing rule: the audit log stores ids and never contact details** — one "sent to anna@example.com" in a payload field breaks the separation and turns erasure into rewriting history. Two consequences stated explicitly: **signals are personal data** (per-person behavioural profiles — erasure takes them too, and they live in a different table so this is easy to forget), and **rendered snapshots contain merged personal data**, which is the same question as the open snapshot-storage Needs-ADR item and another argument for reconstructing on demand rather than persisting per-recipient HTML. **One deliberate exception:** proof of consent is retained in minimised form (id, timestamp, source, what was granted) under Art. 17(3)(e), since the defence against a UWG §7 complaint is showing the opt-in.

**Status:** the architecturally consequential questions are settled. **Remaining are documentation rather than design** — breach response (Art. 33/34, 72h) is the adopter's process, where the architecture's job is to make detection possible (audit log) and scope determinable; and retention *periods* are the company's call, where the architecture supplies the prune mechanism (ties to the existing data-lifecycle Needs-ADR item). No ADR written yet — the above is the decision record.

### 2026-08-02 — Security Chapter, Part 3 (first slice built; system mail is a third stream)

12. **Forced login, with the code on screen.** Every UI page requires a signed-in user, applied as one router-level dependency in `main.py` rather than 57 route decorators — the reason the blast radius feared at the start did not materialise. The lockout objection is answered by the mail default rather than by weakening the rule: system mail defaults to the **mock** provider, so the sign-in code appears on screen and never depends on a mail path that might not work. Enforcement stays a **setting** so a misconfigured deployment has a way back that is not editing an environment variable on the server; it ships off, startup states which mode it is in, and it is turned on once a deployment has signed in successfully. **JSON API routers are deliberately not guarded** — that is *machine* authentication, separately scoped as a Mode B prerequisite, and a human session cookie would be the wrong mechanism.

13. **System mail is a third outbound stream, not a flavour of transactional.** *marketing customer / transactional customer / **system internal***. System mail goes to the company's own operators, so it carries no consent question, no unsubscribe semantics and almost no volume. What separates it from transactional is the **circular failure**: if transactional delivery degrades a customer misses a receipt, but if system delivery degrades nobody can sign in — including the person who would fix the cause. Transactional volume and complaint exposure are still customer-driven and outside the company's control, so sharing with it reintroduces the risk. Sign-in codes are only the first consumer; **approval notifications and AI-suggestion alerts belong on the same channel**, which is why the configuration reads `SYSTEM_MAIL_*` rather than `AUTH_*`. A separate verified domain is the intent, with a startup warning whenever system mail falls back to the marketing sender.

14. **Direction: system mail probably wants a separate *transport*, not just a separate domain.** A separate domain on the same provider still leaves one failure path — an ESP outage, suspension or quota locks operators out. The user's suggestion of the hosting provider's own SMTP (Strato) removes it, fits the volume, and costs nothing extra. Noted as direction with the design questions it opens (force it or not, self-hosting options, whether such a provider may be chosen for campaigns, how system emails are templated and triggered) logged as a Needs-ADR item — much of which turns out to be already implied by ADR-101/106/012/142.

**Status:** ADR-150–154 written as **proposed** and approved in review. The first slice is **built and verified**: users, roles and permissions as rows, `(user × role × brand)` assignment, passwordless code sign-in, revocable sessions, one route dependency, the access list with deactivation. Not built: passkeys, step-up authentication, SSO/SCIM, brands beyond the implicit default.

### 2026-08-12 — Omni-Channel Direction (idea captured, interview deferred)

15. **The product is not an email tool — it is content management and orchestration for any API-reachable channel.** Email alone is not enough; the named targets are a **letter** (via a letter shop), a **push notification**, and **paid social**. Not all of it at once and not all in the POC — the question is whether the *structure* absorbs new channels cheaply. **The market read is the commercial half of the argument:** most customers don't do omni-channel today, and the reason is that it is too complex in the typical SaaS platforms, not that they don't want it. That makes it the sharpest expression of **pillar 3** (off-the-shelf platforms don't fit the workflow), and the capability model means an adopter can connect a *local* letter shop or a regional messaging service — the long tail no SaaS vendor will ever integrate. For the Mittelstand segment that is a stronger differentiator than anything currently in the business briefing.

16. **Per-channel variants under a shared campaign — and the manager chooses which channels to prepare.** Not one neutral composition that each channel renders its own way: a social ad is genuinely not the same artifact as a newsletter, and forcing one composition to serve both yields lowest-common-denominator content. A campaign is **not** required to cover every channel — coverage is shown and warned about, never enforced, because forcing every channel is pillar 3's own failure mode (the platform imposing a workflow). Same idiom already chosen for system mail: *allow it, default safely, warn loudly*. **Superseded in part on 2026-08-07 (Cluster 1 Q4):** coverage is derived and purely descriptive, and there is **no warning** — because a *variant* is planned and sent, not a campaign, so there is no campaign-level send event at which to warn. Nobody asked to send push, so nothing is missing.

17. **Organic/broadcast social is out of scope; personalized paid social is in — and that decision simplifies the architecture rather than complicating it.** The interest is building a target group and handing it to Meta/TikTok for one-to-one delivery, not posting to everyone. This matters structurally: a broadcast post has **no recipient**, which would have forced `DeliveryExecutionDB.recipient_id` to become nullable and left campaign-level and per-recipient sends sharing an execution table with incompatible meanings. Paid social with custom audiences is still *addressed*, merely **delegated** — so the execution model survives intact. What remains is **three execution shapes**: addressed (platform decides who gets what), audience-delegated (platform supplies audience + creative, the ad platform decides delivery), and broadcast — struck out.

18. **Roughly 80% of the architecture is already channel-neutral, and that is a consequence of earlier decisions rather than luck.** [[ADR-012 — Content Records Represent Communication Units]] deliberately defines a record as a communication unit rather than an email; the decision layer resolves content records and knows nothing about email; the signal and audience layers are neutral in shape; and [[ADR-022 — Delivery Type Is Independent From Composition]] plus [[ADR-100 — Provider Layer as Send and Feedback Adapter]]/[[ADR-101 — Provider Capabilities Are Explicit]] already provide the seams. **This is worth stating in the playbook** — it is a concrete, checkable instance of the claim that ADR discipline pays off later, and a better proof than any argument about documentation quality in the abstract.

19. **Known limit to state honestly rather than discover: one-to-one does not generalize to every channel.** Ad platforms enforce minimum audience sizes, identifiers go one-way (hashed, never matched back), match rates are partial, and feedback arrives **aggregate per audience+creative**. So the long-term "smaller and smaller groups, down to one-to-one" direction holds for email, push, SMS and letter but **not** for paid social. Aggregate feedback must not be attributed down to individuals — doing so would corrupt the per-recipient signal layer, which is the thing that makes the decision layer trustworthy. The one real per-recipient path there is the adopter's *own* site via a conversion pixel/API.

20. **Timing: this is cheaper before the React frontend than after.** The product frontend is deliberately unstarted, so doing this first lets the manager UI be designed against channel-shaped variants rather than retrofitting a second codebase. It also overlaps the open **P0 consent bug** — per-channel consent restructures the same send-time gate the P0 fix must touch, so designing it first means fixing that once, in the right shape. Against that: it delays the hardening queue, and the interview is five clusters of real work.

**Status:** **idea captured, interview deferred by the user (2026-08-12), no code changes.** Written up as [[Omni-Channel - design interview]] — analysis, what is already settled, the five email-bound places in the code, and a planned five-cluster / 25-question interview expected to produce roughly a **160-block** of ADRs. Logged in `docs/backlog.md` as a Needs-ADR item. Note it also reopens naming: [[ADR-001 — Newsletter Architecture Boundaries]] scopes the core to "newsletter-specific responsibilities" and would need a superseding boundary ADR. **Superseded by the 2026-09-12 entry below: the interview ran, closed 25/25, and its ADRs are accepted.**

### 2026-09-12 — Omni-Channel ADRs Accepted (160–165); ADR-001 Superseded — interview closed

**Context:** The interview deferred on 2026-08-12 was run and closed 2026-09-01 (25/25, five clusters), drafted as ADR-160–164 in `Proposed`. This session reviewed them, resolved the three decisions they deliberately left open, accepted all five, and wrote the amendments owed to existing records. The prediction that it would produce "roughly a 160-block" held exactly.

1. **The five records, all accepted 2026-09-12.** [[ADR-160 — Channel Model and Composition]] (channel is a contract enforced at *authoring* time, not a transformation at rendering time; channel is an attribute on the variant, fixed at creation; no channel-plan layer between campaign and variant, because *the campaign is the topic and the channel is a delivery preference*) · [[ADR-161 — Channel Execution Shapes]] (two typed provider interfaces — addressed and audience-delegated — never one interface with optional methods; a delegated send records a **transfer**, not a delivery) · [[ADR-162 — Channel Rendering and Artifacts]] (rendering returns a *set* of role-tagged artifacts plus a package hash; subject and preheader leave `VariantDB` and become module fields) · [[ADR-163 — Per-Channel Consent and Addressability]] (append-only consent events, latest-wins per `(recipient, channel, purpose)`; one addressability table; an ordered exclusion stack that **records why** each recipient was excluded) · [[ADR-164 — Channel Feedback and Signals]] (feedback granularity declared per *provider*, never per channel; aggregate metrics live in their own table the signal layer physically cannot read).

2. **The three open decisions, now closed.** *ADR-001's fate:* superseded by [[ADR-165 — Core Scope Is Channel-Neutral Content Orchestration]] — the core is content management and orchestration for any API-reachable channel, with ADR-001's enterprise-system boundary (CRM/CDP/ERP/DWH stay outside) carried forward unchanged; only the axis describing the *core* side of the line changed, since "newsletter" was the wrong noun for what the core does. **This is the repository's first supersession** — nothing had ever been superseded before, and ADR-001's Decision was left intact per the rules. *Disabling an unlicensed channel:* a settings-row toggle (ADR-160 §8), the same idiom as the AI kill switch — code and manifests describe what the platform *can* do, a setting describes what *this deployment* turned on. *Address-pick with several rows per channel:* an optional `is_primary` flag with most-recently-verified as fallback (ADR-163 §11) — deliberately the *flexible* form ("many rows always allowed, flag one only if you need to"), and judged a mechanism question rather than a business one, since unlike frequency numbers or channel weights there is no company-tunable quantity in it.

3. **Seven dated addenda**, append-only, no Decision rewritten: ADR-021 (a variant now carries two meanings — A/B version *and* channel expression — accepted as a display concern), ADR-062 (snapshot generalised to a package of role-tagged artifacts with a hash over the set), ADR-063 (parity wording widened to "channel artifact"; its parity claim was always *within*-channel), ADR-101 (scope extended from email providers to channel providers; batch-vs-per-message handoff and feedback granularity are provider capabilities), ADR-103 (governs *per-recipient* events only; an event without a recipient is refused at ingestion, never stored with a null), ADR-121 (`email` and `consent status` move off the minimal recipient model), ADR-122 (widened to the `(channel, purpose)` grid, naming the suppression-upload case).

4. **Nothing is built, and the implementation bill is now visible.** A backlog-sequencer pass over the whole queue found **16 items downstream of these ADRs**, and reversed two `Done` claims by design (the `consent_status` column and the `subject`/`preheader` columns both come back out). The load-bearing finding: the argument recorded in `LAUNCH-GATES.md` Gate 2 and `BETA-SCOPE.md` §3 — "run the interview first so the consent gate is fixed once" — is now **spent rather than pending**, because ADR-163 §8 states the P0 fix's shape outright. The only question left there is ordering: does the consent/addressability migration land before the Gate-2 fix, or after beta. Also surfaced: the P0's own regression test **cannot run today** (`app/database.py` builds an engine at import, making four test modules uncollectable), so the most safety-critical path in the system currently cannot be proven fixed either way.

5. **Positioning did not move, deliberately.** `POSITIONING.md` rule 2 ("no claim that cannot be demonstrated in the repo today") was tested against accepted-but-unbuilt omni-channel and **held**: designed is not demonstrable, so the channel-neutral sharpening stays out of the headline claim until a second channel actually sends. Gate 1 remains open.

**Status:** the omni-channel *design* is closed and accepted; implementation is not started and not yet broken into ranked items — that is the open Cowork timeline pass. **Superseded 2026-09-19: four of the six named build items shipped between 2026-09-13 and 2026-09-19, and push went out as a whole second channel. See the status table in §6 for what is still open.** Full question-by-question record in [[Omni-Channel - design interview]]; dependency graph and cost-of-delay classification in `.claude/agent-memory/backlog-sequencer/`.

### 2026-09-13 — Launch gate 2 closed; the P0 fixed in ADR-163's shape

**Context:** the consent/addressability migration (phase A) landed, and the P0 it
was sequenced ahead of was fixed immediately after — the point of settling
ADR-163 first was so this would be built once, in the right shape.

1. **The send-time gate exists, and it is the ADR-163 §7 stack.** `app/delivery/exclusion.py` runs four ordered stages immediately before the send loop, **for every resolution mode including `freeze`** — which is where the defect lived. The framing that made the fix obvious: re-resolving the audience is *not* the answer, because that is what `rerun` mode already does and it changes who is **targeted**. **Freezing targeting must never freeze permission to contact.** Stages 3 (suppression) and 4 (frequency) are named, ordered and deliberately empty — a bounce is currently a consent event with `source='provider'` so stage 2 catches it, and inventing a suppression table would pre-empt an open Needs-ADR item. Stages are set operations (§10), so per-stage attribution costs no N+1, and the address stage 1 resolves is reused by the send rather than looked up again — which also stops the address that was *checked* differing from the one that is *used*.

2. **§8's "record why" turned out to be the load-bearing half.** `DeliveryExecutionDB` gained `exclusion_reason` and an `excluded` status. The original defect was not that the guard failed — it fired — but that a bare `except ValueError` threw the reason away, so a compliance defect read as a rendering behaviour. A stack that silently dropped people would have reproduced that one layer up. `ConsentDenied` is now re-raised rather than swallowed: a consent refusal reaching the decision layer means the gate and that layer disagree about who may be contacted, which is a defect to surface, not a slot to hide.

3. **New decision — `no_recipients`.** The P1 beside the P0 in the same function (a send reporting `sent` when every delivery failed) is fixed by deriving the parent status from its children. The exclusion stack created a case the backlog entry predates: a send where everyone was excluded delivered nothing, but nothing failed. Given its own status rather than rounded to a neighbour — `sent` would show green for a send that delivered nothing, which is the exact lie the P1 exists to stop, and `failed` would invite retrying something that worked correctly. `excluded_count` is likewise kept apart from `failed_count`: an exclusion is the stack working, not a delivery problem.

4. **A `bug-fixer` agent now takes the delegable tail, and its refusals are the point.** It implements one named 🔴 bug per run in an isolated git worktree, only when the entry states its own fix, and it is the first agent here holding real `Edit` over `backend/`. Two findings from trialling it are worth more than the fixes: handed the "0 loc" enumeration-oracle item, it **refused** and demonstrated that the zero is conditional on the P0 sign-in defect being fixed first — **B1 and B7 are one change to the same function, not two independent items**, so neither can be handed to an implementer as written. And it found that `memory: project` writes into a worktree that is never committed, so agent memory was being silently discarded every run; memory now goes to the main checkout by absolute path.

5. **Two more defects fixed by delegation:** the Settings signal-weight editor was inert (the help text claimed weight and half-life both applied immediately; only half-life did), and webhook signature verification failed **open** when the signing secret was absent — a missing secret silently turned a public endpoint into an unauthenticated one, where forged bounces reach suppression and forged clicks corrupt affinity signals.

6. **Gate 4b closed the same day, and it was one bug rather than two.** `deliver_code` collapsed "dev, nothing attempted" and "attempted and failed" into a single `False`, so a deployment with a broken mail provider handed a live sign-in code to whoever typed an admin's address — and because a code came back only for a real user, the handler's 200-vs-303 branch was also the enumeration oracle filed separately as a P1. Two decisions went with the fix: a failed send shows the **same neutral response as success** (saying "delivery failed" reveals delivery was *attempted*, which happens only for real accounts), and the dev code goes to the **server log** rather than the screen, so ADR-151 §2 holds with no dev carve-out — the carve-out was what made the shipped default an oracle.

7. **ADR-163 is now fully implemented.** Phase B removed `RecipientDB.email`; the address is only a row, resolved by the point 11 rules. Two list views were passing raw ORM rows into templates, which after the drop would have rendered an empty cell **silently** rather than failing — found by loading the pages, not by the suite, which is the argument for checking the UI rather than trusting green tests. The projection is also now bulk: a 41-recipient list went from 82 queries to 2, since the consent lookup had already been per-record since phase A.

8. **Enforcement defaults to ON, and the reason the old default lapsed is worth keeping.** Access control shipped *off* on the 2026-08-02 reasoning that a deployment needed a way back and that the sign-in code was always readable "because system mail defaults to mock, so the code appears on screen". The gate-4b fix removed the on-screen code the same morning — it *was* the enumeration oracle — so half that justification stopped being true within hours of the other half being acted on. **The break-glass is `AUTH_DEV_SHOW_CODE=true` rather than a new "disable auth" flag**: it puts the code back in the log so an operator signs in *as themselves*, audited, instead of switching access control off for everyone. Both need log access, so the security bar is identical and the hole is far smaller. Cases it does not cover (a deactivated sole admin) need database access, and that is said rather than hidden.

9. **CSRF is one router-level dependency, not 62 decorators**, matching how `enforce_policy` already guards the whole UI — a per-route list is one someone eventually forgets to extend, and the omission is silent. The token is **derived from the session token rather than stored**: CSRF defends against an attacker who can make the browser *send* the cookie but not *read* it, so they cannot compute it, while one who can read it already owns the session. No column, no table, no secret to rotate. **A mutation check caught a real gap in the first attempt** — tests covering the token derivation and the hidden field both passed with the guard disabled entirely, because neither sent a request through it. The same gap appeared independently in a delegated fix the same day, where the pure function and the template were tested but the line connecting them was not. That failure mode — testing the parts either side of the defect — is worth naming, because it produced a green suite twice in one day over code that did nothing.

**Status:** launch gates **2 and 4b are closed**, gate 4 is mostly closed (login rate limiting is the remaining piece and carries a storage decision), and ADR-163 is fully built. Gate 3 (machine auth) and gate 4 (auth enforcement + CSRF) remain open, and gate 1 (positioning) is still the named blocker on public beta.

### 2026-09-16 — Brand scoping built; multi-brand is the ordinary case

**Context:** [[ADR-150 — Tenancy and Access Model]] was accepted and the scope
moved onto the resources. Logged retrospectively on 2026-09-19 from the ADRs,
migrations and code, which are the record — this entry was missed at the time.

1. **Brands are a scope, not a hierarchy, and the single-brand company pays a default value in a column.** Point 4's promise is the property the whole design rests on, and it is checked over HTTP rather than as a flag — `test_brand_scoping.py`'s `TestTheSingleBrandCompanyPaysNothing` loads the navbar, because a unit-level assertion proves nothing about what a manager sees. `brand_id` is explicitly **not** a tenant discriminator (point 1): one installation serves one company, and where GDPR forces separation between companies the answer is two installations, "and we ship no alternative" (point 3).

2. **Scope is a property of the permission, not of the role** — the 2026-09-15 addendum. Said about the permission because roles are rows a company may rename or delete. The load-bearing consequence is in `_permitted`: a brand-scoped permission with **no** working brand is refused outright rather than checked without one, because `brand_id=None` means the union across every grant, which would let an Admin on brand A act as one on brand B. One default argument is the difference between correct and fail-open.

3. **Consent carries a brand** ([[ADR-163 — Per-Channel Consent and Addressability]]'s addendum). The cell widened to `(recipient, brand, channel, purpose)`, closing a gap where the authoring side was scoped and the send side was not. **A newly created brand starts with zero reachable recipients** — correct, and the record says plainly it "will still surprise whoever creates their second brand". `brand_id` is a required positional with no default anywhere on the consent path: *a consent row whose brand was assumed is a consent record nobody gave.* Worth flagging that `purpose` beside it kept its `"marketing"` default, which is now a logged defect.

4. **The boundary is the one place a copy is made** ([[ADR-013 — Content Reference Instead of Content Copy]]'s addendum). Reference wherever referencing is expressible; copy only where the NOT NULL brand makes it inexpressible. `content_modes_for` returns `[KEEP, LAYOUT]` within a brand and `[COPY, LAYOUT]` across one — not a preference list, since the excluded mode in each case cannot be built. Provenance lives in the audit log rather than a `copied_from_id` column, so the answer cannot go stale when the source is renamed or deleted.

5. **What is deliberately not scoped is as decided as what is.** The category vocabulary stays global — "Beach means the same thing in every brand" — and is already per-brand transitively through content. Recipients carry no brand (the brand is the sender, not an attribute of the person), and neither do signal contributions: *what is scoped is which people are summed, and that is a query, not a column.* Duplication as the general answer was considered and rejected — "a synced copy is a copy that drifts."

6. **Migrations assert their preconditions rather than assume them.** `migrate_0007` refuses when more than one brand exists with rows unassigned, because the correct brand per row would be unknowable and guessing it would invent evidence. `migrate_0008` could not reuse that guard — a second brand existed by then — so it substitutes a provable timestamp fact and re-derives it at run time rather than trusting a note.

**Status:** brand scoping built in three steps; `HANDOFF.md`'s header still said "step 1 built" four days later, which is logged as a stale record.

### 2026-09-18 — Launch gate 3 closed; a machine is a principal in the same access model

**Context:** the JSON API was an unauthenticated control plane beneath a locked
UI — 69 routes, 36 of them state-changing, including one that fires real mail
and one that writes the consent record a UWG §7 complaint is answered with.
[[ADR-166 — Inbound Machine Callers Are Authenticated Principals]] closed it.
Logged retrospectively on 2026-09-19 from that record's own build notes.

1. **One access model, not two.** A parallel authorization system for machines was the contested axis and was rejected on the same grounds ADR-150 §5 rejects modelling the average org chart: a company needing stricter separation can build it in a separate system, and shipping two authorization systems means every future permission question is answered twice. `permissions_for` dispatches on principal type — two storage shapes, one answer — which is where that promise is kept or quietly broken.

2. **Nine permissions became sixteen, and the split is not an addition.** The nine were too coarse for the feature's own worked example — *n8n may trigger a send; a website form may only pin a recipient* — because pinning sat under `audiences.manage`, which also restructures the audience. **The splits serve humans too**, which is why they went into the shared vocabulary rather than a machine-only scope list, and why Manager explicitly gained the three new brand-scoped keys so the split was not a silent downgrade dressed as a refactor.

3. **Credentials are key + secret, and the integration rather than the credential is the audit actor** — so "n8n triggered this send" still reads correctly across a key rotation. The secret is sha256 rather than a slow KDF, argued explicitly: KDFs exist for low-entropy human input and there is no dictionary of 32 random bytes. `may_send_unattended` defaults False.

4. **Found while building, and worth more than the feature:** `enforce_csrf` had been wired onto the frontend router alone, so the thirteen user- and role-administration forms in `auth_router` — the most privileged forms in the system — were the only ones with no CSRF protection, while `LAUNCH-GATES.md` recorded gate 4 as "CSRF on all 62 forms". A gate that reads as closed over a plane that is open is the recurring failure shape in this codebase, and it is a one-line wiring list every time.

5. **One narrowing taken during the build, reversed the next day.** The plane took a machine credential and **not** a session cookie, which settled CSRF by construction. See the 2026-09-19 entry — the narrowing left the React manager client with no way to authenticate.

**Status:** gates 2, 3, 4 and 4b closed. **Gate 1 — positioning — is the only remaining blocker on public beta**, and it is not a code gate.

### 2026-09-19 — The approval surface shipped, and a person may use the JSON API

**Context:** two threads landed the same day — the ADR-142 §4 approval inbox,
and the authentication question the React manager client was blocked on.

1. **Point 5 became a queue, and the order of the checks changed with it.** The unattended-send flag had been tested before `has_permission` and before the brand was resolved, on the argument that "you may not do this at all outranks you did not say where". That argument does not survive the flag becoming a queue: `ApprovalRequired` stopped being a *may not* and became a *not yet* that hands out a held request, so in the old order an integration holding no `sends.execute` grant could have minted a pending send for a person to approve — privilege escalation through the approval surface. The brand moved up too, because a held request with a null brand is invisible in every brand's inbox.

2. **Audit is now written from a service, deliberately.** `app/approvals/service.py` departs from `audit/service.py`'s written-from-routes rule on the grounds that an expiry has no request behind it at all — the revisit that module's own docstring named as "the first thing to revisit" — and adds a third actor type, `ACTOR_SYSTEM`, because attributing an expiry to a person would be the same dishonesty `audit.record` refuses when it writes a null actor rather than guessing one. **`ACTOR_INTEGRATION` still has no writer:** no audit row has yet named an integration as its actor, which is the half of ADR-166 point 3 that remains owed.

3. **[[ADR-168 — The Manager SPA Authenticates With Its Session Cookie]] — the manager client uses its session cookie, served same-origin.** The previous day's narrowing and `BETA-SCOPE.md`'s description of an SPA "talking to an existing REST API from behind a login" could not both hold. `enforce_api_policy` takes two credential types, machine first; `policy.py` and `permissions_for` are untouched, because the second credential type is a second way to say *who* and not a second rule — the shape ADR-166 point 8 already gave the brand. Decided over a short-lived bearer token chiefly on the audit actor: the middleware already resolves the user on JSON-plane requests, so the log is correct with no new mechanism, where a token-bearing SPA would record a NULL actor silently. **The cost is booked rather than discharged:** CSRF returns as a control this codebase must keep right.

4. **The review commands ran for the first time since 2026-08-20** — 112 commits, none of it reviewed by either lens. `/interview-prep-baseline` could not run as written: it delegates to `docs/architecture/Code/`, and that folder had no page for auth, brand, channels, ai or audit, so it would have swept the source blind through exactly the new subsystems. The pages came first, then three new interview clusters and a second business-assumption pass. Eight defects went to the backlog, the sharpest being same-day: the twelve JSON routers check the permission against the declared `X-Brand` and write the row to the default brand — **which is also a hard prerequisite for ADR-168**, since a cookie caller sends no such header and would be refused on every brand-scoped write.

5. **The business record is in the wrong place, and that is the finding with the most leverage on gate 1.** `docs/business/decisions/` is empty while eleven business, legal and market positions sit in accepted ADRs and two docstrings — brands not sharing a lawful basis for contact, full erasure as the shipped default, two-installs-no-mixed-mode, "a weekend not half a year", the one-pot AI budget, the shipped subject-line editorial policy. `POSITIONING.md` blocks beta on a statement making no claim the repo cannot demonstrate today, and a positioning pass would read none of those files. The new material arrived through the ADR channel because the security and channel clusters ran as design interviews with no business-decision counterpart.

**Status:** gate 1 unchanged and still the only blocker. This log itself was three entries behind when updated, which is the same failure the finding above describes.

### 2026-09-24 — Manager Workflow Design Interview (ADR-174/175/176) — interview closed

**Context:** the React client was being built from the API surface. Two phases shipped — sign-in, the shell and seven read-only screens — and a third was about to design the send-planning screen from a service function's signature. The user stopped it: *"I build the backend as the structure how the final results are stored … But no documents show WHAT and WHY I want to do (in an operative way) … it feels like you assume a lot and that way I can't review if you're adding unnecessary code that bloats the software."* That was correct, and `docs/react-screen-inventory.md` says so in its own opening — it is *"an inventory, not a design"* and *"deliberately leaves open"* every question about what a screen should be. The ADRs record what is possible and forbidden; the services record how results are stored; **neither records what a manager is trying to do.** The interview filled that gap, run in the [[Omni-Channel - design interview]] shape and closed 2026-09-24 at **52 of 53** across five clusters.

1. **The product's thesis, stated for the first time anywhere in the repository.** Asked what a manager opens the client for, the answer was *"'Today' most platforms try to show a bit of everything but no manager uses them … This is a 'future platform' — there will be more ai and more decisions to make."* **The manager's job is shifting from producing to deciding**, and the client is designed for where that ends up rather than where it is now. Everything else converges on it: content authoring is outsourceable to an agency or an AI agent, an integration's readiness assertion is held for a person, [[ADR-082 — AI May Recommend but Not Publish]] keeps publication human and [[ADR-142 — Autonomous Workflows and the Automation Boundary]] draws the automation boundary at exactly this line. A dashboard was rejected on evidence. **This bears on Gate 1** — it is a positioning claim as much as a design one, and `POSITIONING.md` has not moved.

2. **Three records, each one concept, nothing superseded.** [[ADR-174 — Channel Readiness Is Asserted, Not Computed]] (readiness is a person's deliberate act per channel, stored, not derived from whether fields are filled; the fields and the flag may disagree and the system warns rather than un-asserting; a required-field check before a send fires, which does not exist — `ModuleVariable.required` is rendered into forms and enforced nowhere, so an empty push ships today) · [[ADR-175 — Facets Are the Manager's Own Taxonomy, Not the Engine's]] (declared axes with values, per brand, governed, over content and campaigns; named *facet* because category, label and attribute are all taken; **they must never reach the decision engine**, and the separation must be structural because `CategoryDB.type` is `main`/`sub`, a hierarchy level rather than a purpose) · [[ADR-176 — A Negative Decision Outranks a Positive One]] (an exclusion segment now removes a hand-pinned recipient, and sends always re-resolve).

3. **Four dated addenda, and one reversal that had no ADR to reverse.** [[ADR-161 — Channel Execution Shapes]]'s catalogue-readiness rider is false · [[ADR-150 — Tenancy and Access Model]] gains the boundary of its own argument — **a vocabulary describing a *recipient* is global, one describing *how a team files its work* is per brand** · [[ADR-142 — Autonomous Workflows and the Automation Boundary]] §4 learns that a held action may carry no deadline, because content review does not go stale the way a send does · [[ADR-168 — The Manager SPA Authenticates With Its Session Cookie]] that approval is available to people. **The audience-precedence reversal is the interesting one:** the rule it overturns — *a manual pin is always included; exclude blocks never remove one* — was recorded on 2026-07-26 **in a docstring and four documentation pages, never in an ADR**, so there was nothing to supersede. That is precisely why it needed a record. The governing principle generalises past audiences: *shouldn't get it by human beats should get it by system/human*, because wrongly including costs more than wrongly omitting.

4. **Eighteen backend gaps, none of which existed as tracked items before the interview ran**, and the method that found them is worth keeping: every one came from asking what a screen needs, not from reading the code for defects. The sharpest three — **nothing prevents self-approval** (`may_decide` checks the action's permission against the request's brand and never compares decider to requester, safe only while machines requested and could not approve); **`POST /api/audience-groups/{id}/members/{id}` takes no request body at all**, so an orchestrator adding a recipient has nowhere to say *why*, and when the rule is AI-driven the platform cannot reconstruct it; and **`GET /campaigns/decision-slots/{id}/resolutions` returns every row unpaginated** on the table its own model comment calls the fastest-growing in the schema. A pattern also emerged: **response models routinely expose less than their tables store** — `ModuleVariableOut`, `PendingActionDetail` and `SendInstance` all drop fields a screen needs, which Phase 0's schema-honesty pass did not catch because it was looking for bare dicts.

5. **The first cut grew from sixteen screens to nineteen, and never for its own sake.** Decision history left the approval inbox, monitoring left the campaign list, and the variant editor turned out never to have been designed at all — *"in the backend process the real editor was never discussed"*. Each addition came from one rule, arrived at independently four times and now stated: **a screen answers one question.** The editor gets **its own design interview**, which does not depend on audience or send, and whose beta priority is the extensibility seam rather than the editor — *"concept is the most important to find a way that companies can easily customize their frontend editor functions as the need it and how their managers work best."*

**Status:** design closed, nothing built, and **part of the existing client is invalidated by it** — the flat content-field list is wrong and the four Phase 2 list screens fetch everything and render it, which will not survive the server-side pagination the interview made mandatory. That is the cost of having built them before it ran. **Closed 2026-09-24 at 53 of 53** — Cluster 1 question 5 resolved on the reopen: approval comments exist and are **always optional**, never required, because *"it doesn't make sense to require it so a manager quickly will start to type in 'reason' or '---' just to be able to approve it"*. A required free-text field does not produce reasons, it produces `---`, and junk data is worse than none because it looks like data. Still open: **the variant editor's own design interview**, which is deliberately next — sequencing eighteen gaps before it would rank an incomplete list, since the editor is where the weight of composing sits and is the likeliest source of more. Full question-by-question record in [[Manager Workflow - design interview]].

### 2026-09-27 — Variant Editor Design Interview (ADR-177/178/179/180) — interview closed

**Context:** the Manager Workflow interview closed with the composer undesigned — *"in the backend process the real editor was never discussed"* — and deliberately left it to its own interview, because the editor is where the weight of composing sits and was the likeliest source of further gaps. It was. Closed 2026-09-27 at **41 of 41** across five clusters, with the clustering itself corrected twice on the way in: *edit versus override* was promoted to a cluster of its own, and a proposed "what a variant is for" cluster was **struck** because [[ADR-021 — Variants Are Human Created Versions]] and its 2026-09-12 addendum already settle it.

1. **The question the interview existed for has a two-part answer, and neither part is "it depends".** A manager fixes a typo while composing: the change goes to **the content record**, because the real question is **scope of the correction, not location of the manager** — *is this wrong everywhere, or different here?* And the choice between the two lives in **the field's state, never the editor's mode**, because invisible state on a frequent action is how people lose work. The blast-radius argument for defaulting to the override was put and rejected: **a catalogue edit being visible to other campaigns is the point of a catalogue, not a hazard**; the hazard is silence about reach, which is why the composer shows a passive count of *unsent* campaigns affected. And the trajectory settles it — an override is an everyday tool *"unfortunately … the longer a company uses the platform the better they like working with ai and automation so override will be less and less needed"*, so **override frequency is a maturity signal**, and defaulting to the locally-safe option would manufacture the metric the product wants falling.

2. **A reversal of a documented intent, and a reversal of built behaviour.** `ContentOverrideDB`'s own docstring names *"a consistent headline across the personalized picks"* as the override layer's purpose; **a decision slot may now not be overridden at all**, because an override on a slot defeats the slot and, once `max_results` works, produces three personalised picks wearing one pinned headline. Separately, `campaigns/duplication.py` does **not** copy content overrides, grouping them with snapshots and send instances as *"a record of something that happened"* — that is a category error. **An override is dual-natured**: a record of what happened *and* live configuration the renderer reads, so a duplicate currently renders differently from its original. The line belongs **inside the row**, not around it.

3. **[[ADR-177 — A Field Is Defined Once, Required Per Module]], and the split in it was discovered rather than designed.** `required` cannot be a property of a field — `body_medium` is required by one module and absent from another — and asking which parts of a variable declaration have that shape separates them cleanly: `type`, `size`, `note` and `envelope` describe the field, `required` describes a use of it. Field definitions move to a central `storage/fields.json`; a module manifest keeps *which* fields and `required` for each, and stays the drop-in pair [[ADR-160 — Channel Model and Composition]] point 6 promises. A bolder proposal from the user — a central module→field mapping replacing that pair — was **narrowed rather than rejected**, on that same point 6. The storage key stays an **explicit name**: deriving it from `concept` + `size` would let a rename silently orphan content in an unvalidated JSON column, and *a derived identifier is tidy until something it derives from moves*. That column is also why the decision carries **no migration, ever**. One dated addendum follows to [[ADR-161 — Channel Execution Shapes]] point 7. **Three ADRs are still owed**: the machine-versus-human lock policy, edit-versus-override, and a record for catalogue binding plus the machine-ready axis.

4. **A principle the composer now rests on, and it is [[ADR-160 — Channel Model and Composition]]'s argument reaching the UI for the first time: do not special-case email.** A WYSIWYG canvas was rejected because push, social and SMS have no layout — a canvas serves one channel and every other channel needs the list anyway, so building both means building the composer twice. The constructive form followed immediately: the envelope is promoted to the top of the composer by **asking `envelope_module_type(channel)`** rather than by knowing a module called `header` is special, and push returns `None`, so one screen is correct everywhere with no branch. The same reasoning killed a cross-channel "make a push version of this" copy, which would have asserted a relationship the model deliberately refuses.

5. **Twenty-eight backend gaps, five of them found by reading code the questions pointed at.** A **test send mails the draft** (`mode="preview"`) — a bug in the one action whose purpose is showing what ships. **`max_results` is dead configuration** — stored, exposed, duplicated in `duplication.py`, read by neither the decision engine nor the render path, so the *"show up to 3 records"* shape the user calls most likely is configurable today and does nothing. **`outcome_delta` lacks a producer *and* an experimental design** — a delta needs a baseline that was never sent, so the missing half is a holdout or an A/B, not code. **There is no asset subsystem at all** — no table, no upload, no picker; `image_url` is a typed string, and the user identified why: it is an inherited Salesforce permission workaround, not a design. And **a catalogue edit does not reach a send until someone publishes**, which surfaced only when the interview asked what `mode` actually controls.

6. **A distinction drawn three times at three layers, and now stated as a rule:** *the system tried and found nothing* is not *nobody tried*. An unbound module at the send review, a slot that resolved to nothing in the composer preview, and a per-recipient skip at send — identical appearance, different meaning, only one actionable. **Collapsing them trains a manager to ignore both.** Alongside it, a broader one than [[ADR-174 — Channel Readiness Is Asserted, Not Computed]] states: a variant's completeness is *mechanical* in a way a content record's intent is not, so a computation could have been honest here and was still rejected — **the decision to proceed belongs to a person even when a machine could form an opinion.**

**Status:** design closed, nothing built. **The asset subsystem's design was settled in the same week**, directly rather than as an interview, after the proposed five-cluster document was challenged as over-scoped for *"just a few images"* — alt text on the asset, replacement in place with no warning (unlike a text edit, an image replacement is unambiguous), an unguessable path served with no authentication (the only anonymous surface in the platform), deletion meaning *hidden from the picker* because inboxes fetch images forever, and search-only made viable by **generated rather than typed filenames** — *"maintaining it is the difficult part (especially if it comes to special characters)"*. That produced a rule bigger than assets, now a Needs-ADR item: **nothing in the catalogue is ever hard-deleted**, because content records and categories are woven into affinity profiles and *"deleting would mean we can't interpret it"*. **The sequencing pass that had been held for this interview has run**, and named the bottleneck: ADR-177 collapses ten scattered gaps into one migration and was the specific thing Phase 3 of the client was paused in the middle of needing. It also found that **`BETA-SCOPE.md` §5 — the optional React addendum — has been adopted in practice and never in writing**, which is now the unwritten business decision most "is this a launch concern?" questions resolve to. Full question-by-question record in [[Variant Editor - design interview]].

### 2026-09-29 — The field model shipped, and a two-month-old precedence rule was reversed in code

**Context:** the 2026-09-27 entry above closed with *"design closed, nothing built"*. Both halves are now built, in ten commits over two days, and the interesting part of each is what the build found rather than what it delivered.

1. **[[ADR-177 — A Field Is Defined Once, Required Per Module]] is implemented, and the sequencing pass was right that it was the bottleneck.** Ten scattered gaps collapsed into one migration: `storage/fields.json` is the single home for a field definition, the registry fails closed on a name it does not know, `CONTENT_FIELD_GROUPS` is derived rather than hardcoded, `GET /content/fields` exists, rich text follows a **declared type** rather than a hardcoded field name, and `hero` became catalogue-bound with `editorial` split out as a module of its own. **The riskiest step turned out to be checkable rather than brave:** the hardcoded table proved to be *identically* "the fields of `cms: true` modules grouped by channel" on both channels, and that table is the PATCH merge authority — getting it wrong erases the push copy when a manager edits with push off. Asserting the equality first is what made the replacement safe.

2. **[[ADR-176 — A Negative Decision Outranks a Positive One]] points 1 and 4 shipped five days after acceptance, and nothing had tracked them.** An accepted record sat unimplemented and its only mention anywhere was incidental — the inverse of a stale entry claiming work is open when it is done, and harder to notice. It is why the queue moved to Backlog.md under `docs/queue/`. An exclude block now removes a hand-pinned recipient, and **every send re-resolves its audience**, so an exclusion written between planning and firing actually removes somebody. The `freeze` mode is refused by name.

3. **The build question that record left open was answered by the data, not by taste.** Five send rows read `"freeze"` because those sends *were* frozen. Rewriting them to satisfy a decision taken afterwards would edit history, so the column is kept and only the one un-fired row was backfilled — the column records **how a send was planned** and gates nothing. The same reasoning left three `hero` modules deliberately unmigrated: a hero headline sits over a background image and must be short, so copying the medium headline across would ship a headline that does not fit and tell nobody. **A migration that guesses is worse than one that reports.**

4. **A pattern worth naming, because it appeared six times in two days: a test that passes while testing nothing.** Four were caught by mutation during the field-model work. The sharpest arrived with ADR-176 point 4 — the P0 consent regression test was protected by `audience_resolution_mode="freeze"`, its own docstring saying a `"rerun"` send *"would filter the opt-out out by accident, which is why the P0 hid for as long as it did"*. Point 4 removes exactly that protection. **A decision that makes a safety unconditional can disable the test that proved the safety was needed, and nothing about the decision announces it.** The test survives for a different and better reason, now written down.

5. **One new defect, found by a test that failed against correct code.** A rule block's criteria resolve through a helper that drops anyone with no usable address, and manual pins do not pass through it — so an unaddressable recipient can be pinned in and **no exclude block can remove them**. Because that helper asks about *email* addressability whatever channel was requested, a push-only recipient survives an exclusion on a push send, which is a live leak rather than a cosmetic one. The precedence decided in point 1 is right and implemented; the set it subtracts from is incomplete. Recorded as a dated addendum on that record rather than only in the queue.

**Status:** 685 tests passing. **What the composer still owes** is the client work the field model unblocked, and the three `hero` modules waiting on a headline a person has to write.

### 2026-09-29 — A database records which migrations it has had (ADR-181)

**Context:** task-1, the top of Bugs after the audience work, closed with an instruction rather than a fix: *"Take that decision consciously rather than by attrition."* The no-Alembic choice in `CODE-REVIEW-BRIEF.md` had a bill nobody had paid — nothing recorded which migrations a database had had, and on 2026-09-20 a missed column rename turned sign-in into a 500 four layers from its cause.

1. **Three options, and the chosen one refines a deliberate omission rather than reversing it.** A startup schema check alone was rejected because **a column comparison cannot see a data migration** — a database missing 0020 passes it and still renders heroes wrong. Alembic was rejected because the brief's argument was against a *generated chain*, and that argument still holds. What was chosen is a ledger: the files stay hand-written and meant to be read, and a database now remembers which of them it has had. [[ADR-181 — A Database Records Which Migrations It Has Had]], drafted by the adr-author agent from the decided points — the first record written that way by instruction.

2. **Refuse at boot, never apply at boot.** The application stops while a file is pending and names it; only a person running the runner changes a database. A ledger row says *how* it got there — `ran`, `baseline` or `built` — because only `ran` is evidence, and a baseline of a data migration is somebody's word.

3. **The tests found two defects in the build before anything relied on it.** Registering models by walking `db_models` modules missed six tables, `content_records` among them, because two packages have no `__init__.py`. And the first runner **recorded every SQL migration as `ran` while rolling it back** — a pooled connection accepted an `autocommit` flag without passing it to the driver. That is the exact failure the ledger exists to prevent, arriving inside the ledger, and it was caught only because the test read the rows the migration wrote rather than trusting the return value. Seven mutants, all caught, including one that removes the startup call from `main.py` — the call site, tested in a fresh process, because the function passing its tests says nothing about whether anything calls it.

**Status:** built and in force. The development database is baselined. task-12 — does replaying the migrations build the models' schema? — is now a command rather than a project.

### 2026-10-02 — The SPA's backend is complete, and every rule it needs lives behind a service

**Context:** task-49 (the gaps blocking the first React screen) and task-50 (anything living only in `frontend/router.py` must move behind the service boundary before the SPA starts) were worked to the end in one session. The task-50 entry was largely stale on its three headline rules, which had been fixed in September. What remained was a long tail, and the decisions were in the tail.

1. **Everything the SPA needs is on JSON, and each Jinja page that computed it now calls the same service.** That covers planning a send, the settings surface, campaign composition, decision-slot stats, AI suggestions read back, content detail, deliveries with per-execution traces, audience previews and criteria, the dashboard, and recipient and category detail. **The Jinja UI is frozen** by a test that pins its exact route list. **Its retirement is not on record, by decision:** ADR-170 decides the SPA, not the end of the Jinja UI, and several places that claimed it gives a deletion date were corrected.

2. **Who may act across a boundary was decided case by case, against one principle: a person or machine may do only what they hold where it lands.**
   - Duplicating into another brand is open to integrations holding the grant there, the same rule as everywhere else.
   - **Integration management is people only, with no escalation in either direction.** You grant only what you hold on that brand, and you may issue a key or enable unattended sending only for an integration whose every grant you hold. That second half was found by review the same day: a platform-level `integrations.manage` would otherwise have let an Admin of brand A mint a key carrying brand B's `sends.execute`. Recorded in [[ADR-166 — Inbound Machine Callers Are Authenticated Principals]]'s addendum.
   - **Settings writes are people only.** Publishing a prompt or choosing a model needs `settings.manage` *and* `ai.run`. A future "type a topic" dialog needs `ai.run` alone, as long as the text is an input to the prompt and never edits it. **Settings changes are not approvable**: whoever holds `settings.manage` is the authority, and risky settings may later move to a "danger zone". Recorded in the [[ADR-150 — Tenancy and Access Model]] and [[ADR-142 — Autonomous Workflows and the Automation Boundary]] addenda. Channel availability is readable, not writable.
   - **Bulk-adding audience members by criteria needs `audiences.manage`, not `audiences.pin`**: a rule that adds hundreds reshapes the audience.
   - **API documentation exposure is a deployment setting**, `API_DOCS=public|signed_in|off`, default `public` for this reference build. Swagger's Try-it-out can now authenticate. See [[ADR-184 — API Documentation Exposure Is a Deployment Setting]].

3. **Five cross-brand paths were found and closed, none of them by the audit that was looking for them.**
   - A manager of brand A could build a suggested audience in brand B, or delete brand B's category assignments.
   - The send-test picker listed every brand's campaigns.
   - Recipient and category detail showed other brands' sends and content and summed every brand's signals.

   A sixth, an AI run read across brands, turned out not to render and was scoped anyway.

4. **A mid-session quality review changed the outcome, and is worth repeating as a habit.** Re-reading the session's own work turned up the escalation-through-use hole, machine-made changes being audited as made by nobody, and a plan route that accepted any provider string and failed only at send time. **A build that passes its tests can still be wrong in the place nobody wrote a test for**, and a deliberate second look found what the first pass did not.

**Status:** 994 tests passing, every new scope and rule mutation-checked. The JSON surface for the core loop is complete; no React screen for deliveries, settings, decision slots, recipient or category detail is built yet.

### 2026-10-02 — What a recipient got is now a fact the system keeps (ADR-182, ADR-183)

**Context:** two old findings shared a root. A click credited a guessed "primary" content record, so in a multi-content newsletter a click on the fourth item taught the profile about the first (task-45). And a send ignored the snapshot it was planned from: it re-rendered every recipient from live data and kept nothing, so an edit made after approval went out unreviewed, and "what did this person actually receive?" had no answer (task-46, the storage question task-129).

1. **A click credits content only when the link names it.** There is no guessing, no exception for a one-item email, and an unidentified click is still recorded for the email. A provider that cannot return the content stays selectable, because attribution is learning quality, not a compliance duty as bounces are. See [[ADR-182 — A Click Credits Content Only When the Link Names It]].
   - **The carrier is a query parameter** on content links, `nl_content=<id>`. Any send API that reports the clicked URL can deliver it, because we interpret the link and the provider only reports it.
   - A named id is credited only if the recipient's delivery record says that content was in their message.

2. **The snapshot is a frame, the send renders the frame, and every delivery records what it sent.** See [[ADR-183 — A Snapshot Freezes the Composition and Every Delivery Records What It Got]], which **supersedes [[ADR-062 — Snapshot Stores Final Render State]]**: the repo's second supersession.
   - The frame copies every value in: content versions, static fields, overrides, subject. A late edit no longer reaches the recipient.
   - Personalised picks and consent are still decided at send time.
   - **Content is exact, layout best-effort:** a reconstruction says whether today's templates and the output hash still match. Pixel-exact template versioning and per-recipient HTML storage were both declined, the latter because it is what was being dropped and it holds personal data.
   - HTML snapshot files are gone, so task-46's half-written row can no longer happen.
   - Snapshots from before the change were dropped rather than kept in a refused state, because this is not a live environment.

3. **Building it found a live defect in the same family.** A recipient added by the re-check just before a push send was planned as an email: the column defaults survived. Consent purpose is now required everywhere, as brand already was, and executions have no default channel or purpose left.

**Status:** built and tested end to end, including a delivered link clicked back through a Resend webhook. The demo seed can now actually send: its call-to-action had the wrong field names, and every demo campaign was refused for missing content. The seed gained push, a second brand and a real send with delivery records. **Testing never sends through Resend and never raises the send cap (200)**: the free tier is 3,000 emails a month.

### 2026-10-03 — The manager client covers the core loop, and every growing list pages or searches

**Context:** a long build session on the React client, after the 2026-10-02 backend completion. The core loop now has screens: campaigns (with Duplicate), deliveries and what each recipient got, monitoring, approvals (decide, filter, history) and settings (read and edit). Most decisions were about what a screen should *not* do.

1. **Every list that grows with use pages in one envelope, `{items, total, limit, offset}`.** Lists fixed by code or configuration stay plain arrays. See [[ADR-185 — Lists That Grow With Data Are Paged in One Envelope]]; [[ADR-175 — Facets Are the Manager's Own Taxonomy, Not the Engine's]] gained an addendum reading its point 7 the same way. A guard test sorts every list route into paged or fixed, so a new one cannot arrive unclassified.

2. **Inside a segment or a send, a sample and a search, not pages.** An audience's reach and a send's recipients show twenty, and a manager looking for someone searches by identifier or address (part, any case), server-side, with the match count. *"If a manager needs a specific they will likely have that one or multiple recipients they are looking for."* A pager built for the audience was removed before it was committed.

3. **Filtering this round covers fields that already exist; facets are their own work.** Content filters by title and status, campaigns, audiences and recipients by search. **Campaigns get no status filter**, because the stored campaign status never moves; where a campaign stands is the monitoring screen's answer.

4. **"In flight" means approved but not finished:** a snapshot no send has used yet, or a send that is planned, scheduled or sending. The campaign state is derived from what the variants have done and is never stored.

5. **Approving is one press, and a reason is optional.** The detail already shows what approving will run, and a confirm step on every approval trains people to click through it. The inbox holds only what is waiting; decided requests have their own history, ordered by when they ended (the interview's "log and queue stay separate").

6. **Duplicating a variant keeps content inside its own campaign and takes the layout elsewhere,** and it carries active overrides, authored by whoever duplicates. Carrying them needs `overrides.manage` in the target brand, as copying content needs `content.manage` there.

7. **Who authored something is a fact the server knows, never one the caller states.** An override's author is the signed-in caller; the request field is gone. The author stays text, because the audit log keeps the id-based record.

8. **Settings: read, then edit, all audited.** Settings changes were *not* audited, and [[ADR-153 — Audit and Accountability]] already required it, so that was a gap, not an open decision. It is closed, and the switch that turns access control off is included. A saved signal value equal to its code default is no longer stored as an override. The dev database held seven pinned defaults and one real change, a click weight of 500 against a default of 5, which the user corrected.

**Status:** built, browser-checked against the development database, and every new rule mutation-checked; tests that could not fail were found and fixed several times (a sort that happened to match creation order, a seed that skipped the branch under test, assertions a default value satisfied).

### 2026-10-03 — Four routes failed on every call, and a guard now stops the fifth

**Context:** building screens on routes nothing had exercised turned up the same defect four times. A function gained a required brand (ADR-172) and one caller was not updated: the Jinja override form, looking up one recipient, the approval seed, and the reverse case, the engagement-events route passing a brand its service never took (which would also have answered for any brand). Each returned an error every time and was found by a person clicking.

1. **A sweep found no remaining case,** and the sweep is now a test. It reads the source and fails on a call that drops a required brand, or passes one where none is taken. Reintroducing three of the four bugs fails it.
2. **The test suite runs on its own database,** rebuilt every run, never the development one. Several test docstrings still say otherwise.
3. **The seeded Demo send is a real send now**, dated two months back so its clicks follow it, and the approval demo comes from a named integration with a real person deciding. The development database has not been re-seeded.

**Status:** 1095 backend and 66 client tests passing; the client's generated types match the live schema.

### 2026-10-03 — Decision slots get a screen, and asking what a slot could pick no longer picks

**Context:** the first of the screens still missing after the core loop. The client showed slots only as a table inside campaign detail. Two queue items from the 2026-09-27 interviews stood in front of a screen: no way to see what a slot chooses between (task-205), and no distribution of what it chose (task-211).

1. **The distribution already existed.** The slot stats route has returned the top content with its share since 2026-10-02 (task-50). task-211 was closed as covered, by the user's choice, rather than adding a full paged distribution. Its limits stay as they are: top 20, and one row per record *and version*.
2. **A slot's candidates are counted, not chosen.** The only way to ask before was `execute`, which writes a pick. `GET /campaigns/decision-slots/{id}/candidates` counts distinct records over the same query the strategies pick from. That query is now one function both strategies call, so the count and the pick cannot drift apart. For a strategy that picks per recipient, the screen says one person may be offered fewer.
3. **The screen is read-only.** It shows setup, candidates, top content, reasons and the latest picks. Editing a slot comes with the campaign write surface, where the slot lives. Categories show as ids because no read gives their names yet.

**Status:** 1101 backend and 71 client tests passing, every new check mutation-tested; browser-checked on the development database. Opening a slot made only GET requests, and its pick count did not change.

### 2026-10-03 — The write path is made safe before the editor is built on it

**Context:** the [[Campaign Write Surface - final design pass]] found six defects on the routes the React editor will use, and chose autosave on blur, which makes a stale save a normal event. All of it was fixed before any editor screen, in the pass's order.

1. **A module binds only its own brand's content and its own variant's slot** (task-248). The user questioned how many brand checks are worth having, since a wrong content block is not a personal-data leak. **Decided: check where data is written, with no second layer on the read side.** No follow-up task for rendering's unscoped lookup.
2. **Module types, the envelope and the module limit** (task-249). A module's type is checked on update as well as create. The header module is written only through the variant.
3. **Small refusals that were silent or 500s:** a variant created over JSON now keeps its subject and preheader (task-250), and a rejected slot config is a 400 (task-251).
4. **Every composer write is audited on both planes** (task-252). An override reset records who reset it. A module delete names the overrides it erased (design pass D2).
5. **Module data holds only its manifest's fields, as text** (task-253). Required fields and lengths stay advisory (ADR-177). The client now carries per-field 422 errors.
6. **A stale write is refused with 409** (task-110). The `If-Match` token is optional, by the user's choice, so the Jinja forms and integrations are unchanged. The advisory lock was split off into task-254, at the user's choice.

**Status:** 1168 backend and 75 client tests passing; client types match the live schema. Every fix was reproduced by a failing test first and mutation-checked. The development database held no rows any new rule refuses. Next: slice 5, the variant editor's structure.


### 2026-10-03 — In the composer an override is the default; changing the catalogue is explicit

**Context:** the user tried slice 6 on the dev server and found approved catalogue content one blur away from change: a fix typed before remembering "Override here" went straight into the record. The audit log of that test also showed two bugs (task-261, task-262).

1. **[[ADR-186 — In the Composer an Override Is the Default and a Catalogue Edit Is Explicit]] supersedes ADR-178.** It is the second supersession in the repo. Typing in a catalogue-bound field writes an override for this module. The catalogue changes only through "Change in catalogue": one field, one edit, its reach shown first, saved with an explicit button. ADR-178 points 4–10 carry over.
2. **The explicit act is per field, not a module-wide switch.** The user rejected the switch because it is a mode a manager can forget is on.
3. **Choosing content by topic rather than title needs its own design session** (task-263).

**Status:** built and checked live (task-260, task-261, task-262). 98 client tests.


### 2026-10-04 — A manager with a topic browses for content; categories serve until facets exist

**Context:** the bind picker in the variant editor matched only part of a title, so a manager with a topic but no title had nothing to pick from (task-263, raised 2026-10-03). The answers come from a design interview held one question at a time.

1. **The picker is the answer, not a decision slot.** A slot on one category already means "let the engine pick from this topic". The picker is for a manager who still chooses.
2. **Categories are the topic axis until facets are built, and the picker only reads them.** It never creates or assigns one, so wanting things findable never bends the affinity vocabulary. Facets (task-207) join later as a second filter. This is recorded as an addendum to [[ADR-175 — Facets Are the Manager's Own Taxonomy, Not the Engine's]], not a supersession.
3. **Search matches title and description, on the picker and the Content list alike.** A category means direct assignment only, as for a slot. Results are ordered by score, then newest.
4. **The picker opens already listing records, is driven from the keyboard, and shows notices that never block.** The notices cover poor fit, a record already in the variant, and a record not yet published. Details are in the final design pass, section "Choosing a record for a module".

**Status:** decided, not built. task-268 (server), task-269 (picker) and task-270 (Content list, alongside task-267).


### 2026-10-04 — The content screen becomes where a record is written

**Context:** the user asked whether the edit part of "content" had been skipped. It had never been filed: the React content screens only showed records (task-274). The answers come from an interview held one question at a time.

1. **The record page autosaves each field on blur with its version check**, like the variant editor. On this screen changing the catalogue is the point, and nothing reaches a send until it is published.
2. **It says how far an edit reaches in one passive line** (unsent campaigns, and that sends use the published version), with no confirmation. **Publish works as in the composer**, and a read-only version list sits below.
3. **Category scores are 1 to 10, enforced for every caller, and can be changed in place.** The screen says categories build the interest profile, with facets to follow for findability. This is recorded as an addendum to [[ADR-080 — Human-governed Taxonomy Before AI Selection]], not a supersession.
4. **Creating a record asks only for a title and description.** Status and duplicate are in scope now; delete waits for task-117; per-channel readiness is its own task.
5. **Defects in the content API are filed as bugs ahead of the build**, as D3 did for the composer: unaudited writes, field order, and the versions 404.

**Status:** decided, not built. Details in [[Content Write Surface - final design pass]]; bugs task-275 to task-277, build task-278 to task-281, readiness task-282.


### 2026-10-05 — Channel readiness and machine ready are decided

**Context:** a record's per-channel readiness and its "machine ready" flag were decided long ago (Manager Workflow Q3, ADR-174, ADR-179) and never built. This session settled what those records left open, through an interview held one question at a time (task-282).

1. **Readiness is one row per record and channel, holding who marked it and when.** Unmarking deletes the row and the audit log keeps the history, so a new channel needs no migration.
2. **Machine ready starts off for new records and on for existing ones.** Only a person may change it; an integration is refused.
3. **Decision slots pick only records that are machine ready and marked ready for their channel.** The migration marks today's active records ready for email, so no slot empties; push is only ever marked by a person.
4. **The picker and the Content list read readiness from the first build.** The warning fires when a record can fill no module of the channel.
5. **The Jinja screen shows readiness read-only.** An integration may unmark directly; its mark is held (task-206), and refused until that exists.

Recorded as addenda to [[ADR-174 — Channel Readiness Is Asserted, Not Computed]] and [[ADR-179 — What Enters the Catalogue, and What a Machine May Take From It]], not supersessions, and in [[Channel Readiness - final design pass]].

**Status:** decided, not built. Build tasks task-283 to task-287. task-206 now depends on task-283 and task-210. The question left open was settled the same day, before task-284 was built: **a slot also skips a record whose latest published version cannot fill the slot's module.** Nothing else checks a slot's pick, because the send check skips slot modules. Recorded as a further addendum to ADR-174.

### 2026-10-05 — Tarrow is the working name, held in one place

**Context:** the product carried five names and none was canonical (task-29). The candidate, Tarrow, is not legally cleared and may change again before anything goes public, so a rename must be quick. Decided with the user one question at a time.

1. **One source of truth, `product.json` at the repository root:** "Tarrow" for display, "tarrow" as the slug. Everything that runs reads it — the API title, the Jinja nav, the React client, the session cookie.
2. **What cannot read a value carries the name literally** — prose, file names, YAML — and `backend/scripts/rename_product.py` rewrites it in one command; a test keeps retired names out of living files. Dated records keep the names they were written with.
3. **Kept for later:** the dev database names (task-288), and the GitHub repository and local folder until the name is cleared, when Tarrow gets its own GitHub account.

Recorded in `docs/business/decisions/naming-brand-tarrow.md` (dated entry; still a draft, not adopted).

**Status:** built (task-29).


### 2026-10-05 — A manager hides fields within a module

**Context:** the user's brief for the editor asked for hiding elements ("no button, no headline") so one module type gives many layouts. It was never designed, and its queue entry (task-218) had turned it into hiding a whole module. Decided with the user one question at a time.

1. **Each field is an element**, and the module's manifest marks which may be hidden (`hideable`). No element groups.
2. **The choice lives on the module in the variant**, as a toggle per hideable field; it survives re-binding the record and copies with the variant. Human only for now: no integration or decision engine hides anything.
3. **A hidden field reaches the template as empty**, removed before the MJML compile; every hideable field must sit inside an `{% if %}` that mentions it, checked when the modules load.
4. **"Required" means "required when shown"**: the send check, slot candidacy and the picker's note skip a hidden field. Hiding keeps the value.
5. **Starting set:** image, headline, body and button label in Image Left, Image Right and Single Stack; headline and button label in the Hero Banner.

Recorded in [[ADR-187 — A Manager Hides Fields Per Module, and Required Means Required When Shown]] and [[Element Hiding - final design pass]].

**Status:** decided, not built. Build tasks task-289 to task-291.

### 2026-10-06 — The audience editor is decided

**Context:** the React client could show an audience but not create or edit one (task-293, raised by the user). Decided with the user one question at a time.

1. **The group's page is the editor**: rules in "Who's in" and "Leave out", hand-added people below, the arithmetic beside them updating after each saved change, per channel.
2. **Rules stay flat** ([[ADR-188 — Audience Rules Are Flat, and May Read Engagement History]]): a field takes several values; values OR, fields AND, rules OR, exclusions subtract — no nested groups. A category always carries a score, so "interested in Beach" never means everyone.
3. **Engagement can be used in a rule**: received, opened or clicked, for a send, a campaign or any, in a fixed or relative period. "Opened" stays in — the company's call, and what reminders use. "Did not" is an exclusion.
4. **People added by hand** carry an optional reason and who added them; a list can be pasted (identifiers or email addresses, a report first, nobody created, up to 5,000); no CSV wizard.
5. **A group a send uses cannot be deleted**; every write states the group's version and is audited.
6. **CRM attributes and sales or product data** are a separate architectural decision: task-294 (synced and stored, or pulled when needed).

Recorded in ADR-188 and [[Audience Write Surface - final design pass]].

**Status:** decided, not built. Build tasks task-295 to task-298.

### 2026-10-06 — A rule can name several categories, each with its own score

**Context:** using the new editor (task-297), the user could not write "language de, active, Nature ≥ 5 or Wellness ≥ 5" as one rule: category interest took a single category, and a second rule with only Wellness let in every language. The decision already said a field takes several values; the build had not applied it to categories.

1. **Several categories in one rule**, any one of them enough, each with its own minimum score (above 0, 1.0 filled in).
2. **Not the pattern:** leaving out the complement ("leave out en, fr, nl") instead of saying "de" — it silently lets in people with no language and any new one.
3. **Recorded as the next step, not built:** an "Everyone must also" section applying conditions to every "Who's in" rule, for an "or" across different fields. Taken when real cases need it; engagement (task-298) is the likely source.

Recorded in the 2026-10-06 addendum to [[ADR-188 — Audience Rules Are Flat, and May Read Engagement History]].

**Status:** decided, not built. Build task task-300, before task-298.

### 2026-10-08 — A person for whom nothing meaningful rendered is not sent to

**Context:** ADR-086 said an email with no meaningful content must not be sent, and never said what "meaningful" is; nothing in the send path checked it, and a push whose only slot found nothing went out blank (task-228). Decided with the user 2026-09-28 and, one question at a time, 2026-10-08.

1. **Per recipient, after rendering.** A send never aborts because one person resolved to nothing.
2. **The floor, always:** skipped when nothing but the envelope rendered (email: only the header's subject and preheader; push: an empty notification). No "decorative" marker until a footer or divider module exists.
3. **The option, per send, off by default:** "Don't send if no slot resolved" — for sends where the personalised blocks are the point. Never applies to a variant without slots. Set at plan time: the JSON route and the existing plan form; React planning takes it over when built.
4. **Recorded as exclusions under the stage "render"**, with two reasons — "nothing to show" and "no personalised block found anything" — beside the other exclusion reasons.

Recorded in the 2026-10-08 addendum to [[ADR-086 — Decision Slots Fail Gracefully]].

**Status:** built the same day (task-228).

### 2026-10-08 — A machine's "ready for this channel" waits for a person

**Context:** ADR-174 decided that an integration (an agency, an AI agent) may say a record is ready for a channel, and that a person decides it in the approval inbox; until this was built, such a mark was refused (task-206). Two details asked of the user, one at a time:

1. **One open request per record and channel.** An agency marking a record ready for email and push holds two requests; the approval machinery gained a "scope" inside a request's subject for this.
2. **The approver is recorded as the one who marked it.** The machine recommends, the person publishes (ADR-082); the integration that asked stays in the request's history and the audit log.

Also: the hold has no deadline (built by task-210 the same day), the reviewer sees the record, the channel and the readiness warning, and an integration may still remove a mark directly.

Recorded in the 2026-10-08 addenda to [[ADR-174 — Channel Readiness Is Asserted, Not Computed]] and [[ADR-142 — Autonomous Workflows and the Automation Boundary]].

**Status:** built the same day (task-206).

### 2026-10-08 — Python dependencies are locked, with hashes

**Context:** the backend installed nine unpinned names, so every install took whatever PyPI served that day, and a mistyped name (`httpx2`) once went in unnoticed — the shape AI-hallucinated package names exploit (task-235). First item of the pre-review list. Decided with the user one question at a time:

1. **pip-tools writes the lock** — plain pip installs it, so an adopter needs no extra program.
2. **Every install checks hashes**, locally as much as in CI and deployment; runtime and dev tools are separate locks.
3. **A lock change is its own commit**, every new package gets a provenance check, upgrades go one package at a time, and CI will scan the lock once it exists (task-105).

The first lock records the versions tested that day, not the newest. Recorded in [[ADR-189 — Python Dependencies Are Locked With Hashes]].

**Status:** decided and built the same day (task-235).

### 2026-10-08 — CI blocks on defects and reports style

**Context:** no CI, no linter, no dependency or secret scanning (task-105), the first thing a reviewer looks for. Decided with the user one question at a time:

1. **Linters block on a small set of rules that catch real defects** and report everything else without failing — Ruff (undefined names, a name defined twice, unused locals…) and ESLint (recommended rules, rules of hooks); jsx-a11y warns, for the accessibility session. Not ~800 style fixes.
2. **Secrets:** the whole history scanned once locally (nothing found), then every push in CI.
3. **Vulnerabilities:** every push and weekly; block only on what ships, report dev tooling; fix by upgrading the one package, or an ignore with a reason and a date.

Its first runs found real problems: a model class defined twice that made two recipient routes answer 500, and published advisories in starlette and anyio — all fixed before CI went in. Recorded in [[ADR-190 — Continuous Integration Blocks on Defects and Reports Style]].

**Status:** built the same day (task-105); green on GitHub.

### 2026-10-08 — An integration reads what its permission writes

**Context:** every read on the API needs `view`, which every person has and an integration deliberately does not (it would hand every integration the recipient list). So a CRM connector could write a contact and not read it back — and could not reconcile (task-53). Decided with the user one question at a time:

1. **A write permission also admits reads of its own area** — no new permission names; read-only permissions can come later, when a read-only integration exists (reporting, task-58).
2. **Only what it writes:** an integration managing recipients reads people and their consent, not their activity, memberships or signals; derived data and reporting stay behind `view`.

Built as an explicit list of exact routes, so a new read route stays closed until someone lists it. Recorded in the 2026-10-08 addendum to [[ADR-166 — Inbound Machine Callers Are Authenticated Principals]].

**Status:** built the same day (task-53).

### 2026-10-08 — What an audit entry may say is checked where it is written

**Context:** the audit log promised two things nothing enforced: that its action names are a known vocabulary, and that it holds internal ids, never a person's contact details. Nobody reads it back yet, so a typo or a leak would go unnoticed until the operator screen is built — and two entries were already copying a person's email address into the log (task-52). Decided with the user one question at a time:

1. **One vocabulary, and an unknown action name is refused** when the entry is written, so a typo fails the first test that writes it.
2. **An email address in an entry is refused**, so erasing a person never means rewriting the log. The two leaking entries now record who by id, or drop the label. **Authored copy is exempt** — a name, a title, a subject or preheader may mention an address ("Reply to hello@…") without failing the save it records; the exemption is a short named list, and everything else fails closed.
3. **One person's history filtered by brand keeps their sign-ins and platform settings**, which belong to the person and to no brand.

Recorded in the 2026-10-08 addendum to [[ADR-153 — Audit and Accountability]].

**Status:** built the same day (task-52).

### 2026-10-08 — The AI modes are named by what they do

**Context:** the AI layer's three modes were called Mode A / B / C, and the roadmap below has Phase 4A / 4B / 4C. They are unrelated, and on 2026-08-07 the subject-line feature (Mode A) being done was read as Phase 4A being done, which misdirected a planning session (task-97). Decided with the user one question at a time:

1. **The modes are Assistive, Autonomous and Development** — what ADR-141, -142 and -143's titles already said.
2. **Dated records keep the letters** — the ADRs, this log, the queue — by the same rule as the product rename (2026-10-05); ADR-140's addendum is the key for a reader who meets "Mode A" in one of them. Living files — code comments, the business docs, the maps of content — use the names.
3. **A test keeps the letters out of living files**, since every ADR still uses them and they would come back with the first copied sentence.

Recorded in the 2026-10-08 addendum to [[ADR-140 — AI Capability Layer]].

**Status:** done the same day (task-97).

### 2026-10-08 — The dev database carries no name

**Context:** the dev database, its user and its Docker container were still called `newsletter`, kept on 2026-10-05 as a listed exception to the product's one name, to be renamed later (task-288). Decided with the user one question at a time:

1. **Name-free, not the product's slug:** database `app`, user `app_user` — where a name adds nothing, use none, so a second product rename never reaches it.
2. **No fixed container name:** container names are unique across the whole machine, so Compose names it per checkout instead.

Renamed in place after a full backup, data checked before and after; the user's `.env` needed no change. Recorded as a follow-up to `docs/business/decisions/naming-brand-tarrow.md`. The repository and its folder still carry the old name until the product name is legally cleared.

**Status:** done the same day (task-288).

### 2026-10-09 — Every marketing email can be unsubscribed from

**Context:** there was no unsubscribe anywhere — no link, no page, no one-click header — while Gmail and Yahoo require one-click unsubscribe from bulk senders and most marketing-mail rules require a visible way out (task-56). ADR-169 had already settled that it is a route, not a flow, and ADR-163 that an opt-out defaults to the brand that sent the mail. Decided with the user one question at a time:

1. **Unsubscribe first; double opt-in split off** (task-324), because nothing in the platform receives a signup yet — the CRM owns who agreed.
2. **A random token per sent message**, stored with it: no secret to configure, so no link already sent can break.
3. **Opening the link shows a page; only a button opts out** — link scanners open every link and would otherwise unsubscribe people who never clicked. A mail client's one-click button opts out at once.
4. **The sending brand by default; "everything from the company" only where a company setting offers it** — off by default, so a one-brand company never shows a confusing second option. Messages a person needs, such as sign-in codes, are never affected.
5. **A plain footer line now**, until the designed footer (task-301) replaces it.
6. **A new launch gate**: no public exposure until every marketing mail can be unsubscribed from.
7. **English now, all wording in one place**, so translation is an addition later.

Recorded in [[ADR-191 — Unsubscribe Is a Per-Message Token, a Confirm Page and One-Click]].

**Status:** built the same day (task-56); gate 10 closes with it.

### 2026-10-09 — A send left stuck by a crash is flagged, and a person releases it

**Context:** a send whose program dies mid-send stayed "sending" forever: the guard that prevents double sends refused every retry, and only a database edit could free it (task-325, found while finishing task-318). Three options were weighed — release automatically after a timeout, let a person release it, or both. **Decided by the user: both, with the platform only flagging** (option 3).

1. **The platform flags, it never releases on its own** — no timeout can tell a slow living send from a dead one for certain, and a wrong release could send the same campaign twice at once.
2. **"Stranded" means no activity for 30 minutes** on the send or any of its recipients; since task-318 every recipient is written just before its provider call, so a living send keeps moving.
3. **A person releases it**, with the planning permission (releasing mails nobody; the retry that could is still guarded by the sending permission), audited. The retry then skips what was sent, marks the recipient in flight as uncertain, and sends the rest — task-318's rules, unchanged.

Recorded in [[ADR-192 — A Stranded Send Is Flagged, and a Person Releases It]].

**Status:** built the same day (task-325).

### 2026-10-09 — Releasing a stuck send also clears its stuck approval

**Context:** when the program dies while an approval is running a send, the approval request stays "executing" too — deliberately, by the 2026-09-29 rule that a crashed request is a person's investigation, not a button. Since stuck sends can be released (ADR-192), the two halves disagreed: the send could be freed, its request could not, and while it stood no new request could be raised for that send (task-326). **Decided by the user: release clears it** (option 3 of three) — releasing the send already establishes that the run died, so the send's request is marked failed with it, in the same step, recorded as the releasing person's. Every other kind of approved action keeps the old rule until each is checked for whether retrying it is safe.

Recorded in the 2026-10-09 addendum to [[ADR-142 — Autonomous Workflows and the Automation Boundary]].

**Status:** built the same day (task-326).

### 2026-10-09 — A provider timeout counts as "maybe sent", and every send carries an idempotency key

**Context:** ChatGPT found that a Resend timeout was recorded as an ordinary failure and resent on retry — though the provider may already have accepted the mail before the answer was lost (task-327). The earlier rule applies (task-318: never risk a duplicate): a connection that never opened is a real failure and may be retried; anything later is "maybe sent" and never resent. **Decided with the user, in addition:** every send carries an idempotency key, the same on every retry, so Resend itself refuses a second copy for 24 hours — a backstop for paths nobody has foreseen.

**Status:** built the same day (task-327).

### 2026-10-09 — Someone else's change never replaces what you are typing

**Context:** ChatGPT found that an editor field replaced unsaved typing whenever the stored value changed — a refresh when the window regains focus was enough (task-329). The "somebody is working on this" notice cannot prevent it: it exists only in the variant editor, and appears only after the other person's edit has landed. **Decided with the user:** the typing stays, a notice under the field shows the other person's value, and — because it is rare and worth a look — leaving the field does not save over theirs. The manager chooses "Save mine" or "Use theirs". A field nobody has typed in still follows the stored value. In line with [[ADR-180 — A Lock Is Advisory for a Person and Binding for a Machine]]: a person is told, not blocked.

**Status:** built the same day (task-329).

### 2026-10-09 — Interview review: what later decisions had already answered

**Context:** before going through the open interview questions one by one, every open item was checked against what was decided after it was asked. That covered the technical questions from ChatGPT's round, the open business findings, and loose ends in the design interviews. The items that records or the code already answered were confirmed by the user in one go; only the rest are taken one at a time.

Business findings settled this way, each with its narrative in `docs/business-interview-baseline.md`:
1. **Duplication friction (P2-A3).** The deliberate wizard applies only to copying a campaign into another brand, where content is forked. Within a campaign, duplicating is one click. This matches the 2026-07-05 rule that friction follows risk, not the kind of act.
2. **Audit failing open (P2-D2).** Closed. The rules on what an entry may contain are enforced at write time, and the fail-open posture is stated in ADR-153 itself, not only in a docstring.
3. **Machine request budgets (P2-G2).** A per-key budget is the gateway's job (task-55). Inside the app, mail is what must be bounded, and it is: held sends need approval, and the recipient cap applies.
4. **No role for consent (P2-G3).** The premise was wrong. Admin holds every permission and can work through the API. The Manager's read-only consent view was decided.
5. **Accepted-but-unbuilt automation ADRs (I1).** Non-blocking. Accepted ADRs demonstrate a design, not a capability (POSITIONING.md, 2026-09-12), and parts are built now.
6. **Full erasure versus BI teams (P2-E3).** ADR-154 stands. It stays deferred to the lifecycle work (task-136), which must make the retention variation a named hook.

The technical items became queue tasks:
- task-330: an unsubscribe link must never point at localhost.
- task-331: a held request is void once its requester is switched off.
- task-332: CI pins its scanner and never cancels the weekly scan.
- task-333: no retry on a refused read.
- task-334: six stale comments.
- task-335 and task-336: parked records of deferred features.

The decision on held requests is recorded in a second 2026-10-09 addendum to [[ADR-142 — Autonomous Workflows and the Automation Boundary]]. The owed "a person's choice beats the engine's" record is an addendum to [[ADR-176 — A Negative Decision Outranks a Positive One]].

### 2026-10-09 — The business positions that lived only in ADRs and code comments

**Context:** the business baseline (Pass 2, finding P2-M1) found eleven business, legal or market positions written only inside ADRs or code comments, where a positioning pass would never read them. `docs/business/decisions/` is gitignored since 2026-09-25, to keep confidential items such as the naming draft private. **Decided by the user:** this decision log is the tracked business record. The folder stays private for confidential decisions. The ADRs keep the mechanism and point here for the business reason.

The positions, as the ADRs state them today:
1. **Brands do not share a lawful basis for contact.** Consent to one brand says nothing about another ([[ADR-163 — Per-Channel Consent and Addressability]], 2026-09-15 addendum §1). *Confirmed later the same day (P2-A2): a group-wide opt-in is the CRM asserting each brand.*
2. **Full erasure is the shipped default.** Pseudonymised retention is a documented variation, not a toggle ([[ADR-154 — Erasure and Retention]] point 2). Stays deferred to the lifecycle work (task-136).
3. **Consent proof is kept through an erasure**, under Art. 17(3)(e) GDPR and UWG §7 (ADR-154 point 6).
4. **Two installs, no mixed-but-separated mode**, for a company whose brands must be kept apart ([[ADR-150 — Tenancy and Access Model]] point 3; also BRIEF.md).
5. **The agency operator is not a role.** An agency works with the roles the company grants it (ADR-150 point 7).
6. **Time to the first working integration beats completeness: "a weekend, not half a year"** ([[ADR-160 — Channel Model and Composition]] point 6). *Confirmed later the same day (P2-F3): now a stated positioning claim.*
7. **One company-wide AI budget.** Per-brand budgets are a direction, not a build commitment (ADR-150, 2026-09-15 addendum). *Settled later the same day (P2-H2): still one pot, now monthly by default.*
8. **Passing data to an ad platform is a consent purpose of its own**, on a contested German supervisory line (ADR-163 point 3). The vocabulary itself is open in task-134.
9. **A letter is an advanced feature.** What we deliver for it is a library article, not a built channel ([[ADR-161 — Channel Execution Shapes]] point 5).
10. **Duplication is deliberate only where content is forked**, that is, a copy into another brand. Within a campaign it is one click (P2-A3, decided today).
11. **The shipped subject-line prompt's editorial house style** (`backend/app/ai/tasks/subject_preheader.py`). *Replaced later the same day (P2-H1): a neutral seed in the content's language, task-339.*

The four positions that were under review when this entry was written were decided later the same day, as marked.

### 2026-10-09 — Business findings decided one by one in the interview review

Each was decided by the user in its own question. The full narrative is under the finding in `docs/business-interview-baseline.md`.

- **Consent law (P2-E1): built for the EU, said plainly.** "No recorded opt-in, no marketing" is the deliberate default for the German and EU buyer, and it stays code, not a setting. A switch that lets an EU company send unlawfully with one click is worse than a seam a non-EU fork changes knowingly. The positioning says "built for EU consent rules", never "jurisdiction-neutral".
- **Teachability (P2-F1): channels do not claim "two files".** A claim like that is only worth holding as "at most two files, always". A channel cuts through rendering, addressing, consent and provider choice, so it is added from a documented checklist instead (ADR-160 addendum). Building blocks, AI tasks, decision strategies and approval actions largely keep a one-or-two-file shape; whether the positioning says so is not yet decided.
- **The shipped AI prompt (P2-H1): a neutral seed in the content's language.** The subject-line prompt keeps only its parsed format and the 60/90-character limits. The developer's taste rules go, a marked line awaits the company's own house style, and suggestions come in the language of the content (task-339).
- **Audit before beta (P2-D1): every send and every consent change, with who did it.** A send fired directly (by a person, or by an integration allowed to send unattended) is audited like an approved one. A consent change by a person or integration names its actor; a recipient's own unsubscribe stays in the consent history. Required for public beta: launch gate 11, task-340.
- **Unattended machine sends (P2-G1): a ceiling per integration.** Up to its own recipient ceiling, an integration may send without a person; above it, the send waits for approval. Friction follows scale, as decided for people on 2026-07-05 (ADR-166 addendum, task-341).
- **Security numbers (P2-B1): session lengths are the company's, attack resistance is the product's.** Absolute and idle session length become bounded company settings. Sign-in code lifetime, guesses and request limits stay in code as a stated exception to "numbers belong to the company" (ADR-151 addendum, task-342).
- **What brands cost a single-brand company (P2-A1): two costs, said apart.** Running it costs a default value, tested. Extending it costs a rule that every table, route and permission follows. The pitch may claim the first and must name the second to developers and agencies (ADR-150 addendum).
- **Consent purpose (P2-E2): never assumed.** The API refuses a consent assertion without a purpose, like every internal consent function since task-42 (task-343). Which purposes exist stays with task-134.
- **Addresses in the platform (G1): the July intent was replaced, and now it is said.** "Identifiers only, never the email" (2026-07-05) gave way to ADR-163's local address store: the platform holds the addresses it needs to deliver, synced from the CRM, which stays the source of truth. The pitch must not claim "no personal data held". Where a salutation's data comes from stays deferred.
- **Group-wide consent (P2-A2): per brand by default, the CRM speaks for the group.** A group with one opt-in has its CRM assert each brand the opt-in covers. There is no setting and no code; whether the opt-in legally covers a brand is the company's call.
- **Machine keys (P2-B2): an optional expiry date at issue.** The company picks the length, and the integrations list shows each key's age and expiry. An expired key is refused like a revoked one. Optional, so an unattended integration never breaks overnight by default (ADR-166 addendum, task-344).
- **Credentials in the UI (P2-C1): the environment wins for the keys the platform uses.** The sending and AI keys are set in the environment or the company's secret store. The UI only shows whether they are configured. Inbound integration keys (issued, hashed, shown once) were never in conflict (ADR-152 addendum).
- **Multilingual newsletters (P2-F2): one variant per language.** Each language is its own variant, sent to an audience filtered by the recipient's language. That is today's tools and no new layer. A language axis on content is a later idea, if the pattern proves too laborious.
- **The one speed we claim (P2-F3): time to the first working integration.** "A weekend, not half a year" is now a stated positioning claim in BRIEF and POSITIONING, beside the ceded campaign-production speed. Like every claim, it must be demonstrable.
- **AI budget (P2-H2): one company pot, monthly by default.** The period is a company setting, and every AI run records who triggered it, so spend can be split later (ADR-144 addendum, task-345).
- **AI vendor claim (P2-H3): "swappable, one worked example".** Until an EU-hosted adapter exists, nothing claims GDPR-friendly or EU-hosted AI. The constraint is in POSITIONING.md; the EU adapter stays deferred.
- **Security checks after handoff (BF-CI1): the fork's owner.** A fork's checks cover that fork; its owner runs them against the deployed version and acts on them. We maintain the reference, not forks (BRIEF, task-55).
- **Unsubscribe links over time (BF-SUB1): the product guarantees the token, the adopter the address and the records.** A token never expires. The link's domain should be the company's own, kept reachable by the adopter (task-55). Retention must keep the unsubscribe lookup working for a minimum period (task-136; ADR-191 addendum).

### 2026-10-10 — An email's legal footer is fixed; its look is the company's

**Context:** what a recipient sees at the top and bottom of an email did not exist (task-301). Every marketing email already carried a small fixed unsubscribe line, and a brand held nothing but its name. **Decided by the user, one question at a time:**
1. **Two layers.** What the law needs is never optional: the frame appends the unsubscribe line plus the brand's legal details to every marketing email. The designed header (logo) and footer (links, special texts) are ordinary modules a manager places, so a brand can have as many footer variants as it likes.
2. **A brand profile holds the legal details, in several named sets.** One brand may send for more than one legal entity: one set is the default, and a campaign may pick another. A marketing send is refused while its set lacks a required field.
3. **Brands share one structure but get their own colour and font**, on top of the shared stylesheet.
4. **Decoration never counts as content.** An email holding only a header and a footer still has "nothing to show".
5. **The logo is a web address for now**, and an uploaded asset once asset management exists.
6. **The invisible "envelope" module (subject, preheader) is renamed**, so the visible logo module can be called header.
7. **A preference center is parked** as its own task.

Recorded in [[ADR-193 — An Email's Legal Footer Is Fixed, Its Visible Header and Footer Are Placed Modules]], with an addendum to ADR-191 (the fixed line is permanent, not a stopgap). Built in task-349, then task-350, then task-351; the preference center is task-348.

### 2026-10-11 — Brand profiles: one choice per email carries its look, texts and legal details

**Context:** the user pointed out that one company may need several looks (a flashy marketing one, a calm transactional one, a dark Black Friday one), with different menu links, hotlines, footer texts and tracking per look. The day before, ADR-193 had split this into legal-detail sets and per-brand colour and font. **Decided by the user, one question at a time:**
1. **Brand profiles.** A brand has as many as it needs. The first is the default, profiles can be duplicated, and deleting one falls back to the default. A profile holds the look, images, texts, links and tracking.
2. **The structure is the company's.** Which fields a profile has is declared in a setup file per installation (one company needs two font sizes, another four), around a fixed core of legal details and unsubscribe wording.
3. **Chosen on the variant**, which allows A/B tests of designs. Frozen with the snapshot, so editing a profile never changes what was sent.
4. **Legal details on every email.** The unsubscribe wording comes from the profile; the link and one-click header stay the platform's; a marketing profile must have the wording.
5. **Marketing or transactional per profile.** A transactional profile skips the opt-in check, so it needs its own permission, is audited and is visibly labelled.
6. **One profile per language. UTM tags on links from the profile.**
7. **The manager app keeps one palette and its fonts**; only the working brand's logo comes from its profile. This was narrowed the same day after reading the design draft, so the draft's colour meanings (teal for the system, ochre for a person) hold.

Recorded in [[ADR-194 — Brand Profiles Carry an Email's Look, Texts and Legal Details]], which supersedes ADR-193: the third supersession so far. Built in five slices: task-350, task-354, task-351, task-355 and task-356.

### 2026-10-11 — The focus is the November presentations; the own install waits for positioning and naming

**Context:** the user plans talks in November 2026 with two agencies and one potential client's use case, with a live demo that shows how the platform actually works. The user also wants the product's own website, with its own install of the platform, as the first adopter and live proof — but not yet. The beta scope of 2026-08-22 had neither. **Decided by the user:**
1. **The November presentations are the working focus.** The system need not be final; the flow it shows must be real and the screens it uses finished. The list, with its tasks, is [[PRESENTATIONS-2026-11]]; `BETA-SCOPE.md` is marked dated.
2. **For both audiences:** the real end-to-end flow in the React client, images, MJML blocks and two brand profiles, salutations, the category graph, users, roles and keys in Settings, AI that drafts, categorises and translates content and prepares a variant from a topic, a decision on double opt-in, an answer on journeys, and a rough install and implementation sketch. **For the agencies:** licensing options.
3. **The own project comes after name clearance and branding, and after the positioning statement and playbook strategy** — the user called the latter important. Only then the install (task-347 stays parked). What that install will take is logged in the same file, so it is visible now.
4. **No "living" decisions** (picks recomputed in the background) until AI-driven slots make send-time decisions expensive.
5. **The working name is reopened, positioning first.** A product with the same name was found in the same market the same day. The positioning statement comes first, then a naming round; the November presentations run under a neutral working name. The details stay in the confidential naming record.

### 2026-12-01 — The first pilot is wanted for summer 2027; until then the base product and the own install

**Context:** the pilot demo of 2026-12-01 ([[DEMO-2026-12-01]]) went to a multi-brand B2C client that has just introduced a CDP. The client is named only in the confidential talk guide, not here. They want a pilot and favour it strongly, but they need time to learn their new CDP first. Their questions in the call (data location, automated triggering, push and in-app, IT effort, web interest, content across brands, block changes) were answered there and checked against the code. **Decided by the user:**
1. **The pilot starts no earlier than the end of Q1 2027, more likely summer 2027.** In Q2 2027 come planning and business-case workshops with the client, before implementation starts.
2. **The client hosts the platform themselves from the start.** We never host an instance for them, so we are not their processor. The self-hosting effort is discussed with their IT in 2027. The install script (task-374) and the run reference deployment (task-347) are what that talk needs.
3. **Client-specific integration is part of the implementation project, not product work before it.** That means automated sends triggered from the CDP, push and in-app through their provider, and the two-way data exchange with the CDP, including web interest. Web interest comes in through the CDP; the platform gets no web tracker of its own.
4. **Until the pilot, the working focus is to finish the base product and to get the own website and install running** (2026-10-11, point 3), so the own launch can line up with the client's go-live.

### 2026-12-01 — Ready by implementation start, public at go-live; the queue in three tiers

**Context:** the same day's decision set the pilot for summer 2027 and the base product and own install as the focus until then. The queue still carried the order of the November presentations. **Decided by the user:**
1. **Everything is ready by implementation start** (target 2027-07-01): the starter package as a released version, the own install, the website, the playbook, the brand and the marketing plan.
2. **The public launch — website, playbook, socials — comes at the pilot's go-live**, so it can show a real case.
3. **The queue is split in three tiers:** musts by summer, nice-to-haves along the way, and items after go-live or only when a client asks or pays. Items that look droppable are archived only after the user confirms each one.

The plan, its timeline and every task's tier are in [[ROADMAP-2027]].

### 2026-12-03 — The positioning statement is adopted; launch gate 1 closed

**Context:** the critical path to the summer-2027 pilot runs positioning → name → brand identity → website, and no statement had been adopted (task-375). The November agency talks gave no signal on the positioning; the first pilot (2026-12-01) came straight from a multi-brand company, not through an agency. Four drafts were written and stress-tested twice with `positioning-critic`. **Decided by the user:**
1. **Agencies and freelancers stay the primary audience**, as rule 1 of `POSITIONING.md` says. The company that buys directly is served by the same statement, not addressed first.
2. **The claim is the pilot demo's opening line: the company keeps the core.** The adopted statement, in `POSITIONING.md`:
   > For agencies and freelancers who build email marketing for mid-sized companies, [Product] is a single-tenant platform that runs on the client's own infrastructure and keeps the core in the client's hands: content and campaigns, and each automated content choice with a written reason. The client's CRM stays the customer record; consent is checked before every marketing send, per brand. The sending service and the AI sit behind written contracts, with one real provider and a mock each. The design decisions behind the code are written down, so the agency can tailor it and explain it to the client.
3. **The CRM is not a replaceable part, and consent is enforced, not owned.** The first draft said both, and contradicted [[ADR-120 — CRM as Customer Source of Truth]]; the critic called it fatal.
4. **Adopted now, with conditions on public use.** "Tailor" is not said publicly until the licence grants it (task-313). Task-404 is fixed before the statement stands beside a demo. "Per brand" grows to "per brand and channel" only when a second channel sends.
5. **"Multi-brand" is left out of the audience**, though the pilot is multi-brand: it narrowed the audience without a reason.

Gate 1 is closed in `LAUNCH-GATES.md`. The naming round (task-376) can start; the name should carry this statement. Task-375's second half, the playbook's strategy and structure (gate 8), stays open.

*Later the same day:* the "tailor" condition in point 4 is lifted. The licence decision below (Apache-2.0 for the code, CC BY 4.0 for the docs, task-313) grants agencies the right to tailor the code, so the statement may be used in public in full once task-404 is fixed.

### 2026-12-03 — The code is Apache-2.0, the docs are CC BY 4.0

**Context:** the project called itself open-source without a licence, so nobody outside had any right to reuse it (task-313). [[ROADMAP-2027]] puts the licence first among what agencies and client IT ask. The options were weighed against the business model, where agencies tailor forks, clients self-host, and the revenue is the playbook, the starter package and workshops, never hosting. The comparison was Apache-2.0, MIT, MPL-2.0, AGPL-3.0 and source-available licences (BSL/FSL), each scored against the project's ideals. A check of the installed dependencies found no GPL. Every runtime dependency is permissive, apart from `psycopg2-binary` (LGPL-3.0) and `certifi` (MPL-2.0), both used unmodified, so no dependency ruled out any option. The comparison was written by an AI assistant and is not legal advice. **Decided by the user:**
1. **The code is licensed under Apache-2.0.** Agencies can deliver tailored forks on any terms, client legal departments know the licence and its explicit patent grant, and §6 grants no trademark rights while the name is not cleared.
2. **Everything under `docs/`, the playbook and the ADRs included, is licensed under CC BY 4.0.** Agencies may reuse it commercially with attribution, and the credit travels with it. The playbook can still be sold as an edition, since the licence is not exclusive.
3. **The copyright holder is Diede Slembrouck**, named in `NOTICE` and `docs/LICENSE`.
4. **AGPL-3.0 was rejected knowingly.** The user weighed that, under Apache-2.0, a large vendor (Salesforce or Selligent were named) could copy code into a closed hosted product without any user ever seeing a licence notice. Apache's notice duty applies only when copies are handed on. AGPL would deter that, but its friction lands on every agency and client IT department, while the vendor case is unlikely. What a vendor would want is the architecture, which lives in the published docs, and copyright protects no ideas under any licence. The protection that is left is the name, which a clone may not carry, and the expertise behind the playbook.
5. **The door stays open.** While the user is the sole author, future versions can take another licence; released versions keep theirs. If that flexibility should survive outside contributions, a contributor agreement has to be in place before the first one arrives.

The seed texts and the demo images were generated with ChatGPT and ship under these licences. Whether AI output is protected by copyright at all is unsettled. Have the choice checked by a lawyer before the first outside release.

### 2026-12-12 — The playbook's structure: a website of principle articles around the vision; launch gate 8 closed

**Context:** Phase 4A asked who reads each chapter, what each chapter promises, the playbook's voice, and how the extension points ("Ausblick") read as intentional. Nothing had been prepared (the Cowork start left nothing in the repo). Decided with the user one question at a time (task-375, second half). BI as a third reader is left for later.

1. **Two readers: the client's marketing manager and the developer.** The manager is the client company's marketing or CRM manager, who works in the manager app; the agency's strategist reads the same chapters to explain them, not a third role. The developer is whoever tailors the code, the agency's or the client's IT.
2. **The vision is the centre, not the client quotes.** "Keep the core, change everything around" leads; each article is one principle derived from it, followed by the ADRs behind it, the code and a real case. This replaces §3's rule that every chapter opens with a client quote: repeated, it reads formulaic, and a reader without that complaint would think "this is not for me". The three pain quotes may appear where they fit.
3. **Two layers per article:** the principle and what it means for the manager (what you see and decide in the app) first, then the developer layer (ADRs, code, seams). One principle text, so the two readings cannot drift. Separate tracks per role live in the marketing journeys around the playbook (automated email and push sequences), not on the website.
4. **No "Ausblick". Each developer layer ends with "how you could extend it":** what is deliberately left open, the seam (contract) it sits behind, and an example, existing (the drop-a-file module) or sketched in prose. These are offers to the reader, never promises that we will build it.
5. **English only.** The first pilot client is a company whose first language is English. German or other languages may follow; not planned now.
6. **The voice:** plain and direct, second person, short sentences, no superlatives. Every claim in the manager layer is checkable in the developer layer below it. Limits are said openly (a POC choice, something deliberately left out). The manager layer carries no code, paths or ADR numbers in its running text; the developer layer is precise and assumes a working developer. It should sound like an engineer explaining their decisions to a client, not like a vendor.
7. **Eight chapters.** 0 is the fixed entry; 1–7 have no reading order on the site:
   0. Keep the core, change everything around (the vision, what the core is, the two layers, how to read them)
   1. Your content stays yours (content and campaigns in your system; referenced, never copied)
   2. Every automated choice has a written reason (what was picked for whom and why, reconstructable)
   3. The CRM owns the person; the platform enforces consent ([[ADR-120 — CRM as Customer Source of Truth]]; checked before every marketing send, per brand)
   4. Machines propose, people decide (AI and integrations suggest; a person approves what has consequences)
   5. Sending and AI sit behind contracts (one real provider and a mock each)
   6. Extend by dropping in a file (modules and decision strategies follow a contract and are picked up)
   7. The decisions are written down (the ADRs, how an agency tailors and explains them, evolving the package with an AI coding assistant, Phase 4D)

   The order 1→7 is kept as a **suggested sequence** for the automated journeys (which article to send when), not imposed on the site. Running it on one's own infrastructure is not a chapter: it belongs to the starter package's documentation (task-347) and would be the one chapter with nothing for the manager.
8. **A website, not a linear book.** "Website and/or ebook" (Phase 4C) becomes a website; no ebook is planned now.
9. **Navigated as a network of playbook pages, not a table of contents.** Chapter 0 is the hub. Every article stands on its own (no "as we saw in chapter 3"), so a journey email can link into any of them. Each page shows the pages it connects to, by type: *builds on* (one principle on another), *shown in* (an article and the case pages that show it), *extended by* (later how-tos). The ADRs sit one step down, reached from the developer layer; the site does not mirror the Obsidian vault, and not every ADR needs a place (some may be summarised or left out).
10. **Real cases get pages of their own,** linked from every article they show and linking back (4B, task-414). Articles about a concrete function may later get explanatory videos or how-tos; noted, not planned.

Launch gate 8 is closed in `LAUNCH-GATES.md`. Still open for 4C: how the ADRs are published one step down (the vault's wikilinks do not render on a plain repository page), the site's tooling, and the cases themselves (gate 9).

### 2026-12-13 — Every installation needs a CRM; double opt-in runs through the platform

**Context:** task-324 asked where a double opt-in signup comes from, since nothing in the platform receives one. Decided with the user one question at a time (2026-12-12/13); the architecture is recorded in [[ADR-202 — The CRM Sits Behind an Adapter Contract, Called Through an Outbox]] and [[ADR-203 — Double Opt-In Is a Server-to-Server Signup, a Guest Entry and a Self-Confirming Page]]. The business positions in it:

1. **Every installation needs a CRM.** The platform is not a CRM-light and is said not to be one: use systems for what they are made for. The playbook states the minimum CRM an installation needs (a stable person ID, an API with a machine key, find or create by email, writable consent fields, a signed or configurable outgoing call, a "changed since" list, about one call per second); the draft wording is in the gitignored `docs/business/decisions/crm-choice-and-minimum-crm.md`.
2. **The own install runs Twenty, self-hosted, next to the platform,** and it is the first real CRM adapter (EspoCRM the runner-up). It passed checks on a scratch install on 2026-12-13. Twenty has a "Campaigns" section of its own; the playbook says which tool sends what.
3. **The website triggers the confirmation mail through the platform,** not through the CRM, because website → CRM → platform lags. The confirmation comes from the brand's own domain and look.

### 2026-12-13 — The push channel is proven by Web Push on the own website, not by an app

**Context:** the push channel exists in the platform but has only ever gone out through the mock provider (the demo's "app users" are fictional device tokens). To show the omnichannel approach on a real installation, one push provider has to deliver for real, the way Resend does for email. Decided by the user in a chat session on the Mac mini; the working copy is the gitignored `docs/business/decisions/web-push-as-proof-channel.md`. A business decision, not an ADR: the mechanism (the provider as a send and feedback adapter, capabilities stated explicitly, provider-specific data never architecture-critical) is already [[ADR-100 — Provider Layer as Send and Feedback Adapter]], [[ADR-101 — Provider Capabilities Are Explicit]] and [[ADR-105 — Provider-Specific Data Must Not Be Architecture-Critical]]; this records which provider proves it and how the site presents it.

1. **The push seam is proven with Web Push** (the browser's Push API and a service worker, signed with VAPID keys), not with a native app: no app, no app store, no APNs or FCM setup. This is not a stand-in until an app ships. Web Push is a channel of its own that the industry treats as an equal alternative to app push (Airship, for one, runs "App" and "Web" as parallel push channels: a site without an app sends web push today, a site with one can run both). That symmetry makes it a clean one-worked-example fit for the provider-adapter pattern, as Resend is for email.
2. **The site leads with the benefit, not with the missing app.** "Get real-time updates in your browser, no app needed" rather than "we don't have an app yet"; "yet" is dropped unless an app is actually on the roadmap, because otherwise the copy apologizes for a deliberate choice.
3. **The platforms differ, and the copy has to say so.** On desktop and Android a visitor subscribes with one browser permission prompt in the tab they are on. On iPhone and iPad (Safari 16.4 and later) push works only for a site added to the Home Screen as a web app first; a visitor in a plain Safari tab cannot subscribe at all. So any single "accept push" message needs either a separate "on iPhone: add to Home Screen first" step, or iOS is left out of the push pitch for now and stays on email.

**Open, not decided here:** whether the iOS Home Screen step is built now or the launch is desktop and Android only; and that the browser's permission request (`Notification.requestPermission()`) should come only after a soft ask that explains it, never unprompted, because the browser asks once: a decline cannot be asked again unless the visitor re-enables it in the browser's settings. The implementation still needs its final-design pass (where a web push subscription lives as an address, how the provider reports an expired one), and an ADR if that pass finds a decision the provider ADRs do not already cover.

### 2026-12-13 — The own install: a rented server, run as Docker Compose, backed up to HiDrive

**Context:** task-347, unparked on 2026-12-01, runs the reference deployment for the pilot client's IT talk. Decided with the user one question at a time; the technical shape is written into `docs/reference-deployment.md` § "The own install". It is documentation, not an ADR, as ADR-152's scoping call of 2026-09-18 decided: a hosting choice must not become an architecture commitment adopters inherit. The business positions in it:

1. **The own install runs on a rented Hetzner Cloud CX33 in Germany** (4 vCPU, 8 GB, 80 GB; about €8.49 plus €0.50 for the IPv4 address a month excluding VAT, as of November 2026), sized for the platform and Twenty. The user rents it; Claude orders nothing.
2. **It is rented once the install runs end to end locally in Docker,** not after "all features". From then on each release goes to the server, so the deployment is practised continuously. At first it is closed to the public, holds no real people's data, and mails through the mock provider.
3. **Backups go off-site to the user's own Strato HiDrive,** another company than the server's, encrypted before they leave the server; to check: protocol access on the HiDrive plan (fallback: a Hetzner Storage Box).
4. **Watching is a free outside uptime service** that emails the user; no monitoring stack is run.

### 2026-12-24 — The library shows no reading order; a passage has its own

**Context:** clarifies points 7 and 9 of the 2026-12-12 entry on the playbook's structure; neither changes. A **passage** is a whole course of steps sent by email or push. A passage has an order, and a page or decision can belong to several passages, so the website needed a rule for when that order shows. Decided by the user.

1. **Reached from the website itself,** a page lists the passages it belongs to, without step numbers. The library keeps no reading order.
2. **Reached from a passage's email or push, or by opening a passage from that list,** the page shows the reader's place in that passage ("step 3 of 6") and the next step.

How the website knows which passage a reader came through is left to the website's design. Nothing is built.

### 2026-12-24 — The public repository comes first; the own installation is set up in one onboarding session

**Context:** with the own domain in place, the question was whether to build the own, real-world platform now in a private repository and move useful parts into the starter package afterwards, or to keep working here and set the own installation up once the package is ready. **Decided by the user:**

1. **Work continues in this repository.** The own installation is not built up alongside it. Growing both together would hide how hard a first setup really is, and moving parts back would mean separating them from the own details each time.
2. **The own installation is set up in one onboarding session** when the package is ready for a first install. That is the dry run of task-421, planned for May 2027, with the own installation as the filled-in example of the intake document (task-420). It tests whether a platform can be set up as easily as claimed.
3. **A bare server run comes earlier, in January or February 2027** (task-347): the standard package with demo data and nothing of the own installation in it. The pilot client's IT talk in Q2 rests on it, and it settles server, certificate and backup problems before the session.
4. **The own installation has a private repository and installs a released version.** The session changes only an installation's seams, as [[ADR-201 — An Adopter's Setup Session Changes Only the Installation's Seams]] proposes; that record has to be accepted first. What fits no seam is written down as a gap and handled here, not patched there.

Preparing the own domain for sending may happen at any time and does not start the session. Name clearance (task-376) still comes before anything goes public.

### 2026-12-25 — The open decisions, gone through one by one

**Context:** 28 decision tasks were open. The user answered the ones that could be answered without an interview, a legal check or an outside test. The architecture is in the records named here; the business positions are:

1. **Open tracking stays each company's choice (task-353).** The platform keeps offering it with a default weight of 0, and the provider's own switch is the company's. **The own install does not track opens; only clicks count.** Advice to companies: if you would need consent for it, don't track opens. Recording opens only with a tracking consent may become necessary later. The user expects the French rule to become EU law; that has not been checked with legal advice.
2. **Nothing in the catalogue is ever hard-deleted, and records about people's mail are cleaned up on a schedule (task-136, task-117).** The default period is 24 months per kind of data, adjustable per installation. It is a suggestion and goes to legal review. [[ADR-209 — Catalogue Items Are Archived, and Person-Related Records Are Pruned on a Schedule]].
3. **A pause is recorded on the person with a reason code, and a legal block cannot be overridden in an audience (task-135, task-231).** The consent note becomes a code from the same list (task-246), provisional until legal review. [[ADR-208 — A Pause Is an Event on the Person, With a Reason Code]].
4. **The minimum CRM does not need contacts without an email.** Push for visitors nobody knows yet does need them. A CRM that cannot hold them still works, with push for known people only (task-430, ADR-202 addendum). This adds to the list in the 2026-12-13 entry, "Every installation needs a CRM", point 1.
5. **AI writes one subject per variant, and a person picks (task-125).** No subject per reader. The server fetches no web address for a draft (task-388). ADR-141 addendum.
6. **The old Jinja UI goes screen by screen (task-312),** and a draft can be shared by a link that expires (task-230). [[ADR-210 — The Jinja UI Is Retired Screen by Screen]], [[ADR-211 — A Draft Preview Can Be Shared by an Expiring Link]].
7. **ADR-201 is accepted:** a setup session changes only the installation's seams. The own installation's session rests on it (2026-12-24 entry, point 4).
8. **Contacts are not synced to the sending provider (task-128, dropped).** The CRM is the source of truth, and sending does not need a copy.

**For legal review before real people's data is used:** the reason codes and the consent note, the 24 months, how long unsubscribe links must keep working, and open tracking.

**Update, 2026-12-27, on item 3:** if a CRM sends an opt-out with a reason that is not on the list, the opt-out still counts. The reason becomes `other`, the text is kept nowhere, and the CRM is told. The same goes for a source the CRM cannot speak for, which becomes `crm`. [[ADR-163 — Per-Channel Consent and Addressability]], addenda 2026-12-27.

**Still open:** what n8n must do (task-119). A website signup and the CRM consent sync are in. n8n may not be needed at first, because a tool of the user's own, not in this repository yet, lists a subscriber's next emails and lets them skip or move one.

### 2026-12-26 — What the round of open decisions had left over

1. **Erasing a person keeps nothing that would recognise them later,** not even a legal block or a refusal of all mail. An erasure required by law has to be done in every system, the CRM included, and the company carries that out. If the CRM supplies the person again, they arrive as new. [[ADR-154 — Erasure and Retention]], addendum 2026-12-26.
2. **Ending one pause never ends another.** Only the source, or someone allowed to act for it, lifts a legal block. [[ADR-208 — A Pause Is an Event on the Person, With a Reason Code]], addendum 2026-12-26.
3. **Campaign and variant totals are saved before old sends are removed.** Clicks per link are not. [[ADR-209 — Catalogue Items Are Archived, and Person-Related Records Are Pruned on a Schedule]], addendum 2026-12-26.
4. **Unsubscribe links work as long as the person is in the system,** unless the company sets a shorter period. This answers the length the 2026-12-25 entry left open; it still goes to legal review.

### 2026-12-26 — What other systems can do with the platform is a list of five

**Context:** answers what the 2026-12-25 entry left open (task-119). The architecture is in [[ADR-142 — Autonomous Workflows and the Automation Boundary]], addendum 2026-12-26. Decided by the user:

1. **The first setup works without n8n.** It stays optional, for a company that already runs it. The user's own tool named in that entry is a design with one trial so far, not a working program.
2. **The package promises five things, whichever CRM or tool is used:** contacts and consent come in from the CRM; signups and consent changes go back to it; the CRM puts people into an audience or takes them out; another system starts sends; another system reads who received one. Two small additions follow (task-443, task-444).
3. **What a person did on a website belongs to the CRM,** for example a download, a booking or a purchase. If an email needs it, the CRM passes it on. The own install stores downloads in its CRM only, as part of its sales funnel; that is its own business case and not a feature of the package.

Sales and product data are not on the list until task-294 is decided.

### 2026-12-26 — What a company knows about a person stays in its CRM unless there is a reason

**Context:** closes task-294, which the entry on other systems above left open. The architecture is in [[ADR-212 — Related Data Stays in the CRM Unless It Is Declared, Carried or Pulled]]. Decided by the user, one question at a time:

1. **The CRM is the default place.** Four questions decide whether a value is stored in the platform, carried with one send, or fetched for it: is it sensitive, are people chosen by it, does it belong to one event, is it only shown and changes often. The intake document asks them.
2. **Only storing is built now.** What else is needed depends on the business model and the use case.
3. **A company lists the fields it stores in a setup file.** The file is also its answer to which personal data it keeps and why.
4. **An outdated group from the CRM warns and never stops a send.** A manager decides.
5. **Order and sales data get a guide, not tables in the package** (task-120). They differ too much from business to business.

### 2026-12-26 — Large sends are built now, and every company gets a guide to its send engine

**Context:** the platform mails one person after another, which takes days for a million people (task-363, task-127). It was planned for after go-live. Decided by the user, one question at a time; the design is in `docs/architecture/interview-prep/Send Engine - final design pass.md`:

1. **Built now, not after go-live.** Most companies mail 100,000 to 500,000 people, and the pilot client over a million. The own platform starts small, on the smallest server, with the same engine.
2. **The guide matters most:** `docs/how-to-choose-your-send-engine.md` starts from a company's largest audience and goes through its provider's limits, its server's limits, the standard engine, and what can be changed.
3. **An hour or two for a million people is good enough.** Few companies need everyone reached at once, and their website has to hold the visitors. Quicker needs a faster server; under 30 minutes, the guide explains preparing mails beforehand.
4. **A running send can be stopped and continued.** The user knows this as a regular problem in companies. It is not unique: Salesforce describes pausing a send too.
5. **The limit of 1,000 people is a working default, not one to ship.** Each company sets its own.
6. **A call without an answer may be repeated where the provider recognises the repeat.** This narrows the 2026-10-09 entry on provider timeouts; without that safeguard, "maybe sent" is still never sent again.

The architecture is in [[ADR-213 — Large Sends Run in Portions Through a Worker]].

**Update, 2026-12-27: item 5 is reversed by the user. A new installation keeps the limit of 1,000 people per send.** While a company connects its CRM and tests, mailing its full database by mistake is most likely, so this is the most critical moment. The platform says that it is a safety limit, and an administrator raises it once they trust the setup (task-127.6).

### 2026-12-27 — Other systems may send in events that count towards a reader's interests

**Context:** came up while planning how a website and the platform work together. It narrows point 3 of the entry "What other systems can do with the platform is a list of five". The architecture is in [[ADR-142 — Autonomous Workflows and the Automation Boundary]], addendum 2026-12-27. Decided by the user:

1. **The package gets a general endpoint for such events.** It is the sixth thing the package promises other systems. Not built; its design is still to be decided.
2. **Which actions count, their points and how fast they fade are each company's choice.** Visits and reads on the own website are the own install's business case, not a feature of the package.
3. **What was bought, booked or downloaded still belongs to the CRM.**

## 6. Roadmap

*Strategic, phase-level sequencing (Phase 1-4). For the granular, prioritized queue of specific bugs/features decided while working through the interview-prep review, see `docs/backlog.md` instead.*

### Status at a glance — updated 2026-09-12

> **Caveat (2026-09-12):** the ✅ marks below were asserted between 2026-07 and
> 2026-08-02 and have not been re-verified as a set. Two are now known to be
> *done-then-superseded* by the omni-channel ADRs (the `consent_status` column
> and the `subject`/`preheader` columns), and one Phase-2D item the backlog
> still listed as open was found already built. Treat the table as a record of
> what was claimed, not a current audit.

| Phase | Item | Status |
|---|---|---|
| 1 | 1A strategy contract · 1B template contract (MJML, ADR-131) · 1C override model (`ContentOverrideDB`, field-edits) | ✅ done |
| 2 | 2A content mgmt · 2B campaign+variant builder (module create/**edit**/delete/reorder, hero/CTA fields) · 2C send prep | ✅ done |
| 2 | 2D decision-slot config — strategy dropdown, config-shape enforcement, **category picker** (name-based multi-select) | ✅ done |
| 3 | 3A rule-block audiences (incl/excl, pins) · 3B content-driven system suggestion (+ recalculate) · 3C signal layer (ADR-132) | ✅ done |
| 3 | 3D AI-based audience selection | 🟡 **unblocked** — automation now designed (ADR-140–144); not built |
| — | **AI layer design** — five ADRs: [[ADR-140 — AI Capability Layer]] · [[ADR-141 — In-App Assistive AI Actions]] (Mode A) · [[ADR-142 — Autonomous Workflows and the Automation Boundary]] (Mode B) · [[ADR-143 — AI-Assisted Development Boundary]] (Mode C) · [[ADR-144 — AI Data and Model Governance]] | ✅ designed |
| — | **AI layer build — Mode A, first task.** `AIProvider` adapter + zero-cost mock · versioned manager-owned prompts · spend cap enforced as a pre-call gate · audit/cost ledger · "Suggest subject & preheader" on the variant with inline accept | ✅ done |
| — | **Real Claude adapter** — provider-counted tokens feeding the pre-call gate, governed model selection in Settings, USD spend alongside the token bar, free mock runs excluded from the ledger. Verified live on `claude-opus-5`. | ✅ done 2026-08-02 |
| — | **Approval inbox** ([[ADR-142 — Autonomous Workflows and the Automation Boundary]] §4) — pending actions, one screen filtered to waiting/decided/all, expiry, and the action history on the audit log | 🟡 built 2026-09-19 for its **Mode B** consumer: a machine send is held and approved in-app. The **Mode A** half is not — an AI suggestion is still a `?ai_run=` query string, and the suggestion-history surface (`docs/backlog.md`, "recall past AI suggestions") is still open |
| — | **Second, EU-hosted model adapter** — ADR-144 §1 committed to *two* worked examples so "GDPR-friendly is possible" is demonstrated rather than claimed | ❌ not built |
| — | **Outbound send path**: campaign→send audience link, freeze / re-run-at-send, calendar scheduling, provider + from-address select, recipient cap. Real Resend delivery from a verified domain, live. | ✅ done |
| — | **Inbound engagement (Resend webhooks)**: signed webhook → clicks/opens → per-category signals; **hard bounce / complaint → auto opt-out**. Proven end-to-end. | ✅ done |
| — | **AI-layer review** — `/interview-review` over the Mode-A build, 8/8 cleared; four act/fix logged, incl. the cap's concurrency race promoted to a general contention-model question | ✅ done 2026-08-02 |
| — | **Security design** — five ADRs: [[ADR-150 — Tenancy and Access Model]] · [[ADR-151 — Authentication and Sessions]] · [[ADR-152 — Secret and Credential Handling]] · [[ADR-153 — Audit and Accountability]] · [[ADR-154 — Erasure and Retention]] | ✅ designed 2026-08-02 (proposed, reviewed) |
| — | **Security base built** — users · roles/permissions as rows · `(user × role × brand)` · passwordless code sign-in · revocable sessions · one router-level guard over the whole UI · access list with deactivation · system-mail channel | ✅ done 2026-08-02 |
| — | **Omni-channel design** — six ADRs: [[ADR-160 — Channel Model and Composition]] · [[ADR-161 — Channel Execution Shapes]] · [[ADR-162 — Channel Rendering and Artifacts]] · [[ADR-163 — Per-Channel Consent and Addressability]] · [[ADR-164 — Channel Feedback and Signals]] · [[ADR-165 — Core Scope Is Channel-Neutral Content Orchestration]] (supersedes ADR-001) | ✅ designed 2026-09-12 (accepted) |
| — | **Omni-channel build** — consent events + addressability migration · `html_*`→`artifact_*` · subject/preheader into module fields · `SignalContributionDB.channel` · delivery transfer rows · module namespacing per channel | 🟡 **four of six built, 2026-09-13→19** — ✅ consent events + addressability · ✅ subject/preheader into module fields (migrations 0011/0012, expand-then-contract, columns dropped) · ✅ `SignalContributionDB.channel` (nullable on purpose: a declared preference happened on no channel) · ✅ module namespacing per channel. **Beyond the list: push shipped as a whole second channel** — own renderer, own manifests, cardinality enforced from the manifest, consent and signals per channel, and a push send goes out as a push. **Still open:** `html_*`→`artifact_*` (ADR-162 §3 — push payloads are stored inline in columns still named `html_*`) and delivery transfer rows (paid social; `transfer` is a first-class purpose in ADR-163 §3 and appears nowhere in `backend/app/`) |
| — | Security: **enforcement flag** (mechanism covers every UI page) | ✅ **defaults ON since 2026-09-13** (gate 4). It shipped off on the reasoning that a deployment needed a way back and the sign-in code was always readable on screen — the gate-4b fix removed the on-screen code the same morning, so half that justification lapsed within hours of the other half. Break-glass is `AUTH_DEV_SHOW_CODE=true`, which puts the code in the log so an operator signs in *as themselves*, rather than a flag disabling access control for everyone |
| — | Security: **brand switcher** | ✅ done 2026-09-15 — `POST /ui/brand`, a refused switch answering identically to an accepted one, and `SWITCH_LANDINGS` so a switch from a detail page lands on that section's collection rather than a stale id |
| — | Security: **passkeys** as an additive layer · **step-up auth** for destructive actions · SSO/SCIM | ❌ not built |
| — | **Technical onboarding manual** (Obsidian module/flow map in `docs/architecture/Code/` + FastAPI Swagger + code comments) | ✅ done |
| 4 | 4A structure · 4B client cases · 4C write & publish · 4D evolving-the-package / "AI-open" | 🟡 4A ✅ decided 2026-12-12 (§5) |

**Emergent theme — Automation: design ✅ 2026-07-31, first build ✅ 2026-08-02.** The five-cluster AI-layer interview is closed and written up as **ADR-140–144** (Decision Log, three entries dated 2026-07-31). This unblocks engagement-driven audiences and send-time optimization. The "five ADRs deep and zero lines implemented" state it was in has been **fixed as intended**: Mode A shipped against a real Claude adapter, the design validated cheaply before anything expensive was built on top, and the `/interview-review` pass over it cleared 8/8.

**3D is unblocked but should NOT be started yet.** The Mode-A build produced a finding that changes it: per-recipient LLM *selection* is the wrong tool rather than merely an expensive one, and "AI" currently means two different things across ADR-080/081/082 (model-agnostic ranking) and ADR-140–144 (a language-model layer). Starting 3D before that is settled means building the expensive version by default, because that is the one the recent ADRs describe. Full cost model and reasoning in `docs/backlog.md` § Needs ADR.

**Deferred by design** — note the option now, implement in the **final MVP package** (not chased individually now): decision-content × audience resolution scope, batching / send-timing model, snapshot storage strategy, suppression-list + relaying provider opt-outs back to the CRM (the platform now opts out locally on bounce/complaint; CRM relay is the remaining piece), brand/theming (email file + simple web palette, decided), and the other Needs-ADR items in `docs/backlog.md`.

### What exists today (backend baseline)
- Backend: FastAPI modular monolith — campaigns, content, decision engine, delivery, insight, providers, recipients, rendering, snapshots, **audience, settings**.
- Decision strategies: `top_score`, `recipient_top_score` behind a registry + base class (graceful-fail + explainability contract, ADR-085/086).
- Frontend: server-side Jinja — now **full editing UI** (campaigns/variants/modules, content, decision slots, audience groups, prepare-send, settings), not just read-only views.
- Signals: event-sourced contributions with decay-on-read (ADR-132); `RecipientPreferenceDB` dropped.
- Delivery: real outbound send via the Resend adapter (one worked example); mock provider default.

---

### Phase 1 — Architecture Contracts (foundation, unblocks everything else)

These are decisions and small implementations that other phases depend on. Mostly design + light code, no big features.

**1A. Plugin contract: decision strategies**
The registry + base class already exist — good. What's missing: an enforced contract on graceful failure (strategies must return `None`, never raise — ADR-086) and explainability (strategies must return a `reason` and `score` alongside the resolved content — ADR-085). Every new `.py` strategy file drops into `decision/strategies/` and auto-registers. Document the contract clearly — this is the "BI hands you a file and it works" promise.

**1B. Plugin contract: HTML email templates** ✓
Template format decided: MJML (MIT, self-hosted, no GDPR exposure). Templates are authored in MJML by designers, compiled to HTML in the Node/React frontend layer at send/preview time. Python backend receives compiled HTML — never invokes MJML directly. Raw HTML permitted as escape hatch. Manifest format (frontmatter in file) implemented. See ADR-131.

**1C. Override-event data model**
New DB table: `OverrideEventDB` — records what was overridden, the system's original recommendation, who did it, optional reason, timestamp. Relations to `ModuleInstanceDB` (content overrides) and eventually `AudienceGroupDB` (segmentation overrides). This is the trust-building audit trail. Small, well-scoped, do it before building any editing UI so overrides are logged from day one.

---

### Phase 2 — Editing Frontends (make it demonstrable to a manager)

All views currently exist as read-only Jinja templates. Extend them into forms. Priority order:

**2A. Content management** — create/edit content records and versions. Foundational: nothing else has real data without this.

**2B. Campaign + variant builder** — create campaigns, variants, module instances, assign content or decision slots to modules. This is the core "email building" flow.

**2C. Send preparation** — create send instances, assign audience (manual for now), trigger snapshot + send. This is the end-to-end demo path.

**2D. Decision slot configuration** — pick a strategy from dropdown (auto-populated from strategy registry), set parameters, preview what it would resolve. Depends on Phase 1A.

---

### Phase 3 — Audience / Segmentation Layer (the AI story starts here)

Currently: recipients exist, events and preferences are tracked, nothing else.

**3A. Manual audience groups** — create a named group, add recipients by criteria (tag, preference, explicit list). This is the "manager wants control" surface. Needed before any send can be meaningfully targeted.

**3B. System-suggested audience** — based on existing preference/event data, the system proposes a recipient set for a given campaign/variant. Manager sees the suggestion, can override (logged via 1C). This is the first visible expression of the trust-building loop.

**3C. Signal layer (ADR-110–113)** — transform raw engagement events into typed, time-decaying signals. Prerequisite for any serious AI-based segmentation. This is the biggest architectural gap in the codebase right now, and also the most complex. Design before building.

**3D. AI-based audience selection** — uses signals (not raw events) to propose recipient sets. Depends on 3C.

---

### Phase 4 — Playbook Production (parallel track, can start anytime)

Not blocked by code — can be worked on alongside other phases.

**4A. Decide playbook structure and communication style** — who is the reader per chapter (manager, developer, BI), what does each chapter promise, how are "Ausblick" extension points presented so they read as intentional, not unfinished.

**4B. Map 2–3 real client cases to the three pillars** — which client illustrates "I can't see what the system does," which illustrates "I need devs for everything," which illustrates "standards don't fit my workflow."

**4C. Write and publish** — website and/or ebook.

**4D. How a company works with — and evolves — the package** — beyond reading the playbook, define the adopting company's *ongoing* relationship with the architecture: how they run it, extend it, and evolve it over time. Includes a guide on **connecting the package to an AI coding assistant (e.g. Claude)** so the company — or us on their behalf — can develop and adapt it going forward. Envisioned direction: configure the package **"AI-open"** (structured so an AI agent can safely read the ADRs / plugin contracts / decision log / tests-as-guardrails and extend it at the seams), rather than a closed hand-off. **Keep the model open for now** — guide-first; a managed/dev-service offering is one option, self-serve AI-assisted evolution is another, both stay on the table. This is the "what happens after we hand it over" story, and it's a strong fit with the plugin-seam + ADR discipline the architecture already has.

---

### Drift report items (address during relevant phases, not separately)

| Gap | Address in | Status |
|---|---|---|
| Override layer (ADR-040/041) | Phase 1C | ✅ done (field-edits) |
| Decision slot graceful failure (ADR-086) | Phase 1A | ✅ done |
| Signal layer (ADR-110–113 → ADR-132) | Phase 3C | ✅ done |
| Content versioning (ADR-128) | Phase 2A | ✅ done (versions + freeze) |
| Provider capabilities + bounce/complaint (ADR-101, ADR-106) | Phase 2C | 🟡 outbound adapter done; bounce/complaint (inbound) parked |
| Snapshot completeness (ADR-062) | Phase 2C | 🟡 partial — storage strategy is an open Needs-ADR |
| Merge context (ADR-005) | Phase 3 | ❌ not done (Needs-ADR) |

---

### Suggested next steps — updated 2026-12-01

The working plan to the summer-2027 pilot is [[ROADMAP-2027]]: tier A by window (December decisions; install and data rules in January–February; what real subscribers need in March–April; release and launch preparation in May–June), tier B along the way, tier C after go-live. The queue's ordinals follow it.

### Suggested next steps — updated 2026-10-03 (superseded by the list above; kept as the record of that day)

The core loop has screens (see the two 2026-10-03 entries in §5). In rough order of value:

1. **Facets.** ADR-175's main filter for content and campaigns, and the one requirement-5 filter still missing. They need their own ADRs (model, per-brand scope, governance) and probably a short design interview before code (task-207).
2. **The screens still missing:** recipient and category detail (decision slots done 2026-10-03, read-only; recipient detail waits on task-214's reverse-membership question under ADR-093). And the write surface of the campaign screen: editing modules, overrides and slots, and creating a campaign or a blank variant. **Decided 2026-10-03: the write surface goes first, ahead of item 1 and the remaining read screens.** Its final-design pass is [[Campaign Write Surface - final design pass]]. It found six write-path defects, filed as task-248 to task-253, task-248 first because it crosses a brand. It also chose autosave on blur, which makes optimistic concurrency (task-110) a precondition of the editor screens.
3. **Decisions recorded and not yet taken:** step-up or second approval before granting an integration `sends.execute`; credential expiry; an [[ADR-101 — Provider Capabilities Are Explicit]] addendum naming the click-attribution capability; the ADR-040 addendum ADR-178 owes; what a consent note may hold (task-246).
4. **Housekeeping:** re-seed the development database to get the real Demo send (this resets demo edits); correct the test docstrings that still say "shared dev database"; drop a duplicate index on `delivery_executions.provider_message_id` in the development database.
5. **The public-beta gate is the positioning statement**, not features (`docs/business/POSITIONING.md`). The product name (task-29) stays on hold until a candidate is legally cleared.

### Suggested next steps — updated 2026-10-02 (superseded by the list above; kept as the record of that day)

The backend for the SPA's core loop is complete (see the two 2026-10-02 entries in §5). In rough order of value:

1. **Build the React screens on it.** Deliveries (with "as sent"), settings, decision slots, and recipient and category detail have JSON and no screen. The campaign composition read is the variant editor's whole model.
2. **The P1 queue:** `duplicate_variant` (task-229), response models that expose less than their tables (task-208), approvals filters and pagination (task-209), a campaign-level state view (task-216). task-212 is likely already done and should be verified and closed.
3. **Decisions recorded and not yet taken:**
   - step-up or second approval before granting an integration `sends.execute`;
   - credential expiry;
   - ~~whether settings changes are audited~~ — not an open decision: [[ADR-153 — Audit and Accountability]] point 4 already made writes the floor. It was a gap, closed 2026-10-03 (task-245), access-control switch included;
   - an [[ADR-101 — Provider Capabilities Are Explicit]] addendum naming the click-attribution capability;
   - the ADR-040 addendum that ADR-178 says it owes.
4. **The public-beta gate is the positioning statement**, not features (`docs/business/POSITIONING.md`). The product name (task-29) stays on hold until a candidate is legally cleared.

### Suggested next steps — 2026-08-02 (superseded by the list above; kept as the record of that day)

The core end-to-end demo path is complete: **build campaign → editable modules (hero/CTA) → suggest/edit audience → prepare send (audience + provider + timing) → trigger or scheduled send**, with the signal layer feeding suggestions. The **automation design conversation is now also done** (ADR-140–144), so the previous #1 item is closed. Decided direction (2026-07-31):

1. ~~**Build Mode A — first AI feature.**~~ ✅ **Done 2026-08-02.** Subject/preheader suggestion against the Claude API as the first real `AIProvider`; the design validated cheaply, as intended. The seed-content prerequisite is satisfied (42 real travel records imported; campaign 5 built on them — demo campaigns 1–4 remain filler). **Two pieces deliberately not built and now tracked in the status table above:** the shared approval inbox, and the second EU-hosted adapter that ADR-144 §1 committed to. **One finding from the build changed the AI roadmap** — see `docs/backlog.md` § Needs ADR: per-recipient LLM *selection* is the wrong tool, not merely expensive, so 3D should not be started before "what does AI mean in the decision layer" is settled (ADR-081's model-agnostic *ranking* vs ADR-140–144's LLM layer).

1b. **Security chapter — design** *(chosen next, 2026-08-02)*. Promoted from "parked" because it is **the only named blocker on 4C (write & publish)**, and because user/role authentication has the widest blast radius of anything left: it touches every route, so defining the standard *before* more surface is built is cheaper than retrofitting. Scope: authentication, roles/permissions, key storage, GDPR/ISO posture. **User's starting direction (2026-08-02, not yet a decision):** passwordless email login — a code or link — reusing what is planned for the library website, on the view that it may make SSO unnecessary. To be worked through as a design interview, one question at a time, before any code.
2. **Phase 4A in parallel** — playbook structure, per-chapter reader, communication style. Unblocked by code and being started in Claude Cowork. Note **4C (write & publish) stays blocked** until every part is designed, security included.
3. **Product frontend (React/Node) — deliberately deferred** until the stage-1 base is complete. It is a whole new codebase, and sequencing it after Mode A avoids designing the manager UI around an approval surface that doesn't exist yet.

Working style (see project memory): open forks are **noted as options now and implemented in the final MVP package**, not chased one-by-one — and this stays "architecture + one worked example," not a full second ESP.

---

## 7. Open Questions

- [x] Phase 1B: MJML as template format, frontmatter in file, compiled in frontend layer (ADR-131)
- [x] Phase 3C: signal layer design — **settled 2026-07-15 in [[ADR-132 — Signal Layer Implementation Event-Sourced Contributions with Decay-on-Read]]**: event-sourced contribution log, decay-on-read (exponential half-life), operational signals computed locally over a bounded window, historical retention + AI training offloaded to the adopter's DWH; clicks primary / opens noise (post-MPP) / unsubscribe negative / conversions a pluggable extension point; manual preferences are heavy, long-half-life contributions with no permanent floor (behavior wins over stale stated interest). Enables the category archive-vs-decay lifecycle (archived category stops adding contributions, influence decays naturally). Implementation follows.
- [x] Phase 4A: playbook structure and communication style decisions — **decided 2026-12-12** (§5)
- [ ] Which 2–3 real client cases map best to the three pillars?
