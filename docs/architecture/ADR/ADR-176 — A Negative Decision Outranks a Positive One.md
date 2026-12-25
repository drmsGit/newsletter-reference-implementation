---
type: adr
status: accepted
topic:
  - architecture
  - audience
  - consent
  - delivery
created: 2026-09-24
modified: 2026-12-25
source:
  - "Manager Workflow design interview (interview-prep, Cluster 4 Q2–Q4 and Cluster 5 Q2, closed 2026-09-24)"
  - "[[Variant Editor - design interview]] question 1.6, resolved 2026-09-25 (addendum 2026-10-09)"
depends_on:
  - "[[ADR-052 — Delivery Layer Supports Multiple Audience Resolution Modes]]"
  - "[[ADR-093 — Audience Intelligence Is Derived, Not Authoritative]]"
  - "[[ADR-142 — Autonomous Workflows and the Automation Boundary]]"
  - "[[ADR-163 — Per-Channel Consent and Addressability]]"
  - "[[ADR-169 — Operational Flows Are Sequenced Variants, Not a Canvas]]"
---

## Status
Accepted

## Context

`resolve_audience` (`backend/app/audience/service.py:514`) implements `((∪ include) − (∪ exclude)) ∪ pins`, and its docstring records the precedence rule that produces that order, **decided 2026-07-26**: *"a manual pin is a deliberate override and is always included — exclude blocks shape the rule-driven audience but never remove a hand-pinned recipient."* The consent floor is named there as the single exception, and hard suppression is placed on that floor rather than in a regular exclude block so that it stays hard against pins too. The reasoning was coherent: a person who hand-picks a recipient has said something more specific than a rule, and the more specific statement wins.

That rule is now reversed, and the reversal is not a correction of a mistake — it is a change of which way the safety points. A manager who writes an exclusion segment has also said something specific, and what they said is *not these people, because of reason X*. When the two statements collide, the one that keeps mail from going out is the one that costs less to obey wrongly.

**There is no ADR to supersede, and that is precisely why this decision needs one.** The 2026-07-26 rule lives in a docstring and four documentation pages — `[[Flow - Audience resolution]]`, `[[audience]]`, `[[MOC - System Overview]]` and `docs/backlog.md` — plus the Jinja router and `audience_group_detail.html`, whose section heading reads *"Manually added — always included"*. It never reached the architecture record set, so nothing here has to be marked `Superseded by`. A rule that shaped the send path for two months and could only be found by reading a function body is the case this record set exists for, and reversing it into another docstring would repeat the original error rather than correct it.

**The blast radius was measured rather than assumed.** The tests that assert anything about pins assert them against the **consent floor** — `backend/tests/test_consent_gates.py:298-309` and `backend/tests/test_brand_scoping.py:881` — and that behaviour is unchanged by this record. No test was found asserting that a pin survives an *exclude block*. The reversal therefore costs less in test churn than the number of prose documents carrying the old rule suggests, and the documents are where the real work is.

**Two further findings from the same interview belong in this record rather than in one of their own**, because each is load-bearing for the first and would be unreadable apart from it. The `freeze` resolution mode is what would let an exclusion segment be written and then ignored, so removing it is what makes the precedence change mean anything in practice. And `resolve_audience` defaults `channel` to email, which the docstring itself records as having once made a push send unplannable — the audience resolved to nobody and the planner reported "0 consenting recipients" — which is the same class of error as a precedence rule nobody could see: a convenience for the service that silently becomes a lie on screen.

## Decision

**1. An exclusion segment removes a hand-pinned recipient. The resolution order changes.**
`resolve_audience` resolves `((∪ include) ∪ pins) − (∪ exclude)`, and then applies the consent floor exactly as before. Pins join the rule-driven set rather than being unioned back in after the subtraction, so an exclude block reaches them.

The 2026-07-26 rule is reversed in full on this point and in nothing else. **The consent and suppression floor is untouched and stays absolute** — it was never a question of precedence between two people's intentions, it is a legal gate, and the half of the old docstring that places hard suppression there survives intact.

**2. The principle, which is this record's title because it generalises well past audiences: a negative decision outranks a positive one.**
In the user's words: *"a manager who decides that this is the group that shouldn't get it, because of reason X → they shouldn't get it as safety; Shouldn't get it by human beats Should get it by system/human."*

