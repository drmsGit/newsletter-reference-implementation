---
type: adr
status: accepted
topic:
  - architecture
  - channels
  - consent
  - privacy
  - data-model
created: 2026-09-01
modified: 2027-01-01
source:
  - "Omni-Channel design interview (interview-prep, closed 2026-09-01), Cluster 4 / Q16–Q20"
depends_on:
  - "[[ADR-004 — Privacy Operations as a First-Class Architectural Concern]]"
  - "[[ADR-120 — CRM as Customer Source of Truth]]"
  - "[[ADR-121 — Minimal Recipient Model]]"
  - "[[ADR-122 — Minimal Consent Model Required]]"
  - "[[ADR-154 — Erasure and Retention]]"
  - "[[ADR-160 — Channel Model and Composition]]"
  - "[[ADR-161 — Channel Execution Shapes]]"
---

## Status
Accepted

## Context

Consent is a single column today and `email` is the only address a recipient has. [[ADR-121 — Minimal Recipient Model]] lists one email and one consent status as minimum fields; [[ADR-122 — Minimal Consent Model Required]] distinguishes marketing from transactional communication and nothing else. Both assume one address and one consent state, which is exactly what a second channel breaks.

Consent for a delegated channel is also sharper than for email. Uploading a customer list to an ad platform is a **transfer to a third party**, and German supervisory authorities have taken a restrictive line on precisely this — the Bavarian authority's Facebook Custom Audiences decision being the usual reference. The current status of that line is a question for an adopter's counsel and is not settled from our side. The architectural obligation is the one [[ADR-144 — AI Data and Model Governance]] already states: we do not make the legal determination, we make the model granular enough that the adopter can encode whatever their counsel says.

There is a timing argument as well. The open P0 defect — a recipient can be mailed after opting out when the audience was frozen — lives in the same send-time gate that per-channel consent restructures. Designing this before fixing it means fixing it once, in the right shape.

## Decision

**1. Consent is append-only events, latest-wins per `(recipient, channel, purpose)`.**
Columns were never viable: five channels × three purposes is fifteen of them, none extensible without a migration, and a column cannot carry the **source** and **timestamp** that make consent provable. Events rather than mutable current state, for reasons already settled elsewhere: [[ADR-154 — Erasure and Retention]] requires consent proof to survive an erasure, and a mutable status overwrites exactly the history needed to defend a UWG §7 complaint; and the signal layer already made this choice, dropping the mutable `RecipientPreferenceDB` running total in favour of append-only contributions computed on read ([[ADR-132 — Signal Layer Implementation Event-Sourced Contributions with Decay-on-Read]]). Consent is cheaper than signals — no decay, just latest-row-wins on an indexed query.

This removes an obligation rather than adding one: **the readable current state lives in the CRM anyway**, which is where customer service looks, so this platform does not need to be the human-facing consent store. For our purposes, latest is enough. Consistent with [[ADR-120 — CRM as Customer Source of Truth]] and [[ADR-126 — Maintain Local Recipient Projection]] — the CRM owns the readable truth, we hold the operational event log.

This **replaces `RecipientDB.consent_status`**, the single column the consent gate is built on in `resolve_audience` and `execute_decision_slot`. That schema change was already logged as a known cost when consent split by *purpose* in the security chapter; adding the channel dimension now means it lands once.

**2. Addressability is one table — rows plus a JSON `value` — holding every contact point a recipient has, whatever its type.**
Three things force it off `RecipientDB`. **Cardinality**: one email, but many push tokens — phone, tablet, a reinstalled app. **Lifecycle**: tokens expire and APNs reports dead ones, so a status you can mark invalid beats a value you overwrite. **Structure**: a postal address is street / postcode / city / country, not a string. A JSON `value` matches the idiom already used by `ContentRecordDB.content`, `module_data` and `app_config.value`.

**Hashed identifiers are not stored.** `SHA256(normalised email)` is computed when the audience is assembled. Storing it adds nothing already held and creates a second copy of the person to find at erasure time. It is a derivation step inside the delegated adapter, not addressability.

**3. Transfer to an ad platform is a consent *purpose*.**
`(recipient, paid_social, transfer)` sits alongside `(recipient, paid_social, marketing)` as an independent grant in the point 1 grid — no new machinery.

Folding transfer into the channel was the tempting simplification, since paid social is impossible without the upload, and it **breaks on an ordinary case: suppression uploads.** Companies routinely push a customer list to Meta in order to *exclude* those people from acquisition ads — a transfer with no marketing to them at all, arguably in their interest. If transfer were implied by channel consent, that case could not be expressed without claiming a marketing consent nobody gave. A **separate consent type** was rejected because it means a second consent mechanism beside point 1, with its own storage and its own gate — the kind that later gets checked in one place and forgotten in the other. **Out of scope** was rejected because the platform is the thing *performing* the transfer; shipping the capability while disowning permission for it leaves an adopter with no way to comply.

**4. Consent events and the CRM sync log stay two separate tables, because they record different kinds of fact.**
**Consent events** record what the *person* permitted, whatever the source — CRM sync, a signup form, an unsubscribe click, an import. **The sync log** records what happened in a *conversation with the CRM*: it ran, it failed, it found drift. Merging them would put failed sync attempts into somebody's consent history, and a sync that errored is not a consent change. A sync that does change something writes to **both** — an event with `source = crm`, and a sync-log entry saying the run applied N changes. The `source` field from point 1 links them without a second mechanism. Mapping lives in the **sync adapter, per deployment**, because every CRM differs — the same posture as the provider layer, and the same reasoning the inbound-adapter backlog item already uses in preferring "simple to adjust to your provider" over "one contract that auto-fits everything".

