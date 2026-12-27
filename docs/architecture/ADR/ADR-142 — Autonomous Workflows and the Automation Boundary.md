---
type: adr
status: accepted
topic:
  - architecture
  - ai
  - automation
  - governance
created: 2026-07-31
modified: 2026-12-27
source:
  - "AI Layer design interview (interview-prep, 2026-07-27 – 31), Cluster 3"
depends_on:
  - "[[ADR-140 — AI Capability Layer]]"
  - "[[ADR-141 — In-App Assistive AI Actions]]"
  - "[[ADR-144 — AI Data and Model Governance]]"
  - "[[ADR-002 — API First Architecture]]"
  - "[[ADR-091 — Automation Layer Is Orchestration, Not a Workflow Engine]]"
  - "[[ADR-092 — Automation Layer Receives Triggers, It Does Not Own Trigger Sources]]"
  - "[[ADR-094 — Campaign Execution May Be Started by Scheduler or Automation]]"
  - "[[ADR-132 — Signal Layer Implementation Event-Sourced Contributions with Decay-on-Read]]"
---

## Status
Accepted

## Context

ADR-140 established the AI capability layer, ADR-141 its first mode (in-app
assistive actions), ADR-144 the cross-cutting governance. **Mode B** is the second
mode: **autonomous workflows** — work that runs without a marketer clicking
anything, typically orchestrated in n8n or a comparable tool.

ADR-091/092/094 already place the boundary in principle (the automation layer is
*orchestration*, not a workflow engine; it receives triggers rather than owning
trigger sources). What was undecided is everything operational: how an autonomous
flow gets sign-off, what data may leave the platform, how much we actually *ship*,
and how the boundary survives contact with a real organisation.

That last point turned out to drive the rest. **Automation is usually not
marketing's department.** Two mirror-image expectations meet at this boundary: the
automation/IT team owns the flows and "just wants the system to send the right
email", while marketing owns the platform and "just wants the platform to do the
flow". Flows always require genuine expertise on the orchestrator side, and there
is **no way to "prompt" a flow into existence** from this architecture — that is
platform-specific work, permanently out of scope here.

## Decision

**1. The platform owns *actions*; the orchestrator owns *flow logic*.**
The platform exposes **triggerable-action APIs** (build a group, create a campaign,
send, precompute content, read stats) plus an **approval surface**. n8n — or Make,
Zapier, Logic Apps, or a plain cron script — decides *when* and *in what order*.
This confirms ADR-091/092 rather than extending them.

**2. Whatever lets the platform work independently wins.**
Where a capability could sit on either side of the boundary, it goes in the
**platform**. Rationale is organisational, not technical: if the platform depends
on flow logic to function, marketing is blocked on another department for routine
work. Two consequences follow: **every action an orchestrator can trigger must also
be triggerable in-app**, and **the platform stays fully usable with no orchestrator
at all**. The orchestrator adds reach and timing, never capability.

**3. No custom orchestrator node — the connector *is* the documented REST API.**
Publishing an n8n community node would be a maintained vendor integration, exactly
what the provider layer refuses to become (ADR-100/105). n8n's generic HTTP node
calls the API like any other client (ADR-002).

**4. Approval: the platform holds the pending action; approving executes it.**
An autonomous flow calls an action, receives "pending approval", and **finishes** —
it does *not* park a long-running execution waiting for a human. The platform
stores the pending action and runs it on approval. This is not a new mechanism: it
is exactly ADR-141's draft→publish step, using **the same approval inbox**, the
same audit trail, and it survives orchestrator restarts.

- **Email/push is notification only** — a link *into* the inbox, never one-click
  approve/reject. A one-click approve link is a bearer credential sitting in a
  mailbox, and ADR-132 already establishes that **security scanners and MPP
  prefetch links in email**: a scanner could approve a full-audience send with no
  human involved. It is also forwardable and logged by mail gateways.
- **Pending actions expire.** A held "send the morning campaign" is worthless three
  days later.
- **An action history is required** — approved, rejected *and* expired requests stay
  inspectable. It **extends the ADR-140 audit surface**; it is not a second log.

**5. Minimal-data contract: IDs + non-personal metadata, never identifying data.**
ADR-144 drew the PII line at "no raw PII **to the model**". Mode B generalises it:
**no identifying data to anything outside the platform** — a model and an
orchestrator are two cases of one rule, and (per Context) the orchestrator may
literally belong to another department. Non-personal metadata is explicitly
*wanted* — campaign/group labels, counts, statuses — so a notification reads
"Campaign *Autumn Hiking* — 1,240 recipients in *Hiking enthusiasts*" instead of a
pair of UUIDs. The test is simply: **does it help identify the recipient?**
Personalisation stays with merge variables resolved locally at render (ADR-005).
The ADR-144 opt-up applies unchanged — per-action, deliberate, logged — and **each
triggerable action declares its own minimum payload**, mirroring ADR-141's task
contract, so there is no global payload spec to maintain.

**6. Ship one worked example, not a workflow library — two artifacts, two value
stories.**
A starter library of four or five flows would become a maintained integration
surface *and* silently bless one orchestrator. Instead:
- **Deliverability-anomaly alert** (the quick win): read-only — schedule → read
  stats → notify. No approval, no send, so importing it cannot break anything, and
  it proves the platform→orchestrator direction in minutes. Its value story is
  *"this improves daily business too"*, and it addresses a real gap: **with current
  platforms you often never learn a deliverability problem exists** unless you build
  your own monitoring.
- **Automated audience suggestion → approval inbox** (the complex one): the
  autonomous counterpart of the in-app system-suggested audience. Its value story is
  the marketer's, and it exercises the entire loop from point 4.
- **Everything else** — fatigue handling, precomputing "next content", the morning
  campaign — is **documented as a vendor-neutral sequence of API calls**, with no
  shipped JSON. Prose costs nothing to keep current; the maintained artifact count
  stays at two.