The asymmetry is the argument. **Wrongly including costs more than wrongly omitting.** A person who should have received a mail and did not is a missed opportunity, visible to nobody and recoverable by sending again; a person who should not have received it and did cannot be un-sent, may have been excluded for a reason the sender is not free to second-guess, and is the failure that reaches a supervisory authority rather than a retrospective. Where two instructions conflict and one of them is *no*, the architecture takes the *no* — not because the person saying it is more senior or more recent, but because the error it protects against is the irreversible one.

This is stated as a principle rather than as a property of `resolve_audience` deliberately. Wherever this platform later has to choose between a signal that admits somebody and a signal that refuses them — a followup condition, a suppression interface, a decision-layer eligibility check — the refusal wins, and that is settled here rather than re-argued each time.

**3. There are two kinds of exclusion, and the model does not distinguish them.**
An **exclusion segment** is an attribute, a topic, an interest or a temporary reason. It is editorial and operational: *not the people who already bought this*, *not the B2B list this time*. A **blocklist or suppression entry** is a legal and data-protection matter, and it is not a judgement anybody is invited to revisit.

Both are `kind="exclude"` on an `AudienceRuleBlockDB` today, and this record does not add a second kind. **The distinction is stated here and is not expressible in the schema**, which is an honest description of the state rather than a deferral dressed as one: point 1 gives both kinds the same power over a pin, so nothing currently depends on telling them apart, and inventing a block kind now would pre-empt the suppression data model that [[ADR-142 — Autonomous Workflows and the Automation Boundary]] §7 explicitly leaves open. What the distinction governs is what a person may reasonably *undo*, and until there is a block kind, that is a rule people hold rather than one the system enforces.

**4. Sends always re-resolve their audience. The `freeze` mode is removed.**
A send goes to whoever qualifies at the moment it goes out, not to whoever qualified when it was planned. Consent and exclusions are therefore current at the only moment that matters, by construction rather than by configuration, and there is one fewer mode for a manager to understand and for a caller to get wrong.

**The current default is backwards relative to this.** `prepare_send_from_audience` takes `audience_resolution_mode: str = "freeze"` (`backend/app/delivery/service.py:202`) and `SendInstanceDB.audience_resolution_mode` defaults to `"freeze"` as well, so the mode that should never be used is the one a caller gets by saying nothing. `reconcile_executions_to_audience` becomes the always-path rather than the exception it was written as.

**Whether the column is dropped or merely always set is an implementation choice and is not decided here.** Removing it is a hand-written migration in a repository with no Alembic; keeping it is a setting nobody sets. Both satisfy this decision, and choosing between them is a build question rather than an architectural one.

**5. A resolved audience count is meaningless without a channel, and a client always passes one.**
Consent is keyed `(recipient, brand, channel, purpose)` ([[ADR-163 — Per-Channel Consent and Addressability]] point 1), so one group resolves to a different set of people per channel. There is no channel-less number, and no screen may show one.

`resolve_audience(db, group_id, channel=DEFAULT_CHANNEL)` keeps its email default, deliberately, for the service's own convenience where an email audience is being previewed. **That default is a trap for any caller displaying a number, and under this decision a defaulted channel on screen is always wrong.** The channel comes from the variant when a send is being planned; where a manager opens a group with no variant in hand, the screen asks or shows each registered channel, which is a presentation choice this record leaves open. What is settled is that a bare count is not one of the options.

## Consequences

### Positive

- **[[ADR-169 — Operational Flows Are Sequenced Variants, Not a Canvas]] gets stronger rather than weaker.** Its Decision point 3 dissolves one of the three things that looked like a branch by observing that *"skip this step if they have already bought"* is the step's own audience predicate re-resolved at send time, *"which `audience_resolution_mode = "rerun"` already does"*, and its Positive counts `rerun` resolution among the things *"reused as they stand"*. Point 4 removes the choice, so what ADR-169 assumed of a configured send is now true of every send — a conditional argument becomes an unconditional one, with no change to that record.
- **Point 1 is meaningful in practice only because of point 4, and together they close the gap that made exclusion advisory.** An exclusion segment written after a send was planned now removes the recipient, because the rules are re-run at the moment of sending. Under `freeze` the precedence change would have been true of the resolution function and false of the send, which is the worst available combination: a rule that reads as a safety and is not one.
- **The safe direction is the default rather than an option.** A manager who never learns what resolution modes are gets the lawful behaviour, and an adopter who copies this architecture cannot misconfigure their way into mailing people who opted out between planning and sending. That is the same property [[ADR-163 — Per-Channel Consent and Addressability]] bought at the send-time gate, arriving one layer earlier.
- **A principle now exists where three separate cases would otherwise have been argued one at a time.** Exclusion versus pin, suppression versus a website form's push, a followup condition that both admits and refuses — point 2 answers all three the same way, and a future case that wants the opposite answer has something concrete to be wrong about.
- **The reversal is cheap in code and expensive only in prose**, which is the direction worth having. One set operation changes; the test suite's assertions about pins are about the consent floor and stay green.