**5. The platform states the per-channel consent requirement; it does not infer around a CRM that cannot express it.**
A company that wants several channels **must capture consent per channel**, and will adjust its CRM to match — we already expect companies to prepare data in their own systems. So the platform builds no inference and no elaborate mapping to compensate. This settles a whole class of future questions of the form "should we infer X because their system lacks it?" — no. Consistent with [[ADR-120 — CRM as Customer Source of Truth]] and [[ADR-104 — Audience Ownership Stays Outside Provider]].

The consequence is stated rather than hidden: a single-flag CRM maps to `(email, marketing)` and reasonably to other addressed channels, but says nothing about uploading someone to an ad platform. **That grant is absent until captured, never inferred**, and the UI shows it missing rather than assumed — safe by construction, and the adopter goes and gets the consent. Drift grows with it: `GET /recipients/consent/drift` compares one status today, and becomes drift per `(channel, purpose)` — in sync on email marketing, adrift on social transfer.

**6. The send-time gate is per `(channel, purpose)`, and the cross-channel campaign question dissolves.**
A *variant* is planned and sent, not a campaign ([[ADR-160 — Channel Model and Composition]]), so there is no moment at which a campaign "spans channels" at send time. Each variant resolves its own audience against its own channel's consent, and the push audience simply comes out smaller. That is not a condition to handle — it is the answer.

**7. The gate is an ordered stack, run immediately before handing to the provider — and at audience assembly instead for delegated channels, which have no per-recipient send moment.**

1. **Addressability** — a valid, non-expired address for this channel.
2. **Consent** — a grant for this `(channel, purpose)`.
3. **Suppression** — hard bounce, complaint, manual blocklist.
4. **Frequency** — post-POC; the concept is documented in the playbook ([[ADR-161 — Channel Execution Shapes]]).

**8. The stack must record WHY each recipient was excluded, not merely exclude them.**
That is the real lesson of the open P0: the consent guard *did* fire, and a bare `except ValueError` threw the reason away, so a compliance defect read as a rendering behaviour. A stack that silently drops people reproduces that failure one layer up. Typed exceptions plus a recorded exclusion reason make "why didn't Anna get this?" answerable — which [[ADR-085 — Decision Resolution Should Be Optionally Explainable]] already promises for decisions and [[ADR-153 — Audit and Accountability]] is the home for. **This is the shape the P0 fix should be built in**, which was the reason for settling this cluster before fixing it.

**9. The order of the stack is a performance decision, not a correctness one, and it must be written down as such.**
All four stages are ANDed, so order never changes the outcome — only how many rows reach the later, more expensive stages, and frequency needs history. The intuition that consent-first reduces processed records is **right for email and probably wrong for push**: for email everyone has an address and some opted out, so consent is the selective filter; for push few people have a live token at all while most who installed granted permission, so addressability is. **Most-selective-first is channel-dependent** — do not hardcode one order as universal. It belongs in the performance-notes document with a trigger threshold.

**10. Each stage is expressed as a set operation, not a per-recipient loop.**
The set excluded by a stage is `input − output`, recordable in bulk, so per-stage attribution from point 8 survives without the N+1 pattern the send path is already flagged for (code review P2-04), and the query planner handles ordering within a stage.

**11. Address-pick, for pick-one channels, is an optional primary flag with most-recently-verified as fallback — never a required choice.**
This is a mechanism question, not a business one: unlike the frequency-capping numbers or channel weights elsewhere in this cluster, there is no company-tunable quantity here, just a data-model shape, so it is settled here rather than deferred to `docs/business/decisions/`. Point 2 already allows multiple addressability rows per `(recipient, channel)`; this adds one optional `is_primary` boolean on that table. **Fan-out channels (push) ignore it entirely** — every valid token still gets one, as point 2 already establishes. **Pick-one channels (letter, SMS, email in the rare multi-address case)** use the flagged row if one exists; if none is flagged, the most-recently-verified row wins, so the platform never blocks on an unmade choice. A manager or CRM sync can set the flag when it matters and otherwise never has to think about it — flexible by default, pinnable when needed.

## Consequences

### Positive
- Consent is provable, not merely current: source and timestamp survive, and proof survives an erasure in the minimised form [[ADR-154 — Erasure and Retention]] retains.
- New channels and new purposes cost a row, not a migration.
- Suppression uploads — a transfer with no marketing — are expressible, which folding transfer into channel consent would have made impossible without claiming a consent nobody gave.
- A recipient can hold many push tokens and a structured postal address without `RecipientDB` growing a column per channel.
- Nothing about a person's permissions is ever inferred. A missing grant shows as missing.
- One consent mechanism, one gate. There is no second consent path to check in one place and forget in the other.
- The exclusion stack turns "why didn't this person get it?" into a recorded answer, which is the property the open P0 defect proved was absent.
- Expressing stages as set operations gives per-stage attribution *and* avoids the N+1 already flagged on the send path.
- Address-pick never blocks: a channel with several addresses always resolves to exactly one for pick-one channels, flagged or not.

