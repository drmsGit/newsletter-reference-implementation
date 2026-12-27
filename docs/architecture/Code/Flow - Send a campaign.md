---
type: code-flow
topic:
  - architecture
  - delivery
created: 2026-07-27
modified: 2026-07-27
---

# Flow - Send a campaign (end to end)

> Part of [[MOC - System Overview]]. This is the **spine of the system**: how a
> composed campaign becomes real emails in real inboxes. Read this to understand
> *behavior across modules*; read each linked module page for its internal
> structure.

## In one sentence

A manager picks an **audience** for a campaign's snapshot, the system
**materializes one delivery execution per consenting recipient**, and on trigger
each recipient is **personalized, rendered, and handed to a provider** — with the
outcome recorded per recipient.

## The two phases

Sending is split into **plan** (decide who, create the records — reversible,
sends nothing) and **fire** (actually transmit). This is deliberate: a plan can
be reviewed, scheduled, or re-resolved before anything leaves the building.

```mermaid
sequenceDiagram
    actor Mgr as Manager (UI)
    participant DEL as delivery
    participant AUD as audience
    participant SET as settings
    participant DEC as decision
    participant REND as rendering
    participant PROV as provider

    Note over Mgr,SET: PHASE 1 — PLAN (nothing sent)
    Mgr->>DEL: prepare-send (snapshot, audience, provider, timing)
    DEL->>AUD: resolve_audience(group) — consent-gated
    AUD-->>DEL: recipient list
    DEL->>SET: get_max_send_recipients() — cap check
    DEL-->>Mgr: SendInstance(draft/scheduled) + 1 execution per recipient

    Note over Mgr,PROV: PHASE 2 — FIRE (per recipient)
    Mgr->>DEL: trigger send
    DEL->>DEL: FOR UPDATE lock + status guard
    loop each execution
        DEL->>DEC: execute_decision_slot(recipient) — personalize
        DEL->>REND: render_variant_html(recipient) — per-recipient HTML
        DEL->>PROV: send(email, subject, html)
        PROV-->>DEL: SendResult(success, provider_message_id)
        DEL->>DEL: record status + message_id, commit
    end
    DEL-->>Mgr: SendInstance = sent
```

## Step by step

### Phase 1 — Plan (`prepare_send_from_audience`)

Entry: [[frontend]] `POST /ui/campaigns/{campaign_id}/snapshots/{snapshot_id}/send-instances` → [[delivery]] `prepare_send_from_audience()`.

1. **Resolve the audience.** [[delivery]] calls [[audience]] `resolve_audience(group_id, channel)`, which computes `((∪ include blocks) ∪ (manual pins)) − (∪ exclude blocks)` — an exclude block removes a pin ([[ADR-176 — A Negative Decision Outranks a Positive One]] point 1) — and then drops any non-consenting recipient (the **consent floor** — see [[recipients]]). *→ full detail in [[Flow - Audience resolution]] (planned).*
2. **Guard the size.** [[settings]] `get_max_send_recipients()` gives the cap; an empty audience or one over the cap raises and the plan is refused.
3. **Materialize records.** One `SendInstanceDB` is created plus **one `DeliveryExecutionDB` per recipient** (status `created`). Status is `draft`, or `scheduled` if a time was given.
4. **There is no resolution mode to choose.** These executions are a *preview*: every send re-resolves its group at fire time ([[ADR-176 — A Negative Decision Outranks a Positive One]] point 4, 2026-09-29). `"freeze"` is refused by name; rows that still carry it record how those sends were planned and re-resolve anyway.

*Nothing has been sent. The plan is visible on the delivery page and can be triggered, scheduled, or abandoned.*

### Phase 2 — Fire (`accept_send`, then a worker)

Entry: [[frontend]] `POST /ui/send-instances/{id}/send` (manual) **or** `process_due_scheduled_sends()` (a due scheduled send) → [[delivery]] `accept_send()`. It checks, sets `queued` and answers. A worker (`delivery/queue.py`, [[ADR-213 — Large Sends Run in Portions Through a Worker]]) does the rest.