### Negative

- **"Force add" no longer means force, and the name now contradicts the behaviour.** The phrase is the user's own and it is what the interview called load-bearing; it is also what a manager reads on `audience_group_detail.html`, under a heading that says *"Manually added — always included"*. Every one of those surfaces now promises something the resolver will not honour. Renaming is not optional cleanup here — a control that says *force* and can be overruled is how a manager discovers the precedence rule from a send that reached fewer people than expected.
- **The editorial-versus-legal distinction is stated in point 3 and cannot be expressed in the model**, so it is a rule people hold rather than one the system keeps. Two blocks that mean entirely different things are the same row with the same `kind`, and nothing stops a temporary editorial exclusion being read as a compliance measure or, worse, the reverse. This will stay true until a block kind exists, and the cost of it not existing is paid by whoever has to explain why somebody was excluded.
- **There is no longer any way to say "yes, really, this person".** The pin *was* that mechanism, and point 1 takes the capability away rather than relocating it. That is the intended trade and it is not free: a genuine case — a recipient an exclusion segment catches by accident, who has asked for exactly this mail — is now answerable only by editing the exclusion rule, which changes the audience for everybody. It also matters to [[ADR-142 — Autonomous Workflows and the Automation Boundary]] §7, whose three-tier precedence names the pin as the *"explicit, logged act"* that overrides soft suppression; see the Notes.
- **The number a manager reviewed is not necessarily the number that receives.** The audience re-resolves after approval, so a send review screen that shows a precise figure is showing an *as of now* figure that the send will recompute. Saying so is the honest version; presenting a count the system cannot honour is how a review screen becomes a thing managers stop reading.
- **Every document carrying the old rule must be corrected, or it will be read as current.** `backend/app/audience/service.py`'s docstring and inline comment, `[[Flow - Audience resolution]]` step 4, `[[audience]]`, `[[MOC - System Overview]]`, `docs/backlog.md`, the Jinja router and the template each state the 2026-07-26 precedence as fact. Documentation that disagrees with the code is worse than none, and the failure mode is specific: somebody reads *a pin is always included*, relies on it, and is wrong in the direction that sends mail.
- **Re-resolution is now paid on every send rather than on the sends that asked for it.** The consent subquery's cost grows with a recipient's history depth — [[ADR-169 — Operational Flows Are Sequenced Variants, Not a Canvas]] already books this per step for cycles — and removing `freeze` removes the only way an adopter had to not pay it. Judged correct, because the thing being bought is lawfulness, but it is a cost and not a saving.

## Notes