### Negative
- **`RecipientDB.consent_status` goes away**, and with it the single-column gate in `resolve_audience` and `execute_decision_slot`. This is a schema migration touching the most safety-critical path in the system.
- Reading "is this person consented" becomes a query over an event log rather than a column read, and is only tolerable because the human-readable current state is the CRM's job, not ours.
- Two tables now describe consent-adjacent history — events and the sync log — and someone will eventually ask why. The answer has to be documented, not assumed obvious.
- An adopter whose CRM cannot express per-channel consent is told to change their CRM. Some will read that as a missing feature; it is a deliberate refusal to invent permissions.
- An unflagged, stale-but-preferred address can lose to a newer address nobody actually prefers, since the fallback is recency, not judgment.
- The stack's ordering is left channel-dependent and unhardcoded, which is correct but means there is no single answer to "what order does it run in".
- Addressability rows are identity data and sit in a table of their own, which makes them easy to overlook at erasure time — the same trap that made signals easy to miss.

## Notes

- **Resolved 2026-09-12:** which address to use when a recipient has several rows for one channel — via the optional `is_primary` flag in Decision point 11. The semantics still differ per channel — **push fans out** to every valid token, so all of the person's devices buzz, while **letter, SMS and email pick one** — which makes *fan-out vs pick-one* a **second channel-level fact**, alongside module cardinality from [[ADR-160 — Channel Model and Composition]]; both are "how many". It barely bites today — email has one address in practice and push fans out — and only becomes real with letter or multi-email, which is a further reason to keep letter out of the POC.
- **Erasure reaches the addressability rows.** They are identity data, so they go with the identity under [[ADR-154 — Erasure and Retention]], not with the id-keyed activity that survives.
- **Amendments other records need, not made here.** [[ADR-121 — Minimal Recipient Model]] lists `email` and `consent status` among minimum recipient fields; the model stays minimal but both move out of it, so the record says otherwise on its face and needs a dated addendum. [[ADR-122 — Minimal Consent Model Required]] distinguishes only marketing from transactional and needs the `(channel, purpose)` grid — an amendment, not a superseding decision, and it composes with the consent purpose-split already recorded as a proposed amendment in [[ADR-150 — Tenancy and Access Model]]'s notes.
- Whether a German supervisory authority accepts a given lawful basis for Custom Audiences is an adopter's counsel's question. Ours is only whether the answer is **expressible**.

## Addendum 2026-09-12 — four questions the implementation surfaced

A code-surface mapping done before implementing this record found four questions it did not settle. All four are decided below. Nothing here changes the Decision section above.

The mapping also found that the consent surface is wider than this record assumed. `RecipientDB.consent_status` is not written only by the CRM sync and the unsubscribe path: `backend/app/providers/service.py:186-207` is a fourth write path — an inbound bounce or complaint webhook calling `suppress_recipient` — and a grep for `consent_status` does not reveal it, because the write happens one call down. Any migration off that column has to account for it, and the decisions below assume it.

**1. Channel and purpose are denormalised onto `DeliveryExecutionDB`, written at plan time.**
An inbound bounce or complaint has to write a consent event keyed `(recipient, channel, purpose)` under point 1, and the webhook path carries neither dimension — it has a provider message id, which resolves to a `DeliveryExecutionDB` row and stops there. Channel is recoverable from there: execution → send instance → snapshot → variant, and the variant knows its channel. But that is a four-join chain on every inbound event, and it is exactly the shape [[ADR-164 — Channel Feedback and Signals]] point 9 already rejected for `SignalContributionDB` — joins on every read, a nullable link, and pruning on a different schedule that retroactively erases the channel from rows whose channel was perfectly knowable when they were written. Same precedent, applied a second time. Both dimensions are therefore written onto the execution row at plan time, where the variant that produced it is already in hand and channel and purpose cost nothing to record. The cost is the ordinary one and is accepted: a denormalised column can in principle disagree with its source.

**2. `ConsentSyncLogDB` becomes a purely operational per-run record and drops its consent values.**
It holds `crm_consent_status` and `platform_status_before` today — both single-valued, both channel-less — and it holds them only because consent is one mutable column with no history to diff against. Once consent is an append-only event log carrying `source` (point 1), the CRM's assertion **is** an event, with `source = crm`. Keeping it in the sync log as well would record the same fact twice in two shapes, free to disagree, and the channel-less copy is the one that would quietly win the argument. The log therefore keeps what it is actually about: that a sync ran, whether it failed, how many changes it applied, when. That is what point 4 already says it is — "a sync-log entry saying the run applied N changes" — so this is the table catching up to the decision rather than a new decision about the table. Drift is computed from the event log instead: the latest event per `(channel, purpose)` against the latest `source = crm` event for that same cell, which is also the only form in which drift can be per-channel at all.

**3. Address deduplication folds into stage 1 of the point 7 exclusion stack, and the drop is recorded.**
Two recipient rows can share one address: `RecipientDB.email` has no unique constraint, and `backend/app/audience/service.py:171-182` dedupes by email at resolution time today with a silent `continue`. This is the inverse of the case point 11 settled — several addresses per recipient there, several recipients per address here. A uniqueness constraint was rejected because two recipients legitimately sharing an address is a real case rather than a bad import — shared team inboxes, `info@`, a household — and forbidding it would reject CRM data the platform accepts today. Deduplication by **resolved address** therefore becomes part of the **addressability** stage, which is where it belongs: it is a fact about the address, not about the person's permission. The dropped duplicate carries a recorded exclusion reason under point 8 instead of disappearing into a `continue`. **Rider:** the audience preview must run the same addressability stage, or a displayed count over-reports what will actually send — a smaller version of the same failure point 8 exists to prevent.