5. **Lock and guard.** A `SELECT ... FOR UPDATE` row lock + status check makes the `draft → queued` transition one-shot — a second concurrent trigger blocks, re-reads `queued`, and is rejected. No double-sends. **Everything that can refuse without writing runs before that transition** — the required-field check, the snapshot lookup, provider construction and channel validation — so a refused send keeps its status and can be retried once fixed. **After it, an error in a worker** stops the send's remaining portions and ends it as failed (retryable) rather than stranding it in `sending` (task-14, 2026-09-29).
6. **Reconcile, always, in the worker.** [[delivery]] `reconcile_executions_to_audience()` re-resolves the [[audience]] group *now* and adds newly-matching / drops no-longer-matching-and-unsent executions (re-checking the cap and an integration's ceiling: over either, nobody is mailed). The people are then split into portions, and the steps below run per portion. A send with **no audience group** skips this — nothing to re-resolve; an integration's ceiling is then compared with the people planned — which is why step 9's exclusion stack is still the only gate for those.
7. **Resolve the subject.** From the [[campaigns]] `VariantDB.subject` (recipient-facing), falling back to the send instance's internal name.
8. **Per recipient, in a loop:**
   - **Personalize** — [[delivery]] calls [[decision]] `execute_decision_slot(slot, recipient)` for each decision slot on the variant, resolving *and persisting* that recipient's content pick. Without this a fresh recipient would render the personalized module hidden and have nothing to attribute engagement to. A strategy that resolves nothing fails gracefully ([[ADR-086 — Decision Slots Fail Gracefully]]) and the send continues. *→ [[Flow - Decision and rendering]] (planned).*
   - **Render** — [[rendering]] `render_variant_html(recipient, mode="send")` produces **that recipient's own HTML** (their decision pick + any [[overrides]], brand CSS inlined). Per-recipient, never one shared copy ([[ADR-083 — Personalization Happens Inside Variants Through Decision Slots]]).
   - **Transmit** — [[providers]] adapter (`mock` or `resend`, via `get_provider`) `send(email, subject, html)` returns a `SendResult`. The adapter never raises on failure — it returns `success=False` with the provider's message.
   - **Record** — the execution is set `sent`/`failed` with the `provider_message_id`, then **committed immediately** so a later failure in the batch can't roll back an already-sent row.
9. **Finish.** After the last portion the send is marked `sent`, `partial_failed`, `failed` or `no_recipients`, and the audit gets its `send.finished` entry.

## What this produces (and what happens next)

- A `provider_message_id` on each sent execution — the **correlation key** the [[providers]] inbound webhook later matches to attribute a click/open back to the exact message. That closes into [[Flow - Engagement to signal]] (planned) → [[insight]] → shapes the next [[decision]].
- A persisted `DecisionResolutionDB` per recipient — the audit of *what each person was shown*.

## Modules this flow passes through

[[frontend]] → [[delivery]] → [[audience]] → [[settings]] → *(fire)* → [[decision]] → [[rendering]] → *(via [[overrides]])* → [[providers]] → [[recipients]]. Anchored on a [[snapshots|snapshot]].

## ⚠️ Gotchas for a new dev

- **Two different "send" endpoints.** The rich planning form is the **UI** route (`POST /ui/campaigns/{campaign_id}/snapshots/{snapshot_id}/send-instances`); the JSON `/delivery/*` router only does low-level record creation + a bare trigger. Don't expect the JSON API to do audience resolution.
- **Decisions are resolved at *send* time, not compose time.** If personalization looks empty in a preview, that's expected until a send (or an explicit resolve) runs.
- **A send can reach a different set than the plan showed**, and always could since 2026-09-29. That is intended: consent and exclusions are then current at the only moment that matters. It is surprising if you assume the plan is final, and the review screen says so out loud for that reason.
- **Scheduling is a seam, not a scheduler.** `process_due_scheduled_sends()` only fires *when something calls it* — a manual button today, a scheduler in production. The send workers do not look at the clock; they only send what was accepted.