- **This is not a supersession and no ADR's status changes.** The rule reversed here was recorded on 2026-07-26 in `resolve_audience`'s docstring and repeated across four documentation pages, the Jinja router and a template. It appears in no ADR's Decision section, so there is nothing to mark `Superseded by ADR-176`. This repository has had exactly one supersession ever — [[ADR-165 — Core Scope Is Channel-Neutral Content Orchestration]] over ADR-001, on 2026-09-12 — and this is deliberately not a second.
- **[[ADR-142 — Autonomous Workflows and the Automation Boundary]] §7 names the mechanism point 1 takes away, and the conflict is real rather than verbal.** §7 makes recipient-level suppression *"soft and overridable by an explicit, logged act"* and identifies that act as *"the existing **pin** mechanism (`resolve_audience`'s `… ∪ pins`), now callable from outside"* — a website form firing *"this recipient must get the masterclass mail"* is its worked example. After point 1 a pin no longer overrides anything that is expressed as an exclude block. **§7 survives only if its soft-suppression tier is not an `AudienceRuleBlockDB` exclude block**, which is exactly the block kind point 3 says does not exist. §7 leaves the data model open by name, so nothing is broken today; what is now constrained is the answer, and the record that settles that data model must not reach for `kind="exclude"`.
- **[[ADR-052 — Delivery Layer Supports Multiple Audience Resolution Modes]] is not contradicted by point 4, despite its title.** Its Decision is about how an audience is *specified* — audience references, audience queries, explicit recipient lists — and says nothing about freezing or re-running one. The collision is in the word "mode", which `audience_resolution_mode` borrowed for an unrelated axis. Recorded because a reader who checks the title and not the Decision will conclude this record reverses that one, and it does not.
- **The Jinja router already describes the new order, in a comment, over code that does the old one.** `backend/app/frontend/router.py:3629-3631` explains the group detail count as *"rule blocks ∪ pins − excludes, consent-gated"*, which is point 1's formula and not what `resolve_audience` did when that line was written. It becomes correct on the day the resolver changes. Worth noting as a warning rather than as a convenience: two places stated the precedence and they did not agree, and nothing caught it.
- **Cluster 4 question 3 is what makes point 1 visible at the moment it matters**, and it is a return-shape change rather than new logic. `resolve_audience` already computes `include_ids`, `exclude_ids`, the pin set and the consent-dropped set, and returns only the final list. A manager who force-added four people and sees *− exclusion segments* learns that their add was overruled; a bare count cannot show that, which is why that gap and this decision belong to the same build. It also bears on [[ADR-093 — Audience Intelligence Is Derived, Not Authoritative]]: the arithmetic is derived and stays derived, and nothing here asks for resolution results to become durable.
- **No decision-log entry in `docs/playbook-strategy.md` stands behind this record yet.** Its log ends at 2026-09-19 — *"The approval surface shipped, and a person may use the JSON API"* — and the Manager Workflow interview's five clusters closed on 2026-09-21 through 2026-09-24 with no entry written. The source for this decision is the interview document and `docs/backlog.md`'s entry, both cited above; the playbook entry is owed and is logged as such rather than invented here.

## Addendum 2026-09-27 — point 5's default is removed; the trap it named was sprung

**Point 5 said the default should stay and it no longer does.** That point kept
`resolve_audience`'s `channel: str = DEFAULT_CHANNEL`, *"deliberately, for the
service's own convenience where an email audience is being previewed"*, while
naming it in the same breath as *"a trap for any caller displaying a number"*.
The parameter is now required and has no default.

**What changed is evidence, not opinion.** The trap this record described as a
hazard for screens was subsequently recorded as a failure that had already
happened: the [[Manager Workflow - design interview]] found the defaulted
channel to be the cause of a push send resolving to nobody. A caller that
forgot the argument did not display a misleading number — it silently
consent-gated a push audience on email and sent to no one, which is a
different and worse failure than the one point 5 anticipated.

**The reasoning point 5 applied to screens applies to callers.** *"A defaulted
channel on screen is always wrong"* is right, and the reason it is right —
consent is keyed `(recipient, brand, channel, purpose)`, so the channel decides
membership rather than delivery — does not stop at the screen. A convenience
default on a membership question is the same fail-open
[[ADR-160 — Channel Model and Composition]] point 5 refused for
`VariantDB.channel`, in the same words: harmless only while email is the only
channel.

**Nothing else in point 5 changes, and its substance is strengthened.** There
is still no channel-less count, no screen may show one, the channel still comes
from the variant when a send is planned, and how a group is presented with no
variant in hand is still left open. What is removed is the one mechanism by
which a caller could get a channel without choosing it.

**Points 1 and 4 of this record are accepted and not implemented**, verified
2026-09-27: `resolve_audience` still computes `(include − exclude) ∪ pins`, so
an exclude block still does not reach a hand-pinned recipient, and
`audience_resolution_mode` still defaults to `"freeze"` in both
`SendInstanceDB` and `prepare_send_from_audience`. That is recorded here rather
than left to be rediscovered, and it is tracked in `docs/backlog.md`.

## Addendum 2026-09-29 — points 1 and 4 are implemented, and point 1 has a hole this record did not anticipate

**Both points now exist in code**, five days after acceptance. The previous
addendum recorded them as accepted and unimplemented; that sentence is now
false and is left standing, because it was true when written and this record
says elsewhere that rewriting a dated statement to match a later fact is the
error it exists to prevent.