**4. Drift is directional.**
`suppress_recipient` currently, and deliberately, writes no sync-log row, so that a provider suppression the CRM does not know about surfaces as drift instead of being masked. The trick works, and it exists only because there is one column and no history. Under an append-only event log it is unnecessary, and it is deleted: a provider suppression is simply an event with `source = provider`, and it shows as drift against the latest `source = crm` event for that cell with no special-casing and no deliberate omission that a later reader has to reconstruct from a code comment. What is gained in exchange is **direction**, derivable from `source` and timestamp with no extra field: **platform-ahead** — a provider suppression the CRM has not received, which should be relayed outward — against **CRM-ahead** — an assertion that never landed here, which should be pulled in. A plain boolean comparison makes the two look identical, and they mean opposite things operationally: one is an obligation flowing out, the other a sync failure flowing in. This is what the CRM opt-out relay already recorded in `docs/playbook-strategy.md` §5 (2026-07-11, item 5) needs in order to know which way to move. A `needs_relay` flag on the event was rejected as mutable state on an append-only log — the pattern point 1 moved away from — and as a cached answer to a question that is already derivable, free to go stale against the rows it summarises.

Each of the four carries a cost worth stating plainly. A denormalised channel can disagree with the variant it was copied from. The sync log stops answering "what did the CRM assert", and that question moves to a second table someone has to know to look in. Deduplication makes the preview do work it does not do today, which is the price of it no longer lying. And drift direction is computed rather than stored, so it is exactly as trustworthy as the timestamps on the events it reads.

## Addendum 2026-09-15 — consent carries a brand

[[ADR-150 — Tenancy and Access Model]] was accepted 2026-09-14 with multi-brand as the **ordinary** case, and its brand columns were built the next day in `backend/scripts/migrate_0007_brand_scoping.sql`: `content_records`, `campaigns`, `audience_groups` and `send_instances` each carry a NOT NULL `brand_id`. **Consent deliberately did not** — that script says so in its own header, naming brand on the consent grid as Phase 2 work that needs an addendum to this record first, "because it changes a compliance path". This is that addendum. Nothing here changes the Decision section above; it widens the cell point 1 defines.

**The gap, verified rather than assumed.** `ConsentEventDB` (`backend/app/recipients/db_models.py:33-73`) is keyed `(recipient_id, channel, purpose)`, with `ix_consent_events_cell_latest` over `(recipient_id, channel, purpose, created_at)` — the index shaped for the latest-row-per-cell read. No brand is in the cell, and none is in any gate that reads it: `is_consenting_filter()` at `backend/app/audience/service.py:181` (the criteria gate) and `:439` (the consent floor in `resolve_audience`), the send-time consent stage at `backend/app/delivery/exclusion.py:137`, and the per-recipient refusal `require_consent` at `backend/app/decision/service.py:40`. Every one of them takes a channel and a purpose and nothing else. So the consequence is exact and it is live today: **a campaign scoped to brand B still reaches every consenting recipient**, because the authoring side is scoped and the send side is not. The code already admits it — `list_groups` (`backend/app/audience/service.py:23-29`) notes that groups "resolve to the same people whichever brand asks … consent does not carry one yet".

**1. The consent cell gains a brand: `(recipient, brand, channel, purpose)`.** Latest row wins within that cell, unchanged in shape. This is a wider key, not a second mechanism: append-only events, `source`, provability and fail-closed absence all hold exactly as point 1 states them.

**Consent to brand A says nothing about brand B.** That follows from the split rather than being an extra rule, and it is written down because the consequence is sharp: **a newly created brand starts with zero reachable recipients** until consent is captured for it. That is correct — it is the point — and the alternative is brand B's first campaign landing on people who agreed to hear from brand A. It will still surprise whoever creates their second brand and finds the audience empty, so it belongs on the record rather than in the discovery.

**2. An opt-out defaults to the brand that sent the mail.** The unsubscribe page additionally offers stopping everything from the company, and **whether that option appears is a company setting** — a one-brand deployment offering a choice between "this brand" and "all brands" is nonsense at best and alarming at worst, implying sibling brands the reader has never heard of.

Both sides were weighed, and both are real. Scoping the opt-out follows from scoping the consent, and a person genuinely subscribed to two brands should not lose both by leaving one. Against that: a person who meant *stop emailing me* must not keep hearing from the same company under another name. That is how complaints and spam reports start — and a complaint is precisely what this record's evidence trail exists to answer. The default covers the first case, the offered option covers the second, and the setting keeps the question from being asked where it has no meaning.

This governs a surface that does not exist yet — there is no unsubscribe page in the codebase (checked 2026-09-15). The only path that writes an opt-out today is the provider webhook (`backend/app/providers/service.py:186-218`), which already scopes it to the execution's `channel` and `purpose`. Brand derives the same way, from data already in hand: execution → send instance, and `send_instances.brand_id` has been NOT NULL since `migrate_0007`.

**3. The CRM carries the brand, and an assertion that names none is refused.** `sync_consent_from_crm` (`backend/app/recipients/service.py:252-261`) already takes `channel` and `purpose` as keyword arguments; brand joins them, **read from the CRM's own assertion** rather than configured per connection. [[ADR-120 — CRM as Customer Source of Truth]] makes the CRM the single source of truth for what a person permitted; which brand they subscribed to is the same kind of fact, not an exception to it.

**An assertion naming no brand is REFUSED, not defaulted to any brand.** Two precedents converge. This record's gates are fail-closed throughout — no event is no consent, and the SQL filter inherits that because `NULL = 'opted_in'` is never true (`backend/app/recipients/consent.py:203-237`). And `backend/scripts/migrate_0001a_consent_expand.sql:112-113` chose `source='migration'` over `source='crm'` for its backfill "because asserting the CRM said this would be inventing evidence". Landing a brandless flag on the default brand is that same invention, committed on the record that answers a UWG §7 complaint: it manufactures a grant for a brand nobody named. It costs nothing to refuse today — `consent_sync_logs` holds **0 rows** (dev database, 2026-09-15), so there is no integration to break. A fail-closed choice that is free now and expensive later is worth making now.