**7. Temporary exclusion: Mode B needs only the interface.**
Flows and external systems must be able to **read, write and explicitly override** a
recipient-level suppression gate ("don't email this person until D, because R").
Overriding is the existing **pin** mechanism (`resolve_audience`'s `… ∪ pins`), now
callable from outside — e.g. a website form firing *"this recipient must get the
masterclass mail"*. Precedence is three-tier: **consent** is a hard floor and never
overridable; **suppression** is soft and overridable by an explicit, logged act;
include/exclude rule-blocks are ordinary audience logic. **The data model — the
concrete field/table shape and an opt-out reason taxonomy — is deliberately *not*
decided here**; it is a data-model concern, tracked in `docs/backlog.md`.

**8. Testing belongs at the strategy level, not the email level.**
A per-send "AI writes a challenger, send it to 5%" feature was evaluated and
**rejected**: you cannot A/B a *rendering* when personalisation produces N
renderings per send, so "how much system-generated content before the test stops
making sense?" has no answer by construction. Testing therefore moves up a level —
**challenge the strategy** (which categories, what cadence, which audience, how much
exploration), which is the *same* workflow as point 6's audience suggestion with a
**different goal and prompt**. That re-aiming is itself a demonstration of ADR-140's
frontend-editable prompts: same dev scaffold, manager changes the prompt, different
product capability. Ordinary human-driven A/B testing remains a normal product
feature (tracked separately); a significance gate is optional when the output is
accumulated learning and mandatory only if rollout is ever automated.

**9. Fatigue is deterministic — a threshold, not a prediction.**
Don't use AI where a rule suffices, and here the rule is also *more explainable*,
which points 4 and 7 now require. Fatigue is a **downward trend in engagement
*rate*, relative to the recipient's own baseline** — not an absolute "below X%",
which would punish someone whose normal is engaging with every tenth email. Three
implementation constraints:
- It needs a **denominator**: contributions record engagements, not sends, so the
  rate is engagements (`SignalContributionDB`) ÷ sends (`DeliveryExecutionDB`).
  Without it, a quiet sending month flags the entire list as fatigued.
- It must use **undecayed contribution counts bucketed by window** — never the
  decayed signal score, or ADR-132's decay would itself manufacture a downward
  trend for every recipient.
- It **depends on the retention window**: ADR-132 bounds local contributions, and
  the configured trend window must fit inside whatever retention policy is chosen.
  The two decisions belong together.

Thresholds, trend window, and exclusion duration are **manager-adjustable settings**;
the result writes to the point-7 suppression gate.

**10. "AI tunes the system's own parameters" is named, documented, and not built.**
Over time AI can propose *configuration* changes — "try a 20% drop threshold instead
of 30%" — landing in the approval inbox and writing to **settings**. This is a third
kind of AI action, distinct from generating content and from proposing an audience,
and it does not fit ADR-141's task contract cleanly: the landing place is settings,
not a record. **It is documented as direction only.** A general capability claim
("the system can analyse your data and suggest improvements") needs no proof
implementation, and committing an ADR to a detailed mechanism before package 1.0
runs and a beta has happened risks locking in something a real deployment
invalidates. Revisit after 1.0.

## Consequences

### Positive
- The boundary survives a real org chart: two departments can own their side without
  blocking each other, and the platform never stops working if the orchestrator is
  absent, broken, or owned by someone else.
- No long-running orchestrator state — approvals survive restarts, because the
  platform holds them.
- One approval surface for Mode A and Mode B, one audit trail, one action history.
- Identifying data never leaves the platform by default, whether the recipient of
  that data is a model or an automation tool.
- Two maintained artifacts instead of a workflow library; orchestrator-neutrality
  stays real rather than nominal.
- Fatigue is explainable to a manager and to a recipient, and doubles as the
  baseline any future prediction must beat.

### Negative
- "Everything must also be triggerable in-app" constrains the action API: no
  orchestrator-only shortcuts, even when one would be convenient.
- Approval-by-email-link is off the table, which is the one UX most people expect;
  the mitigation (deep link into the inbox) is one extra click.
- Only two shipped workflows means adopters wire their own beyond the worked
  examples — documented sequences, not turnkey imports.
- Deferring the suppression data model leaves an interface decided against a shape
  that doesn't exist yet; the data-model ADR must not contradict point 7.
- A deterministic fatigue rule needs per-company tuning and real data to calibrate.

## Notes

- **Deliberately out of scope**, tracked in `docs/backlog.md`: the suppression /
  opt-out data model and reason taxonomy; the A/B component and random audience
  split; multivariate testing; automated winner rollout.
- **Deliberately not built** (point 10): AI-driven settings tuning — documented as
  direction, revisited after 1.0 and a beta phase.
- **Rejected during design:** the per-email 5% champion/challenger (point 8), a
  custom n8n node (point 3), a starter library of workflows (point 6), one-click
  approve links in email (point 4), and modeling suppression as a consent value or
  an audience rule-block (point 7).
- **Status.** Decided in the design interview; implementation is phased with the
  Mode-A build. Accepted as a design decision, not as shipped code.

## Addendum 2026-09-24 — a held action may carry no deadline

Prompted by the Manager Workflow design interview (Cluster 1), which asked what the
approval inbox actually holds and found an action type §4 cannot express.

**§4 stands as written for the case it was written about.** *"Pending actions expire. A
held 'send the morning campaign' is worthless three days later"* is correct, and it is
correct for exactly the reason it gives: the value of that action decays because the
moment it was chosen for passes. **Content review does not decay that way.** A variant
waiting to be read is worth the same on Thursday as it was on Monday, and expiring it
does not protect anybody — it silently drops a request a person was going to answer.

**The TTL therefore belongs to the action type, and must be allowed to be absent.**
Some actions expire because their moment passes; some do not, and the registry is the
place that knows which. What §4 should be read as saying is that *an action that expires
declares its own deadline*, not that every action has one.

**Today this is not expressible, in two places at once.**
`PendingActionDB.expires_at` is `nullable=False` (`backend/app/approvals/db_models.py:94`)
under a comment that makes the reasoning explicit — *"No default and no nullability — the
registry always supplies one, so a module that forgets cannot create an immortal held
send"* — and `default_ttl_seconds: int` on the action contract
(`backend/app/approvals/actions/base.py:58`) is not optional. The column's comment is
defending against a forgetful module, which is a real risk; it happens to also forbid a
deliberate absence, which is the case that now exists.

**The cost is stated rather than left to the build, because it is larger than one
nullable column.** Making `expires_at` nullable means **every comparison must read null
as *never expires* rather than *expired*** — the expiry sweep, any inbox filter, any
"is this still actionable" check — and a null that sorts or compares the wrong way in one
of them produces the exact failure the NOT NULL was protecting against, from the other
direction. It also needs a **hand-written migration**: there is no Alembic in this
repository, tables come from `create_all` plus `backend/scripts/migrate_*.sql`, so this
is a script somebody writes and runs rather than a generated step.

Not built; logged in `docs/backlog.md`. Nothing in §4's other bullets changes — the
inbox, the audit surface and the notification-only rule for email and push are untouched.

## Addendum 2026-09-24 — the soft-suppression override moves up a level

Prompted by [[ADR-176 — A Negative Decision Outranks a Positive One]], which removes the
mechanism §7 names, and resolved the same day rather than left as a conflict.

**What §7 relied on.** It makes recipient-level suppression *"soft and overridable by an
explicit, logged act"*, and identifies that act as the **pin** — `resolve_audience`'s
`… ∪ pins`, now callable from outside — with a website form firing *"this recipient must
get the masterclass mail"* as its worked example. ADR-176 point 1 ends pin precedence: an
exclusion segment now removes a hand-pinned recipient.

**The override survives, at a different level, and the new level is better.** A manager
who genuinely wants a suppressed recipient in a send does not pin past the exclusion —
they **remove the exclusion segment from their audience group**. That is a deliberate act
on a named list, visible to anyone who opens the group, rather than a quiet per-recipient
exception nobody reviewing the audience would notice. §7's requirement that the override
be *explicit and logged* is better served by it, not worse.

**The distinction §7 needed and did not have, settled 2026-09-24:**

- A **blocklist** is a legal and data-protection matter — GDPR, privacy law, a hard
  suppression. It is not overridable by anybody, and it is not what §7 was describing.
- A **system suggestion** — *"this recipient should not get newsletters at the moment"*,
  news fatigue, over-mailing — is an **exclusion segment**. It wins over a manager's
  *must get*, and it is removable from a group by a manager who decides otherwise.

So §7's *"soft"* now means *removable from the group*, and its *"hard"* is the
consent/suppression floor. Both beat a positive decision, which is
[[ADR-176 — A Negative Decision Outranks a Positive One]]'s principle applied here.

**It is better that the system writes its suggestion as an audience group or segment
rather than as a per-recipient flag**, precisely because a list can be inspected,
reasoned about and removed as a unit. That is the shape §2's *"the platform stays fully
usable with no orchestrator at all"* wants too: a suggestion expressed as data a person
can see and undo, not as behaviour they can only discover.

**Two capabilities this needs that do not exist**, logged rather than solved here. An
orchestrator writing a temporary exclusion must be able to **remove** audience members it
added, and/or a membership must be able to **expire**: `AudienceGroupMemberDB` carries
`group_id`, `recipient_id` and `added_at` and nothing else — no deletion date, no TTL, no
record of who added it or why. A *temporary* exclusion with no expiry is a permanent one
that somebody has to remember to undo. Logged in `docs/backlog.md`; a different topic
from this addendum's subject.

**Nothing in §7's other reasoning changes.** Suppression stays a platform concern rather
than an orchestrator's, the exclusion stack still records why each recipient was
excluded, and the automation boundary is untouched.

## Addendum 2026-09-29 — a held action is claimed by state, not by lock

Prompted by the 2026-09-19 code review's P1-01 (task-4) and by the expiry sweep's
lost update (task-13), whose shared fix the user approved on 2026-09-29. §4's
*"approving executes it"* stands; what changes is how the platform makes sure it
executes **once**.

**The lock §4's implementation relied on did not hold across the run.**
`_claim` in `backend/app/approvals/service.py` takes `with_for_update()` on the
`pending_actions` row, and `approve` meant to keep that lock while `module.execute`
ran. But the action runs on the same session, and `send_send_instance` commits inside
it — it moves the send to `sending` and commits. That commit ends the transaction
holding the lock while the row still reads `pending`, because `approve` writes the
status only after execute returns. Two approvers could therefore both claim and both
execute; only `send_send_instance`'s own status guard stopped the second. That is
exactly the masking `_claim`'s docstring names as the reason its lock exists: the
first action whose execution is not idempotent would have run twice, silently.

**The expiry sweep had the mirror-image fault.** `expire_due_pending_actions` and
`_mark_expired` take no lock and re-check no status. A sweep can read a pending row,
an approver can decide it, and the sweep then commits `status='expired'` over that
decision from its stale ORM object — an approved, executed, mailed request recorded
as lapsed. Two overlapping sweeps both emit `approval.expired`.

**1. A request is claimed by state, not by lock.** Approving is a conditional
`UPDATE … SET status='executing' … WHERE id=? AND status='pending'`, committed
**before** the action runs. Zero rows updated means another decider won, and this
caller stops. The action may then commit whatever it likes; the claim is already
durable. Only the caller whose claim succeeded finalises the row:
`executing → approved`, or `executing → failed`.

**2. Reject and expiry use the same conditional transition from `pending`.** Neither
can overwrite a decision or a running execution, because neither matches a row that
has left `pending`. That closes task-13's lost update and the doubled
`approval.expired` together.

**3. `executing` is a new lifecycle state, and it means *a person approved; the
outcome is not yet known*.** It joins pending, approved, rejected, expired and failed
in `backend/app/approvals/db_models.py`. Writing `approved` at claim time instead
would be simpler and wrong: the model's docstring makes `status` *"a cache of the
latest audit entry"*, and the GRANTED audit event is written only after execute
returns. A row reading `approved` while its action was still running — or after a
crash — would assert an outcome that had not happened.

**4. The decision is recorded at claim time.** `decided_at` and `decided_by_*` are set
when the claim is taken, because that is when the person decided. The meaning of
`ck_pending_actions_decided` — `(status = 'pending') = (decided_at IS NULL)` — is
therefore unchanged: only `pending` is undecided.

**5. An executing request is still open.** The one-open-request-per-subject partial
index, `ux_pending_actions_one_open_per_subject` on (action_key, subject_type,
subject_id), covers `pending` **and** `executing`, so no new held request can be
created for a thing whose approved action is running.

**6. A crash during execution leaves the row `executing`, deliberately, and nothing
retries it.** Nobody can know whether the action ran, and re-approving would be
exactly the double execution this addendum closes. It is the same shape as a send
left in `sending`. The row is shown under its own status; resolving it is a person's
investigation, not a button. The inbox counts `pending`, so it no longer shows it.

**Implemented by `migrate_0022`**: `ck_pending_actions_status` gains `'executing'`
and the partial index's predicate widens from `status = 'pending'` to both open
states (the index was created in migration 0017 and is also declared on the model).
It is the first migration applied through the runner of
[[ADR-181 — A Database Records Which Migrations It Has Had]].

**What it costs.**

- **A stuck `executing` row has no automated way out.** It needs a person and, today,
  SQL. That is the honest price of refusing to guess whether an action ran.
- **Two commits per approval instead of one** — claim, then finalise. A crash between
  them is precisely the stuck case above.
- **Every consumer that enumerated the five statuses must learn a sixth** — filters,
  templates and the React client alike.

Nothing else in §4 changes: the held action still lives in the platform, the inbox and
audit trail are still the ones shared with ADR-141, email and push are still
notification only, and expiry still applies to whatever action declares a deadline.

## Addendum 2026-09-29 (second) — a held request's subject must belong to its brand

Prompted by task-9, reproduced by a test the same day and decided by the user on
2026-09-29. §4's *"the platform holds the pending action"* stands; what changes is
which subjects the platform will hold an action for.

**How a held request is raised.** A machine integration without unattended sending
that calls `POST /delivery/send-instances/{send_instance_id}/send` meets
`ApprovalRequired` in the generic API guard, `enforce_api_policy` in
`backend/app/auth/dependencies.py`, which runs before any service has resolved the
addressed row. The handler `_approval_required` in `backend/main.py` then creates the
held request and answers 202, taking `brand_id` from the caller's declared brand and
`subject_id` from the path parameter by convention (`<subject_type>_id`). Nothing on
that path asks whether the subject belongs to that brand.

**What that allowed.** A credential on brand A naming brand B's send id received a 202
and a pending row branded A whose subject is B's send. The content was already
protected since 2026-09-20: `summarise` and `describe` resolve within the row's brand
and report the subject as no longer present, and `execute` is handed the row's brand,
so approving refuses. The queue entry therefore called the residue *noise, not risk*.

**That was wrong, and the reason is the open-request index.**
`ux_pending_actions_one_open_per_subject` is keyed on (action_key, subject_type,
subject_id) with no brand. A's row occupied B's send's slot. When B's own machine then
asked to fire its own send, it hit `DuplicateRequest`, and the handler's retry branch —
which looked the held row up without a brand filter — answered brand B with brand A's
`pending_action_id`. B's orchestrator believed its send was held for review, in an
inbox where nobody could see or approve it, for as long as A's row lived; and A could
re-occupy the slot whenever it lapsed. That is one brand blocking another's sending,
which is the boundary [[ADR-172 — The Working Brand Is Resolved Once and Carried Into Every Query]]
draws.

**1. A held request's subject must resolve within the brand the request is raised in,
or nothing is held.** The handler asks the action before it creates any row. A subject
outside the declared brand is answered 409 with the same `SendInstance {id} not found`
detail the unattended path gives for a foreign or nonexistent send — there
`send_send_instance` raises `ValueError` and the route in `backend/app/delivery/router.py`
maps it to 409. The two paths answer identically, so the refusal is not itself an
oracle for *exists in another brand*.

**2. The check lives on the action, not on the route map.** Actions gain an optional
hook, `subject_in_brand(db, subject_id, *, brand_id) -> bool`, which `send_fire`
implements. Action modules already resolve their subject within a brand for
`summarise` and `describe`, so that is where the knowledge is, and `APPROVABLE_ROUTES`
stays a plain route-to-action map. The queue entry had suggested making
`APPROVABLE_ROUTES` name a resolver; this is the same fix, placed where the knowledge
already lives rather than duplicated beside the route table.

**3. It fails closed.** An action that declares a subject but has no hook is refused
from the guard rather than held — the same posture as a route with no approvable action
mapped to it.

**4. The retry lookup is brand-filtered**, so one brand is never answered with another
brand's `pending_action_id`. If the slot is held by another brand's request — possible
only for rows created before this fix — the answer is a neutral 409 that carries no id.

**5. The unique index is unchanged.** Its key still carries no brand. Once a foreign
row cannot be created, adding brand to the key would be a migration with no
behavioural gain.

**6. [[ADR-166 — Inbound Machine Callers Are Authenticated Principals]] point 5 is
narrowed, not contradicted.** Point 5 holds an integration without unattended sending
at 202 rather than refusing it. That governs the sends the caller may address; a
subject outside the caller's brand was never one of those.

**What it costs.**

- **An action added later that declares a subject but forgets the hook is refused from
  the guard.** That is intended, and the message says why.
- **Pre-existing foreign rows, if any, still occupy their slot until they expire.** They
  are answered 409, not mis-attributed.
- **One extra lookup per held request.**

Nothing else in §4 changes: the inbox, the audit trail shared with ADR-141, the
notification-only rule for email and push, and the state-based claim of the addendum
above are untouched.

## Addendum 2026-09-29 (third) — every held request names its subject

Prompted by task-15, from the 2026-09-19 code review's P2-03, and decided by the user
on 2026-09-29. §4's *"the platform holds the pending action"* stands; what changes is
that the platform no longer holds one for nothing in particular.

**The contract admitted a request with no subject, and the index could not see it.**
`pending_actions.subject_type` and `subject_id` are both nullable, and the model in
`backend/app/approvals/db_models.py` documented that as *"the ADR-142 §10 answer: a
proposed settings change has no record to point at, so the contract accommodates it by
requiring a subject of nothing rather than inventing a fake one."*
`ApprovableAction.subject_type` in `backend/app/approvals/actions/base.py` defaults to
`None`. But `ux_pending_actions_one_open_per_subject` is keyed on (action_key,
subject_type, subject_id), and Postgres treats NULLs as distinct in a unique index. Two
open subject-less requests for the same action never collide, so the `IntegrityError`
that `request_approval` relies on for idempotence never fires, and a retrying caller
raises a second held request instead of being answered with the first.

**There is a second path into the same hole.** An action that *does* declare a subject
type can still produce `subject_id = NULL`: the handler `_approval_required` in
`backend/main.py` lifts the id from the path parameter by the `<subject_type>_id`
convention, so a route whose parameter is named otherwise yields NULL, equally invisible
to the index.

**The hole is dormant, not closed.** The registered actions both declare subjects —
`send_fire` on `send_instance`, `ai_subject_apply` on `ai_run` — and no caller passes a
NULL subject. But because the dataclass defaults to `None`, an action whose author
forgets to declare a subject becomes subject-less by omission, not by choice.

**1. Every held request names its subject.** `request_approval` in
`backend/app/approvals/service.py` — the one place every held row is created — refuses a
request whose action declares no subject, and a request whose subject id is missing. The
guard's handler answers that refusal with the same fail-closed 403 it gives a route with
no approvable action mapped to it.

**2. Refusing, rather than choosing an identity, is deliberate.** The two fixes the task
named each decide what identifies a settings proposal. Uniqueness per action when there
is no subject — `NULLS NOT DISTINCT`, available on the Postgres 16 in use — would make
*at most one pending settings proposal of any kind* the rule, so two proposals about
different settings would block each other. A caller-supplied idempotency key would hand
the same question to the caller. Either one is exactly the mechanism §10 declines to
design before 1.0, and neither closes the second path, a subject type with a NULL id.
Refusing NULLs where rows are made makes *one open request per thing* true for every
request that can exist.

**3. The model's accommodation is withdrawn, not deleted.** The columns stay nullable;
the contract no longer admits a subject-less request. When §10 is designed, it decides
what identifies a settings proposal and lifts the refusal with that answer — so §10
inherits an explicit question rather than a silent default.

**What it costs.**

- **§10 cannot ship without first answering the identity question.** That is intended.
- **The dataclass default of `None` still exists**, so a forgotten declaration now fails
  at the first request rather than at registration.
- **One more refusal path for action authors to learn**, beside the brand hook of the
  addendum above.

Nothing else in §4 changes: the inbox, the audit trail shared with ADR-141, the
notification-only rule for email and push, the state-based claim and the brand check of
the two addenda above are untouched, and §10 remains direction only.

## Addendum 2026-10-02 — settings changes are not approvable

Prompted by task-49 (C2) and task-50, which give the settings surface a JSON API, and
decided by the user on 2026-10-02. §10 stands as written: AI-driven settings tuning is
direction, not built. What this addendum settles is the narrower question underneath it
— whether a **settings change**, by whoever proposes it, goes through the approval inbox
at all. It does not, for now.

**1. Settings changes are not approvable.** Whoever holds `settings.manage` is the
authority for a settings change, and the change takes effect when they make it. An
approval step in front of it would not add a check; it would move the same trust to a
second person who holds the same authority. The inbox exists for actions where the
party proposing is *not* trusted to execute — a machine that may request a send and
never grant one — and a settings write by a holder of `settings.manage` is not that
case. That holder is, since
[[ADR-150 — Tenancy and Access Model]]'s second addendum of 2026-10-02, always a
person: a bearer credential is refused on every settings write route whatever it holds,
so there is no machine-proposed settings change for an approval step to catch.

**2. The subject-identity question §10 left open does not need answering yet.** The
third addendum of 2026-09-29 withdrew the model's accommodation for a subject-less
*"proposed settings change"* and left §10 to decide what identifies one before it could
ship. With no approvable settings change, there is no such request to identify. The
question is not answered here, and it is not closed: it returns, unchanged, the day
anything about settings becomes approvable — including §10's AI-proposed configuration
changes, if they are ever built.

**3. If specific settings turn out to carry security or system risk, they move to a
separate "danger zone" section of the settings screen**, and approval — or other
friction — can be added for those settings only. Which settings belong there, what the
friction is, and whether it is an approval at all are **not designed now**. The first
named candidate is writing channel availability, which
[[ADR-150 — Tenancy and Access Model]]'s second addendum of 2026-10-02 leaves without
a write path because switching a channel off while sends are scheduled on it has
unanswered consequences. Naming the section is a placement rule, not a commitment to
build it: the everyday settings stay frictionless, and anything that earns friction is
moved out to where the friction lives, rather than slowing every setting down.

**What it costs.**

- **There is no second pair of eyes on any settings change.** A holder of
  `settings.manage` who raises a send cap or changes an AI spend limit by mistake is
  caught by the audit trail afterwards ([[ADR-153 — Audit and Accountability]]), not
  by a review beforehand. Accepted, because a review by someone with the same authority
  catches the same mistakes at the cost of a round-trip on every change.
- **The identity question is deferred, not dissolved.** §10, or a danger-zone approval,
  will still have to answer it before either ships.

Nothing else changes: §4's inbox and its addenda, and §10's status as direction only,
are untouched.

## Addendum 2026-10-08 — one open request per subject and scope

Prompted by task-206, the content-readiness hold of
[[ADR-174 — Channel Readiness Is Asserted, Not Computed]], and decided by the user on
2026-10-08. §4's *"the platform holds the pending action"* stands; what changes is how
much of a subject one held request occupies.

**The index was too coarse for readiness.** `ux_pending_actions_one_open_per_subject`
is keyed on (action_key, subject_type, subject_id) over `pending` and `executing`, as
the first two addenda of 2026-09-29 restate it. A readiness request's subject is a
content record, so the index allowed one open readiness request per record across all
channels. An agency asking for email and push on one record at once would have the
second refused as already waiting.

**1. An action may declare a scope inside its subject, and one request is open per
subject and scope.** For readiness the scope is the channel, so each channel of a
record has its own request. That matches ADR-174's one binary assertion per channel.

**2. The held request gains a `subject_scope`.** It is empty for an action that
declares no scope. The index becomes (action_key, subject_type, subject_id,
subject_scope), over the same two open states.

**3. The empty scope is an empty string, not null.** Postgres treats NULLs as distinct
in a unique index, as the third addendum of 2026-09-29 found for subjects. Two null
scopes would never collide, and every existing action would lose its one-open-request
rule. With an empty string the rule holds for them unchanged.

**4. The action names the path parameter that is its scope.** The handler
`_approval_required` in `backend/main.py` lifts the subject id from a path parameter
by the `<subject_type>_id` convention. The scope is lifted from a path parameter in
the same way. For readiness it is `channel`, from
`PUT /content/{content_id}/readiness/{channel}`.

**5. A migration rewrites the index.** Existing rows get the empty scope.

**6. Everything the 2026-09-29 addenda decided holds with the scope added.** An
executing request still occupies its subject and scope. A subject must belong to the
caller's brand before anything is held. The brand-filtered retry lookup, which answers
a duplicate with the held request's id, matches the scope as well, so a retry for one
channel is never answered with another channel's request.

**What it costs.** Two requests for one record show as two inbox rows. The inbox's
existing action-type filter answers that.

Nothing else in §4 changes: the inbox, the audit trail shared with ADR-141, the
notification-only rule for email and push, the state-based claim, the brand check and
the named-subject rule of the 2026-09-29 addenda are untouched.

## Addendum 2026-10-09 — releasing a stranded send fails its stuck held request

Prompted by task-326, and decided by the user in chat on 2026-10-09 (option 3 of
three). Point 6 of the first 2026-09-29 addendum stands for every action but one.
What changes is how a held send's request leaves `executing` once its send has been
released.

**What point 6 says.** A crash during execution leaves a held request `executing`,
deliberately, and nothing retries it, because nobody can know whether the action ran.
Resolving it is *"a person's investigation, not a button"*, and point 6 calls it
*"the same shape as a send left in `sending`"*.

**That shape now has a way out, and the request did not.**
[[ADR-192 — A Stranded Send Is Flagged, and a Person Releases It]] (task-325) lets a
person release a send that has been `sending` with no activity for 30 minutes. The
send becomes `failed`, and task-318's retry rules make retrying it safe: sent stays
sent, the in-flight recipient becomes `uncertain` and is never resent, and the
never-attempted ones are sent. But the held request whose approval was running that
send stayed `executing`. Point 5 keeps `executing` inside
`ux_pending_actions_one_open_per_subject`, so the stuck row blocked any new held
request for that send, and only SQL could clear it.

**1. Releasing a stranded send also fails its `executing` held requests.** Every held
request for `send.fire_send_instance` on that send that is `executing` moves to
`failed`, in the same transaction as the release. The send and its request change
together or not at all. `release_send_instance` in `backend/app/delivery/service.py`
does this through `fail_stuck_requests` in `backend/app/approvals/service.py`.

**2. The request records why.** Its `execution_error` says it was released with its
stranded send. Each request failed this way is audited `approval.failed`, with the
person who released the send as the actor.

**3. This adds no new judgement.** Point 6 refused a button because nobody could know
whether the action ran. For this one action, the release has already answered that:
a person has seen the flag and judged the send's run dead. Failing the request records
that same finding on the request's row. It does not run anything again, and retrying
the send still goes through ADR-192 and task-318.

**4. Everything else stays as point 6 says.** A release does not touch requests for
other actions, for other sends, or still `pending`. Every other action's crashed
request, such as content readiness or applying an AI suggestion, stays `executing`
until a person investigates, because nobody has yet checked, action by action, whether
a retry is safe there.

**Two other options were rejected.** Keeping point 6 unchanged for sends too would
have left a released send's held request with a SQL-only way out, after ADR-192 had
given the send itself one without SQL. A general flag-and-fail for every action's
stuck request was rejected because it needs a safety analysis for each action, and
that has not been done. For sends, task-318 and ADR-192 supply it.

**What it gains.**

- **A released send needs no database edit at all.** The send and its held request
  leave their stuck states in one act by one person.
- **A held request for the send can be raised again after release**, because the
  failed row no longer occupies the open-request index.

**What it costs.**

- **Two places now know about stuck requests:** the send release, and point 6 for
  everything else. A reader of one has to know about the other.
- **Every other action's stuck `executing` request still needs SQL.**

Nothing else in §4 changes: the inbox, the audit trail shared with ADR-141, the
notification-only rule for email and push, the state-based claim, the brand check, the
named-subject rule and the subject scope of the earlier addenda are untouched.

## Addendum 2026-10-09 (second) — an approval runs only if its requester is still allowed

Prompted by question Q6 of [[Interview Prep - Since 2026-09-18]], section *"Manager
client, held approvals and machine reads"*, and decided by the user in that interview
review on 2026-10-09. §4's *"approving executes it"* stands. What changes is that
approving now asks about the requester as well as the approver.

**The question.** An integration raises a held request and is then deactivated, or
loses its grants. Does a person's later approval still run the request?

**Today it does.** `approve` in `backend/app/approvals/service.py` claims the request
and runs its action. The gate in front of it, `may_decide` with `requester_is_decider`
in the same file, asks two things about the approving person: whether they hold the
action's `approve_permission` on the request's brand, and whether they made the request
themselves (task-200, the self-approval refusal owed by
[[ADR-168 — The Manager SPA Authenticates With Its Session Cookie]]'s addendum of
2026-09-24). The requester, `requested_by_type` and `requested_by_id`, is stored as
history and never checked again. `deactivate_integration` and `revoke_grant` in
`backend/app/auth/integrations.py` do nothing to the integration's open requests.

**Why that is a gap.**
[[ADR-166 — Inbound Machine Callers Are Authenticated Principals]] point 3 makes
revocation immediate, *"because an integration that has started misbehaving is exactly
the case where waiting is unacceptable"*. That holds for every request the integration
makes after it is switched off. It does not reach a request the integration made
before, because a held request carries authority the integration used while it still
had it. So an integration switched off for misbehaving leaves its queued proposals
approvable, and nothing in the inbox tells the approver.

**1. A held request is void at decision if its requester is no longer allowed.** When a
person approves, the request is checked against its requester's standing at that
moment. If the requesting integration is no longer active, or no longer holds the
permission the held action required of it, nothing runs. The request closes as
withdrawn, with a reason such as *"requester no longer allowed"*, and the closing is
audited.

**2. One check covers deactivation and grant revocation.** Both are caught by the same
question, asked at the same moment. Nothing has to happen when an integration is
switched off or a grant is removed.

**3. The inbox marks such a request before anyone decides.** A person can see that the
requester no longer stands, and that approving will not run the action.

**4. A person who still wants the action does it themselves, under their own
authority.** §2 makes every action an orchestrator can trigger also triggerable in-app,
so that path always exists. The voided request does not pass to the approver.

**5. Follows from the same rule, flagged as such: a person's requests are judged the
same way.** Since [[ADR-168 — The Manager SPA Authenticates With Its Session Cookie]]'s
addendum of 2026-09-24, a person may request approval too. A request raised by a person
who has since been deactivated is void at decision as well. That is the natural reading
of one rule for both kinds of principal, the symmetry
[[ADR-166 — Inbound Machine Callers Are Authenticated Principals]] point 1 sets. It was
not asked as a separate question.

**Two other options were weighed and not taken.** Cancelling open requests when an
integration is switched off needs a hook in every path that can remove a requester's
standing: deactivation, each way a grant is revoked, and any path added later. It
covers only those paths, and a path that forgets the hook leaves its requests
approvable. The check at decision covers every path, including ones not yet written.
Keeping today's behaviour, where the approver's authority alone runs the request, would
leave an offboarded or misbehaving integration's queued proposals approvable, and an
approver could not tell.

**Left to the final-design pass, not decided here.**

- **Which permission the requester is checked for.** The action contract declares only
  the approver's. `approve_permission` in `backend/app/approvals/actions/base.py` is
  documented as *"declared rather than derived from the requesting route, because what
  the requester needed and what approving needs are different questions about different
  principals"*. The two coincide for a machine send and differ for an AI suggestion,
  which costs `ai.run` to request and `campaigns.manage` to approve. The re-check needs
  the requester's permission, and today that is recorded neither on the action nor on
  the held row.
- **How *withdrawn* is stored.** `ck_pending_actions_status` admits six states, and none
  of them is this one. If it becomes a seventh, every consumer that lists the statuses
  has to learn it, as `executing` required in the first 2026-09-29 addendum.
- **How it leaves `pending`.** Point 2 of the first 2026-09-29 addendum has reject and
  expiry leave `pending` only by a conditional transition, so neither can overwrite a
  decision. A withdrawal is a third way out of `pending` that runs nothing, and the same
  reasoning applies to it.

Implementation is tracked as a queue bug.

**What it gains.**

- **Offboarding an integration also retires what it queued**, with no sweep of the
  inbox.
- **An approver can see that a request is void** before deciding, rather than running
  it on authority the requester no longer has.

**What it costs.**

- **A legitimate request is voided if its requester's standing is removed before a
  person decides**, for example when an integration is retired for a replacement during
  a planned changeover, or a grant is moved to another integration. It must be filed
  again or done by hand. Rotating a credential alone voids nothing: credentials are
  issued and revoked beneath the integration
  ([[ADR-166 — Inbound Machine Callers Are Authenticated Principals]] point 3), and
  `revoke_credential` leaves the integration active and its grants in place.
- **Standing that is absent at the moment of decision is final for that request.** A
  grant removed and restored while a request waits does no harm. If it is missing at the
  moment a person approves, the request is withdrawn and does not come back.

Nothing else in §4 changes: the inbox, the audit trail shared with ADR-141, the
notification-only rule for email and push, the state-based claim, the brand check, the
named-subject rule, the subject scope and the stranded-send release of the earlier
addenda are untouched.

**Decided 2026-10-10 in task-331's final-design pass:** the first two points left open
above, and the one point 5 flagged, are settled as follows. **The requester's permission
is declared on the action.** `ApprovableAction` in `backend/app/approvals/actions/base.py`
gains a required `request_permission` beside `approve_permission`: the permission a
requester needs to raise the request, which is `sends.execute` for a send, the readiness
route's policy permission for a readiness mark, and `ai.run` for an AI suggestion. A test
pins that each declaration matches the policy of its approvable route. It is not stored
per row, and the held request gains no column. **Withdrawn is a seventh status,
`withdrawn`**, added to `STATUSES` and `DECIDED` in `backend/app/approvals/db_models.py`
and to the database check `ck_pending_actions_status` by migration 0042. It says what
happened: nobody refused the request and nothing ran. `rejected`, which says a person
refused, and `failed`, which says it ran and went wrong, were both considered and not
taken. **One rule covers every requester.** A person and an integration are judged the
same way: still active, and still holding the action's `request_permission`. So a person
who has lost that permission, not only one who has been deactivated, has their pending
request voided too, which settles what point 5 flagged as following from the rule but
not decided. **Withdrawal happens only on an approve attempt.** Rejecting a request is
unaffected, and the check runs before the claim of the first 2026-09-29 addendum, so a
withdrawn request never passes through `executing`.

## Addendum 2026-12-25 — pauses are stored on the person, not as an audience segment

[[ADR-208 — A Pause Is an Event on the Person, With a Reason Code]] decides the data model that point 7 left open. A pause, fatigue included, is an event on the person with a reason code.

**What this changes.** The 2026-09-24 addendum on soft suppression preferred a system's suggestion as an audience group or segment, with removing it from the group as the override. ADR-208 governs instead. How a soft pause is overridden for one send is open again; its point 9 proposes a "released" event. A legal block stays overridable by nobody.

Nothing else in this record changes, and nothing is built.

## Addendum 2026-12-26 — what other systems can do with the platform is a list of five

Decided by the user on 2026-12-26, in the interview for task-119 ("What must n8n and the CRM actually be able to do").

**1. The first setup works without an orchestrator.** n8n stays optional: one possible caller, for a company that already runs it. Contact and consent changes come from the CRM ([[ADR-202 — The CRM Sits Behind an Adapter Contract, Called Through an Outbox]]). A signup comes from the website's server ([[ADR-203 — Double Opt-In Is a Server-to-Server Signup, a Guest Entry and a Self-Confirming Page]]). A plain timer starts the due scheduled sends by calling `POST /delivery/process-due`, once per brand.

**2. The package promises other systems five things.** The list is the same whichever CRM or tool calls.

- **a. Contacts and consent come in from the CRM.** The calls exist. The nightly catch-up of ADR-202 is not built.
- **b. Signups and consent changes go back to the CRM** (ADR-202, ADR-203). Not built.
- **c. A CRM puts people into an audience or takes them out.** Works today. Adding or removing a person by id takes the platform's own recipient id, which the caller must first look up. Only the paste call made for the audience screen, `POST /api/audience-groups/{group_id}/members/paste`, already adds people by the CRM's id; nothing removes them by it. task-443 lets a CRM use its own contact ids.
- **d. Another system starts sends:** it plans one, sends it, or triggers the due ones. Works today. What it fires without a person stays within the unattended ceiling of [[ADR-166 — Inbound Machine Callers Are Authenticated Principals]].
- **e. Another system reads who received a send.** Works today only with the broad `view` permission. task-444 gives it a narrower one.

**3. What a person did on the website is not on the list,** for example a download, a booking or a purchase. What happened belongs to the CRM, as [[ADR-164 — Channel Feedback and Signals]] point 8 says. If an email needs it, the CRM passes it on. Passing it as an audience membership works today. Passing it as a value that text or rules can use is task-294, and is not decided here.

**4. Left open:** what compatibility the package promises outside callers when a response changes meaning. That belongs to the integration guide, task-413.

**A new use case joins this list by a decision, not by adding an endpoint.**

Nothing above changes.

## Addendum 2026-12-26 (second) — an approval is complete when the send is accepted

Decided by the user on 2026-12-26 (task-127), with [[ADR-213 — Large Sends Run in Portions Through a Worker]] point 1. **Nothing of this is built yet.**

**What changes.** Today, approving a held send runs the whole send, and the request stays `executing` until the last mail is out. Once workers do the sending, approving only starts it.

**1. The request becomes `approved` when the send is accepted.** Everything that can refuse the send is checked before that. If it is refused, the request becomes `failed`, as today.

**2. `approved` then says that the send was started, not that it arrived.** Progress and outcome are read from the send itself.

**3. The audit has two entries for the send:** one at the start, with who started it, and one at the end, with the outcome.

**4. The same holds for the other ways to start a send.** `POST /delivery/process-due` and the send route answer "accepted", not the outcome. That is a response changing its meaning, the case the addendum above leaves to the integration guide (task-413).

**What follows for a crash.** A worker that dies no longer leaves a held request `executing`, because the request was already complete. The first 2026-10-09 addendum, which fails such a request when its send is released, is then rarely needed: for requests left over from before the change, or a crash in the short moment between the claim and the acceptance.

Nothing else in §4 changes. The state-based claim still applies, and so does every check before it.

## Addendum 2026-12-27 — other systems may send in events that count towards a reader's interests

Decided by the user on 2026-12-27: *"a general api endpoint that allows sending events/scoring into the platform should exist"*. **Nothing of this is built yet.**

**1. A sixth item joins the list in point 2 of the first 2026-12-26 addendum.**

- **f. Another system sends in an event about a known reader, and it counts towards that reader's interests.** Not built.

**2. Each installation chooses what counts.** Which actions count, how many points each gives and how fast they fade is its own choice. The standard package ships no website-specific action.

**3. This narrows point 3 of that addendum,** which kept everything a person did on the website off the list. What was bought, booked or downloaded still belongs to the CRM, as [[ADR-164 — Channel Feedback and Signals]] point 8 says. The platform takes in only that something happened, and on which content, for interest scoring. It does not become the record of website behaviour.

**4. Today an event that is not tied to a delivery cannot be scored** (checked in the code at commit `aecc915`):

- `POST /insight/events` in `backend/app/insight/router.py` requires a `delivery_execution_id`. Scoring then takes a second call, `POST /insight/events/{event_id}/apply-signals`.
- Only `click` and `open` events produce signals (`_CONTENT_TIED_EVENT_TYPES` in `backend/app/insight/service.py`).
- Settings refuses points or a half-life for a type it does not know (`save_signal_tuning` in `backend/app/settings/service.py`).

**5. Left open, for a design of its own before anything is built.** A queue task holds it.

- How an event without a delivery is stored.
- How an installation declares its own types.
- How a caller can safely send the same event again.
- How the reader is named.
- Which permission the caller needs.
- Whether an event may name content other than by its record id.

One rule already holds for that design: an event credits only the content it names ([[ADR-182 — A Click Credits Content Only When the Link Names It]]).

Nothing else above changes.

## Related ADRs

### Depends On
- [[ADR-140 — AI Capability Layer]]
- [[ADR-141 — In-App Assistive AI Actions]]
- [[ADR-144 — AI Data and Model Governance]]
- [[ADR-002 — API First Architecture]]
- [[ADR-091 — Automation Layer Is Orchestration, Not a Workflow Engine]]
- [[ADR-092 — Automation Layer Receives Triggers, It Does Not Own Trigger Sources]]
- [[ADR-094 — Campaign Execution May Be Started by Scheduler or Automation]]
- [[ADR-132 — Signal Layer Implementation Event-Sourced Contributions with Decay-on-Read]]

### Referenced By
- [[ADR-192 — A Stranded Send Is Flagged, and a Person Releases It]]
- [[ADR-208 — A Pause Is an Event on the Person, With a Reason Code]]
- [[ADR-213 — Large Sends Run in Portions Through a Worker]]