`resolve_audience` computes `((∪ include) ∪ pins) − (∪ exclude)`, and
`send_send_instance` reconciles against the audience group for every send
rather than only for the sends that asked. The docstring, the two Code pages
and the template heading that carried the 2026-07-26 rule are corrected;
`frontend/router.py:3629`'s comment became true without an edit, as the Notes
predicted.

**Point 4's build question is answered: the column is kept and the value is
refused.** Five rows read `"freeze"` because those sends *were* frozen — their
executions were fixed at plan time and that is what happened. Rewriting them
would edit history to agree with a decision taken afterwards, which is the same
move this record refuses for its own citations. Only the un-fired row was
backfilled (`backend/scripts/migrate_0021_freeze_is_history.py`). The column
therefore records **how a send was planned** and gates nothing, and
`prepare_send_from_audience` refuses `"freeze"` by name rather than dropping the
parameter, so a caller carrying the old value is told what changed instead of
being told that Python does not recognise a keyword.

**Point 1's guarantee is not yet complete, and the gap is not in the resolver.**
A rule block's criteria resolve through `find_by_criteria`, which ends in
`_deduplicate_by_address` and drops any recipient with no usable address.
Manual pins do not pass through that filter. So a recipient who is not
addressable can be pinned into a group and **no exclude block can remove them**
— and because that helper asks about *email* addressability whatever channel
was requested, a push-only recipient is returned by
`resolve_audience(db, group_id, "push")` despite an exclude block matching them.
Verified against the development database on 2026-09-29 and tracked as its own
bug. This is worth recording here rather than only in the queue: this record's
argument is that an exclusion is the safety, and an exclusion that silently
does not apply to part of a group is the failure it exists to prevent. The
precedence decided in point 1 is right and is implemented; what is incomplete
is the set the subtraction is applied to.

**A finding about the test suite, because it generalises.** The ADR-163 point 7
P0 regression test was protected by `audience_resolution_mode="freeze"` — its
docstring said so, and said a `"rerun"` send *"would filter the opt-out out by
accident, which is why the P0 hid for as long as it did"*. Point 4 removes that
protection, so the test was about to pass while testing nothing. It survives
because its fixture's send carries no `audience_group_id` and
`reconcile_executions_to_audience` returns early for such a send — which is
also the real case, since executions can be created without a group. **A
decision that makes a safety unconditional can disable the test that proved the
safety was needed**, and nothing about the decision announces that.

**Renaming is done.** The group-detail heading read *"Manually added — always
included"*; it now reads *"Manually added"* with a line saying an exclusion
rule still removes these people. The record's Negative called that not-optional
cleanup and it was right — a control that says *force* and can be overruled is
how a manager learns the precedence from a send that reached fewer people than
expected.

## Addendum 2026-10-06 — point 3's distinction gets wording, still not a schema

The audience editor now carries point 3's distinction in its wording
([[ADR-188 — Audience Rules Are Flat, and May Read Engagement History]] point 6).
The exclusion section is headed "Leave out" and says: "Leaves these people out
even if a rule or a hand-add includes them. People who opted out are never sent
to anyway: that's consent, not this list." The words "blocklist" and
"suppression" do not appear, so the editor does not invite anyone to keep a
legal opt-out list as an exclude block.

This is wording, not a model. Both kinds are still `kind="exclude"`, and point
3's statement that the schema cannot tell them apart stays true until the
suppression data model is decided (task-231, task-135).

ADR-188 point 5 also makes every "did not" condition an exclude block, so point
1 applies to it: a hand-added person who matches a "did not" condition is left
out. That is this record's principle applied, not an exception to it.

Nothing here changes the Decision section above.

## Addendum 2026-10-09 — a person's pick outranks the engine's pick of the same content, on a second axis

**What prompted it.** [[Variant Editor - design interview]] question 1.6,
resolved 2026-09-25, decided a precedence rule the user called *human beats
system*. The interview's list of owed ADR work named this record as its home:
*"probably an addendum rather than a record"*.
[[ADR-178 — Scope of the Correction, Not Location of the Manager]]'s Notes said
the addendum was still owed. It was never written. The build is task-220, which
depends on task-109. On 2026-10-09 the user decided this record must exist
before task-220 is built. This section records the rule. It does not change the
Decision above.

**The rule.** A variant may bind a content record by hand, and a decision slot
in the same variant may pick that same record for a recipient. When both
happen, the hand-bound module wins. The slot does not show that record to that
recipient a second time. The user:

> *"decision resolution rule — when rendering 'if contentid already in email
> manually selected, do not render module' (human beats system)"*

- "By hand" means a module instance bound to a content record
  (`content_record_id`). The other kind is a module bound to a decision slot
  (`decision_slot_id`). The CHECK at
  `backend/app/campaigns/db_models.py:111-113` stops one module holding both.
- The comparison is by content record, within one variant, per recipient. The
  hand-bound records are the same for every recipient. The slot's pick is not.
  So the collision happens for some recipients and not for others.
- Two hand-bound modules holding the same record are not something this rule
  decides. The same question allowed manual duplicates, with a note in the
  composer. Only a person's pick against the engine's pick is ranked.

**How it relates to point 2, and how it differs.** The two rules sit on
different axes.

- **Point 2 ranks by polarity.** A decision that refuses outranks one that
  admits, whoever made either. Point 2's wording is *"Shouldn't get it by human
  beats Should get it by system/human"*. The admitting side may be a person or
  the system, and it loses either way. The word "human" there describes the
  refusal. It is not a ranking of people over machines.
- **This rule ranks by author, between two positives.** A person's choice and
  the engine's choice point at the same content. Neither refuses anything. The
  person's choice wins.

The interview said: *"Different axis, no conflict, and both can hold at once."*
Neither rule implies the other. This rule decides only between two positives.
Where one side refuses, point 2 decides, as written.

This is said out loud because a reader will meet "the manager's pick wins" next
to point 1's "the manager's pin loses" and suspect one of them is wrong. Both
stand. A pin is a positive that meets a negative, so it loses on point 2's
axis. A hand binding that meets a slot's pick meets another positive, so it wins
on this one.

**It does not mean "a person always wins".** Two other rules have a person's
act give way, and neither contradicts this one.

- Point 1 above: an exclusion removes a hand-pinned recipient. That is polarity.
- [[ADR-186 — In the Composer an Override Is the Default and a Catalogue Edit Is Explicit]]
  point 5, carried from ADR-178 point 5: a module bound to a decision slot is
  never overridden. ADR-178's Notes put that on a different axis from this
  record too. It is not about which of two instructions wins. It is about a
  capability that may not be used at all, because using it defeats the slot.

**What exists today.** Nothing applies the rule. Re-checked 2026-10-09 against
task-220's citations of 2026-09-27, whose line numbers have drifted.
`resolve_content_for_module` (`backend/app/rendering/service.py:646`) reads only
its own module. The render loop calls `render_module` (`:159`) without the
variant's hand-bound records. The composer preview's `module_states` (`:768`)
resolves each module the same way. The only guard is the CHECK above. It works
inside one module and compares nothing across modules.

**Open points.** The sources agree on the precedence. On what follows from it,
they disagree or say nothing. These are left open here, for the user to decide
before task-220 is built.

1. **What the slot shows instead: nothing, or its next pick.** The interview
   resolved the collision by hiding the module, reusing
   [[ADR-086 — Decision Slots Fail Gracefully]]: *"a slot with nothing to show
   — the same outcome as a slot that resolved to nothing, reached by a
   different route."* It kept the ranked queue for a different case: several
   slots in one email picking the same record. task-220 says otherwise: *"when
   a slot's pick is already bound by hand, the next pick comes from the ranked
   queue"* that task-109 builds. These are two behaviours. Hiding needs no
   queue. The next pick needs task-109 first.
2. **A slot that shows several records** (`max_results` above 1, task-109)
   **where one of them is bound by hand.** The user's words, *"do not render
   module"*, were given for a slot with one pick. Whether the whole module
   hides, or only that record drops or is replaced, was not discussed.
3. **How a hidden slot counts after ADR-086's 2026-10-08 addendum**, if the
   answer to point 1 is to hide. That addendum came after the interview. Its
   per-send option "Don't send if no slot resolved" skips a recipient whose
   slots all came up empty. A slot that hid because a person already chose its
   pick did find something. Whether it counts as resolved for that option, and
   what `exclusion_reason` says if it decides a skip, is not settled. Related:
   the playbook's 2026-09-27 entry states as a rule that *the system tried and
   found nothing* is not *nobody tried*, and the two must not look alike. A
   slot hidden because a person already chose its pick is a third case.
   Whether the composer preview and the send record show it apart from "found
   nothing" is not decided.