The refusal lands on a surface that is currently narrower than the function behind it: `ConsentSyncRequest` (`backend/app/recipients/models.py:39-44`) carries `consent_status`, `source` and `note` — not channel, not purpose, and so not brand. That payload has to grow all three before it can be refused for lacking one.

The refusal stands because [[ADR-120 — CRM as Customer Source of Truth]] makes the CRM the source of truth for what a person permitted, and a company that has brands has the brand on hand to send. **A single-brand company is not blocked by it** — its CRM has no brand field to send precisely because there is only one brand, so it hardcodes the brand in the API call: one constant in an integration it is writing anyway. That removes the only real objection to failing closed here, because the refusal is then not a burden placed on the smallest adopters — for them the compliance property costs a literal.

**4. The 41 existing `consent_events` rows belong to the default brand.** All 41 are `(email, marketing)` with `source='migration'`, written 2026-07-25 to 2026-07-27, and the default brand is the only brand that existed until 2026-09-15. This is *not* the invention point 3 refuses: there was exactly one brand, so that is the only value those rows could ever have had — the same distinction `migrate_0007` drew for its own backfill, between a guess standing in for unknowable history and the only available answer. One difference matters and is recorded here rather than left to be hit: `migrate_0007` established that precondition by counting brands and refusing above one, and **a second brand now exists** (created 2026-09-15). Whatever assigns a brand to these rows therefore has to assert something about *the rows* — that each predates every brand but the default — not about how many brands the database currently holds. What must be true is stated; the sequencing is not designed here.

**Blocked on this work: the category graph's brand filter.** [[ADR-150 — Tenancy and Access Model]]'s second 2026-09-15 addendum defines a brand's audience as everyone who has consented to that brand, which is inexpressible until this change exists; that record notes the dependency from its side, and this is the other end of it.

**The costs, stated plainly.** This requires the adopter's CRM to model brands the way this platform does — the kind of assumption about somebody else's system that [[ADR-126 — Maintain Local Recipient Projection]]'s local projection exists to avoid, and a widening of what Decision point 5 already demands of a single-flag CRM: not one grid now, but one per brand. It was chosen anyway, because the alternative silently manufactures consent, and there is no third option that is both quiet and honest. The rest follows from the wider key. Every read path gains a dimension it must be *passed* rather than default, since a defaulted brand inside a gate is exactly the fail-open this addendum refuses at the CRM boundary. Every write path has to name one — the `source="import"` event in `create_recipient`, the CRM sync, the provider suppression. And a person who hears from three brands now carries three cells per `(channel, purpose)` instead of one, which is the ordinary price of the grid and the same price the channel dimension already charges.

## Addendum 2026-09-29 — the 2026-09-12 addendum's point 3 is implemented, seventeen days late and after it caused a leak

**Point 3 of the 2026-09-12 addendum said address deduplication belongs in
stage 1 of the point 7 exclusion stack. It stayed in
`audience.service.find_by_criteria` until today**, and the helper that did it
carried a docstring citing the very placement it was not honouring. That gap
was not cosmetic: it is what the exclusion stack existed to make impossible.

**What the wrong placement cost.** A rule block's criteria resolved through
that helper, which dropped any recipient with no usable address. For an
**exclude** block that is backwards — dropping somebody from an exclusion puts
them back in the audience — so an unaddressable recipient could be pinned into
a group and no exclude block could remove them. And because the helper resolved
**email** addresses whatever channel was asked about, the failure had a second
face: a push-only recipient could not be matched by an *include* block either,
so rule-based push audiences resolved to nobody and said nothing. Both were
verified against the development database before the fix, and the first is a
direct hole in [[ADR-176 — A Negative Decision Outranks a Positive One]] point
1, which had shipped the day before on the assumption that an exclusion reaches
everybody its criteria match.

**What changed.** `find_by_criteria` takes a **required** `channel`, gates
consent on it, and no longer filters by addressability or deduplicates.
Deduplication is now part of stage 1, beside the addressability check that was
already there and already per channel — and the dropped duplicate carries a
recorded exclusion reason naming the recipient that covered the address, which
is the point 8 property the old site could not provide. Earliest id wins,
deterministically.

**The rider is honoured on the screen rather than in the resolver.** Point 3
required that *"the audience preview must run the same addressability stage, or
a displayed count over-reports what will actually send"*. That is now literally
true: the group-detail page runs `run_exclusion_stack` over the resolved set
and reports reachable and unreachable as two numbers. Running the real stack is
the stricter reading of the rider than the resolver's own copy ever was — a
second implementation of an addressability rule is a thing that drifts, and
this one had drifted for seventeen days without a single failing test.

**The cost, stated because it is real.** A resolved audience now counts people
the send will drop, and `prepare_send_from_audience` materialises an execution
for each of them before stage 1 excludes it. That is the honest split —
membership answers who the manager meant, the stack answers who can be reached
— and it buys the recorded reason. It also means the recipient cap is checked
against the planned set rather than the reachable one, which is the
conservative direction for a guardrail.

**A note for whoever reads the tests.** `test_consent_gates.py`'s header had
predicted this move in writing — *"the assertion must hold before and after;
only its implementation site moves"* — and the assertion did survive
unchanged. The prediction was right and nothing acted on it for seventeen days,
which is the same failure mode as an accepted ADR nobody tracked.

## Addendum 2026-10-06 — people who have not agreed may be counted, never listed

Audience resolution keeps its consent gate. A rule block matches only people who agreed to the channel (`find_by_criteria` in `backend/app/audience/service.py`). The reason is the one that function's own comment gives: people who have not agreed stay out of the processing scope entirely, so no decisioning, no rendering and no AI spend runs over their data. This addendum records the one exception the user decided on 2026-10-06 (task-213), and how narrow it is.

**The exception is a count.** A manager needs to see how an audience's number was arrived at: the arithmetic asked for in the Manager Workflow interview, Q4.3. To show it, each include block's criteria run once more with the gate reversed, counting the people who match but have not agreed to the channel. **The count is the only thing that leaves that query.** Those people are never listed, returned, sampled, decisioned or rendered. This is `find_by_criteria(..., not_agreed=True)`. Its only caller is `audience_arithmetic`, through `_resolve(with_arithmetic=True)`, which keeps the length and drops the rows. "Not agreed" means no event on this channel, pending, or opted out. That is the same fail-closed reading as the gate it reverses.

**Only among people this brand has a consent record with**, on any channel and for any purpose. A recipient is not owned by a brand ([[ADR-150 — Tenancy and Access Model]]), so without that condition the count would include another brand's contacts. Brand isolation applies to numbers as well as to people.

**Per channel**, like every audience number ([[ADR-176 — A Negative Decision Outranks a Positive One]] point 5).

**The cost, stated because it is real.** Counting is itself a read of the records of people who have not agreed, and, where a rule uses a preference category, of their behavioural signals. It is accepted because nothing about any individual leaves the count, and the number is what shows a manager how much consent shrinks an audience.

Nothing here changes the Decision section above.

## Addendum 2026-10-11 — stage 3 has its first rule (ADR-195)

**Point 7 named stage 3 of the exclusion stack, suppression, as "hard bounce, complaint, manual blocklist". It held no rule until now.** [[ADR-195 — A Transactional Send Skips the Opt-In Check, Never Provider Suppression]] point 2 gives it its first. The user decided it on 2026-10-11, in queue task-355's final-design pass. Nothing here changes the Decision section above.

**The rule.** Anyone the provider suppressed for a brand and channel, on any purpose, is excluded from every send, marketing and transactional. A provider suppression is a hard bounce or a spam complaint, recorded as a provider-sourced opt-out event. The audience floor applies the same rule.

**No suppression store of its own.** The stage reads the provider-sourced consent events that already exist: the `source = provider` events of the 2026-09-12 addendum's point 4. It keeps that reading until queue task-135 decides a suppression store. Then the reading is replaced, not extended.

**A transactional send skips stage 2.** It asks for no opt-in grant. It records purpose `transactional` on its executions, where the 2026-09-12 addendum's point 1 put the purpose. Stages 1 and 3 still apply to it.

**Stage order still changes only the recorded reason** (point 9). Who is excluded is the same in any order. A marketing bounce on the marketing cell is also a missing grant, so it is still recorded under consent.

## Addendum 2026-12-25 — the consent note is a reason code, and drift has one direction

Decided by the user on 2026-12-25, when the open decision tasks were gone through one by one. The queue tasks were task-246 and task-314.

**1. The note on a consent event becomes a short reason code.** The CRM sync sends a code from a fixed list and no free text. The list is the one in [[ADR-208 — A Pause Is an Event on the Person, With a Reason Code]].

- **Why.** Today that field takes any text of any length, personal details included, and nothing would clear it. A code can be kept in the minimised consent proof ([[ADR-154 — Erasure and Retention]] point 6) without carrying anything personal.
- **Provisional.** The user's position of 2026-12-13 applies: this is listed for legal review before real people's data is used.
- **The push wording needs a place of its own first.** [[ADR-205 — Web Push Is the First Push Provider, Taken In Server to Server and Expired Per Address]] requires keeping the version of the wording a visitor accepted, and the code stores it only in this note (`backend/app/recipients/push.py`). It is part of the proof of consent and must not be lost when the note is restricted.
- **Left to the final-design pass:** what happens to notes already stored, and to the internal notes that `create_recipient` and the seed write.

**2. `crm_ahead` is removed.** Point 4 of the 2026-09-12 addendum gave drift two directions. The second cannot occur: a CRM assertion is itself an event and the newest event wins, so whatever disagrees with it is newer. Drift then only means that the platform is ahead and the CRM has not been told.

- **What the second direction meant to catch** still shows elsewhere: a sync that failed is a failed row in the consent sync log.
- **The API changes,** so the generated client has to be regenerated.
- **Left to the final-design pass:** whether the direction field goes too, now that it has one value.

Nothing in the Decision section changes. Point 4 of the 2026-09-12 addendum is narrowed as described. Nothing is built.

## Addendum 2026-12-26 — the gate runs per portion, right before the hand-over

Decided by the user on 2026-12-26 (task-127), with [[ADR-213 — Large Sends Run in Portions Through a Worker]] point 4. **Nothing of this is built yet.**

**The gap.** Point 7 says the gate runs immediately before handing to the provider. The code runs it once, for the whole audience, before the send loop starts (`_deliver_claimed` in `backend/app/delivery/service.py`). In a send that takes an hour, someone who opts out after the start is still mailed.

**1. The gate runs for each portion, right before that portion is prepared and handed over.** An opt-out counts for every portion not yet checked. The time between a portion's check and its hand-over remains.