**No decision-log entry stands behind this addendum.** The 2026-09-27 entry in
`docs/playbook-strategy.md` for the Variant Editor interview does not mention
question 1.6 or this rule. Its 2026-09-24 entry quotes point 2's *"shouldn't get
it by human beats should get it by system/human"*, which is the polarity rule,
not this one. The sources here are the interview record and task-220. A log
entry is owed. It is not written here.

Nothing here changes the Decision section above.

**Decided later on 2026-10-09 (open point 1):** the slot takes its next pick.
The user decided this in the interview review. When a decision slot's pick for
a recipient is a content record already bound by hand in the same variant, the
slot takes its next pick from its ranked candidates. The reader still gets a
personalised piece, and the layout keeps its shape. This is what task-220's
description said. The interview's answer, hiding the slot's module by reusing
[[ADR-086 — Decision Slots Fail Gracefully]], is not taken. So task-220 depends
on task-109 being built first: a decision resolution that can hold more than
one pick, which is the ranked queue. When the slot has no other candidate, it
resolves nothing, and the existing handling of an unresolved slot applies, as
set by ADR-086 and its 2026-10-08 addendum. Open points 2 and 3 were not
decided. What follows is how they read under this decision, as input to
task-220's final-design pass, and it is not a decision. For point 2, the
natural reading is that the hand-bound record is skipped and the slot fills
from further down its ranking. For point 3, a slot only stands aside when it
runs out of candidates, which is the ordinary unresolved case, so the separate
third case largely dissolves.

## Addendum 2026-10-11 — open points 2 and 3 are settled while building task-220

**What prompted it.** task-220, built on 2026-10-11. It depended on task-109,
done the same day: a slot now shows up to 1–5 ranked picks, and a later slot
passes over what an earlier slot shows
([[ADR-084 — Decision Slots May Resolve One or Multiple Content Records]],
addendum 2026-10-11, point 3). The 2026-10-09 addendum above left its open
points 2 and 3 for task-220's final-design pass. The user settled them on
2026-10-11. Nothing here changes the Decision section above.

**Point 2: a slot with several picks, where one is bound by hand.** The
hand-bound record is passed over, and the slot still fills up to its number
from further down its ranking. This is the reading the 2026-10-09 addendum
gave, and it is the same behaviour as task-109's rule between slots.

**How it works.** At send, for each recipient, every record bound by hand
anywhere in the variant (frame modules of kind content) is put in the "already
shown" set before any slot resolves. Its position does not matter: human beats
system regardless of order. Slots then resolve in module order and add their
picks to the same set. In code this is the send loop's `shown` set in
`backend/app/delivery/service.py`, passed as
`execute_decision_slot(..., exclude=...)`. Two hand-bound modules holding the
same record are still allowed ([[Variant Editor - design interview]] question
1.6).

**Point 3: how a slot that stood aside counts.** Answered by a correction of
the per-send switch, recorded in
[[ADR-086 — Decision Slots Fail Gracefully]]'s addendum of 2026-10-11 (the
switch comes from task-228). A record picked by hand means the email has
content, so it is sent. The switch now skips a recipient only when no content
record shows at all. A slot that gave way to a hand-bound record therefore
cannot be the reason a recipient is skipped.

**Limitation.** Previews make no new picks. A preview without a recipient can
still show a hand-bound record again in a global slot. The rule holds at send.

No decision-log entry in `docs/playbook-strategy.md` stands behind this
addendum.

## Addendum 2026-12-25 — the two kinds of exclusion can be told apart

[[ADR-208 — A Pause Is an Event on the Person, With a Reason Code]] settles what point 3 described as not expressible. A legal block is a `source_block` entry on the person and cannot be overridden in an audience. Exclude rules in an audience stay editorial, so there is still no second rule kind. Point 2 is unchanged: the refusal wins.

Nothing above changes, and nothing is built.

## Related ADRs

### Depends On
- [[ADR-052 — Delivery Layer Supports Multiple Audience Resolution Modes]]
- [[ADR-093 — Audience Intelligence Is Derived, Not Authoritative]]
- [[ADR-142 — Autonomous Workflows and the Automation Boundary]]
- [[ADR-163 — Per-Channel Consent and Addressability]]
- [[ADR-169 — Operational Flows Are Sequenced Variants, Not a Canvas]]

### Referenced By
- [[ADR-208 — A Pause Is an Event on the Person, With a Reason Code]]