**2. Finding duplicates by address must still work across portions.** The 2026-09-12 addendum's point 3 put this into stage 1, and it works today because the gate sees the whole audience at once. Two people with the same address can now be in different portions, and only one of them may get the mail. This also holds when a stopped send is continued: an address already sent to is not sent to again. How it is done is left to the final-design pass.

**3. The rest of the stack is unchanged.** The stages, the recorded reasons (point 8) and the set operations (point 10) apply to a portion as they did to the whole audience.

Nothing in the Decision section changes. This makes the code do what point 7 says.

## Addendum 2026-12-27 — the reason code and the push wording are built (task-246)

Point 1 of the 2026-12-25 addendum is built. The user decided point 1 below on 2026-12-27 and approved the rest with it. The rest is the final-design pass that addendum left open. The list of codes is in `backend/app/recipients/reasons.py`, and pauses will use the same list later (task-437).

**1. An unknown reason never stops an opt-out.** The CRM sync stores it as `other`, keeps the text nowhere, and names `reason` in the answer's `ignored_fields`, as task-446 does for other unusable fields. Refusing the request was not chosen, because the person would stay opted in until somebody corrects the code.

**2. Only an opt-out has a reason.** An opt-in sent with one is saved without it, and the answer names it. The Notes of [[ADR-208 — A Pause Is an Event on the Person, With a Reason Code]] left open which code a consent grant carries. For consent events the answer is none.

**3. The platform sets its own codes.** An unsubscribe link writes `unsubscribed`. Provider feedback writes `bounced` or `complained`. A provider event the list does not know becomes `other` and still opts the person out.

**4. The accepted push wording has two fields of its own on the consent event.** `wording` is the website's name for the version, and `wording_accepted_at` is when the visitor accepted it ([[ADR-205 — Web Push Is the First Push Provider, Taken In Server to Server and Expired Per Address]] point 7).

**5. A second copy of the free text is gone too.** The CRM sync also wrote the note into `consent_sync_logs`, and the API returned it. The 2026-12-25 addendum did not mention this. The field is removed from the table and from the API.

**6. Notes already stored are converted or deleted for good.** Migration 0058 carries over the push wording and its time, turns provider notes into codes, and gives opt-outs from an unsubscribe link `unsubscribed`. It deletes every other text. `create_recipient`, the seed and the demo no longer write internal texts.

**7. Still open.**

- **Legal review** of the list before real people's data is used, as before.
- **`source` in the CRM sync is free text.** A caller could send `provider`, which is read as a provider suppression ([[ADR-195 — A Transactional Send Skips the Opt-In Check, Never Provider Suppression]]). This is recorded on task-246 and not solved here.
- **Removing `crm_ahead`** (point 2 of the 2026-12-25 addendum) belongs to task-314 or its follow-up, not to this work.

Nothing in the Decision section changes.

## Addendum 2026-12-27 (second) — the CRM names only a source it can speak for (task-454)

Decided by the user on 2026-12-27. This closes the `source` item in point 7 of the addendum above. The list is `CRM_SOURCES` in `backend/app/recipients/reasons.py`.

**1. The CRM consent sync accepts four sources: `crm`, `form`, `import` and `manual`.** Anything else is stored as `crm`, and the answer names `source` in `ignored_fields`. The consent always counts, the same rule as for an unknown reason. The sync log stores the same value.

**2. Why: the platform reads some sources.** `provider` means a bounce or a complaint. It stops transactional mail too and cannot be overridden ([[ADR-195 — A Transactional Send Skips the Opt-In Check, Never Provider Suppression]] point 2). `unsubscribe` and `web_push` name the platform's own routes. `source` was free text, and a name over 100 characters made the request fail, and the opt-out with it.

**3. A system that sends its own name now shows as `crm`.** Its last word is therefore the baseline for drift, which it was not before.

Nothing in the Decision section changes.

## Addendum 2026-12-27 (third) — drift has one meaning, and the CRM's word is any source it may name (task-314)

Approved by the user on 2026-12-27. This builds point 2 of the 2026-12-25 addendum. The code is `page_consent_drift` in `backend/app/recipients/service.py`, behind `GET /recipients/consent/drift`.

**1. `crm_ahead` is gone, and the `direction` field with it.** A field with one possible value says nothing. Every entry means the same: the CRM has not been told what happened here.

**2. The CRM's last word is its newest event under any source it may name:** `crm`, `form`, `import` or `manual` (`CRM_SOURCES`). This refines point 2 of the 2026-09-12 addendum, where only `crm` counted. An opt-out the CRM itself had sent as `form` was listed as unknown to it, and a CRM that only sent `form` was never compared. `import` is also what creating or updating a recipient through `POST /recipients` writes, which is the CRM's contact sync.

**3. A route of the platform's own must never store one of these four names.** Its events would count as the CRM's word, and the difference would not be listed. The platform's own names today are `provider`, `unsubscribe` and `web_push`. `double_opt_in` is planned ([[ADR-203 — Double Opt-In Is a Server-to-Server Signup, a Guest Entry and a Self-Confirming Page]]).

**4. The database finds and pages the list, newest first** ([[ADR-185 — Lists That Grow With Data Are Paged in One Envelope]]). Before, every consent event of the brand was loaded. Measured on a developer's Mac with one million invented people and 20,000 differences, a page takes 0.2 to 0.3 seconds. Before, it took 12 seconds and about 3 GB of memory.

Nothing in the Decision section changes.

## Addendum 2026-12-27 (fourth) — the entry written last is the newest (task-457)

Approved by the user on 2026-12-27. The code is `one_at_a_time` and `record_consent` in `backend/app/recipients/consent.py`, and the default of `consent_events.created_at`.

**1. An event carries the time it was written, not the time its transaction began** (`clock_timestamp()` instead of `now()`). Point 1 of the Decision says the latest wins. With the old time, an unsubscribe or a bounce whose request began before a CRM sync, but was written after it, counted as older. The person kept getting mail, and the drift list missed it. A Codex test for the drift list found this; it reached the sends too.

**2. Entries for one person are written one after the other.** Writing one holds the person's row until the transaction ends. Code that reads consent before deciding what to write takes the same hold first:

- **The push sign-up.** Its yes must not overrule a refusal saved after it looked ([[ADR-205 — Web Push Is the First Push Provider, Taken In Server to Server and Expired Per Address]], addendum 2026-12-26).
- **The unsubscribe link.** It writes nothing for someone already opted out, so it must see a yes being saved at that moment.
- **The contact sync** (`POST /recipients`). It writes only a change, so it has the same gap.
- **A bounce or complaint.** Two reports at once write one entry.
- **The CRM consent sync** (added the same day, task-470). It always writes its entry, but its log counts whether anything changed.

New code that reads before it writes must do the same.

**3. Sends do not wait for it.** The hold (`FOR NO KEY UPDATE`) does not block the reference a delivery row takes to the person.

**4. Existing events keep the time they have.** Nothing recorded proves another. Migration `migrate_0059_consent_written_time.sql` changes the default only.

**What this does not change:** a CRM yes that is really written after an opt-out still wins, as before.

Nothing in the Decision section changes.

## Addendum 2027-01-01 — a CRM yes does not lift an opt-out the CRM has not confirmed yet (task-471)

Decided by the user on 2027-01-01. **Nothing of this is built yet.**

**The problem.** An opt-out made in the platform is not passed on to the CRM today, so the CRM still holds the old yes. A routine contact update (`create_recipient`) or consent sync (`sync_consent_from_crm`, both in `backend/app/recipients/service.py`) that carries it is written after the opt-out, and wins. After an unsubscribe, the person gets mail again without having asked for it. After a bounce or complaint they do not, because provider suppression still stops the send ([[ADR-195 — A Transactional Send Skips the Opt-In Check, Never Provider Suppression]] point 2), but the recorded consent says yes again. This was found by reading the code, not reproduced.

**1. Until the CRM has confirmed the opt-out, a yes from the CRM does not lift it.** This holds for every opt-out the platform writes itself: the unsubscribe button in the mail program, the unsubscribe page (for push too, when the person chooses "everything from the company"), and a bounce or complaint. Turning push off in the browser is not one of them: it only expires the address. The rule applies per person, brand, channel and purpose.

**2. After that, this record applies as before.** A CRM yes written later wins.

**3. A new yes by the person always counts,** confirmed or not. What makes a push sign-up a new yes stays as [[ADR-205 — Web Push Is the First Push Provider, Taken In Server to Server and Expired Per Address]] says. Provider suppression is not consent, and a new yes does not lift it.

**4. This narrows one sentence of the fourth addendum of 2026-12-27:** "a CRM yes that is really written after an opt-out still wins, as before". It now holds only once the CRM has confirmed the opt-out. The sentence is left as written.

**5. The opt-out reaches the CRM the way [[ADR-202 — The CRM Sits Behind an Adapter Contract, Called Through an Outbox]] decides:** writing a consent (point 2, item b) through the outbox (point 5). [[ADR-191 — Unsubscribe Is a Per-Message Token, a Confirm Page and One-Click]] left this to task-135, which was done without it. Task-471 carries it.

**Not chosen: the CRM's yes wins at any time.** An old yes the CRM merely repeats would then undo an opt-out it has not heard of.

**6. Left open for task-471's final design.**

- **What counts as confirmed:** the accepted outbox call, or the CRM sending the opt-out itself. This includes what applies in an installation with no CRM adapter.
- **How a new yes given through the CRM is told apart from an old one,** for example one from its form. Neither CRM call has a field for the time of the yes today (`RecipientCreate` and `ConsentSyncRequest` in `backend/app/recipients/models.py`).
- **Whether the ignored yes is still recorded,** and how the answer names it.

Nothing in the Decision section changes.

## Related ADRs

### Depends On
- [[ADR-004 — Privacy Operations as a First-Class Architectural Concern]]
- [[ADR-120 — CRM as Customer Source of Truth]]
- [[ADR-121 — Minimal Recipient Model]]
- [[ADR-122 — Minimal Consent Model Required]]
- [[ADR-154 — Erasure and Retention]]
- [[ADR-160 — Channel Model and Composition]]
- [[ADR-161 — Channel Execution Shapes]]

### Referenced By
- [[ADR-052 — Delivery Layer Supports Multiple Audience Resolution Modes]]
- [[ADR-054 — Use Internal Recipient Identifiers]]
- [[ADR-085 — Decision Resolution Should Be Optionally Explainable]]
- [[ADR-104 — Audience Ownership Stays Outside Provider]]
- [[ADR-126 — Maintain Local Recipient Projection]]
- [[ADR-132 — Signal Layer Implementation Event-Sourced Contributions with Decay-on-Read]]
- [[ADR-144 — AI Data and Model Governance]]
- [[ADR-150 — Tenancy and Access Model]]
- [[ADR-153 — Audit and Accountability]]
- [[ADR-195 — A Transactional Send Skips the Opt-In Check, Never Provider Suppression]]
- [[ADR-208 — A Pause Is an Event on the Person, With a Reason Code]]
- [[ADR-213 — Large Sends Run in Portions Through a Worker]]
