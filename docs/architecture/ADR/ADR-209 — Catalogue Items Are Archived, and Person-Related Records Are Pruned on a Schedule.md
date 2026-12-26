---
type: adr
status: accepted
topic:
  - architecture
  - privacy
  - content
  - delivery
  - data-model
  - governance
created: 2026-12-25
modified: 2026-12-26
source:
  - "Decided by the user in a chat session, 2026-12-25, question by question (task-136, task-117)"
  - "The principle for the catalogue was stated by the user on 2026-09-27 (task-117)"
depends_on:
  - "[[ADR-132 — Signal Layer Implementation Event-Sourced Contributions with Decay-on-Read]]"
  - "[[ADR-153 — Audit and Accountability]]"
  - "[[ADR-154 — Erasure and Retention]]"
  - "[[ADR-183 — A Snapshot Freezes the Composition and Every Delivery Records What It Got]]"
  - "[[ADR-191 — Unsubscribe Is a Per-Message Token, a Confirm Page and One-Click]]"
  - "[[ADR-197 — Images Are Brand Assets, Served Publicly From an Unguessable Path]]"
---

## Status
Accepted

## Context

**Two questions look like one and have opposite answers.** What happens to an item in the catalogue when somebody deletes it (task-117)? And how long are records about people kept (task-136)? The first should never lose anything. The second should not keep everything.

**The catalogue.** The user stated the principle on 2026-09-27: *"delete = hide from picker; similar as no deletion on content records or categories for example as those are woven into the affinity profiles (deleting would mean we can't interpret it)"*. An image is still fetched by emails sent months ago. A content record and a category give meaning to a person's interest profile.

**The records.** [[ADR-154 — Erasure and Retention]] leaves the periods to each company and says the architecture owes a clean-up mechanism. None exists for these records, so they only grow.

**What the code does today** (read on 2026-12-25, not run).

- **A content record can be deleted for good.** `delete_content_record` (`backend/app/content/service.py:1256-1355`) refuses when decision resolutions or overrides point at the record. Otherwise it deletes. With `force` it also deletes category assignments and versions, and empties the modules that used the record.
- **A category can always be deleted with `force`.** `delete_category` (`backend/app/content/service.py:1358-1404`) removes its assignments and its links to other categories. It does not look at the interest signals, although `SignalContributionDB.category_id` is a foreign key to the category (`backend/app/recipients/db_models.py:204`).
- **An image is already only hidden.** `hide` (`backend/app/assets/service.py:118-124`) takes it out of the picker, and it is served as before.
- **A content record can already be set inactive** (`CONTENT_STATUSES`, `backend/app/content/service.py:108`).
- **An unsubscribe link needs three rows:** the delivery execution, its send and the brand (`message_for`, `backend/app/subscriptions/service.py:69-80`). If the execution is pruned, the link stops working.

**Options the user was offered and did not choose.**

- *Real deletion for items that were never used.*
- *A clean-up that is off by default.*
- *A clean-up that only runs by hand.*

## Decision

### Decided by the user, 2026-12-25

**1. Content records, categories and images are never hard-deleted.**

- **Delete means:** no longer selectable, still resolvable.
- **So old emails and interest profiles keep working.**
- **Erasing a person is separate** (ADR-154).

**2. A daily clean-up removes old records about people's mail.**

- **It covers three kinds of data:** sends; engagement events (opens and clicks); login and integration-authentication failure records.
- **Each kind has its own period,** and each period is a setting per installation.
- **The default is 24 months.** The session suggested that figure and the user accepted it. It is not a legal figure. It goes to legal review before go-live.

**3. Unsubscribe links in old mail keep working despite the clean-up.**

**4. Personal texts in delivery records are always cleared on erasure.**

- **This holds even where a company keeps history under the internal identifier,** which is ADR-154's documented variation.
- **The old email can then only be rebuilt without those texts.**

ADR-154's addendum of 2026-12-25 records the same.

### Proposed by the session, not confirmed by the user

**5. The data an unsubscribe link needs has a longer period of its own.** It is kept apart from the send's period. Its length is not decided.

**6. An archived category stops contributing to new scoring.** The influence it already has fades with the normal decay. This is an earlier leaning in task-136, not a decision.

## Consequences

### Positive

- **Old emails and interest profiles stay readable,** because what they point at is never gone.
- **One rule for the whole catalogue.** A new table does not have to work it out again.
- **Records about people no longer grow without end,** and a company can say how long it keeps them.
- **Each company sets its own periods,** as ADR-154 asks.
- **A name does not survive an erasure inside a delivery record.**

### Negative

- **The catalogue only grows.** Storage for images does too, as ADR-197 already accepts.
- **A mistake stays.** A record created by accident can be hidden, not removed. Personal data typed into a content record is not covered by erasing a person either.
- **Past figures shrink.** Campaign results are computed when read, so a pruned send loses its numbers ([[ADR-196 — Reporting Is the Campaign's Results Section; Analysis Belongs in the Adopter's Tools]]).
- **What a person received can no longer be shown** once the send is pruned.
- **Pruning is on by default.** An installation that wants to keep longer has to say so before the first run removes data.
- **The unsubscribe data outlives the send.** It still leads to a person, so it is a small exception to the clean-up.
- **24 months may turn out wrong** in the legal review.

## Notes

- **Accepted by the user on 2026-12-25. Nothing is built.** A final-design pass comes first.
- **A build task has to replace the two delete functions named in Context.** Their API routes and the old server-rendered forms call them, so both change. Images already follow point 1.
- **The unsubscribe period.** [[ADR-191 — Unsubscribe Is a Per-Message Token, a Confirm Page and One-Click]]'s addendum of 2026-10-09 requires a minimum period for the lookup. It rejects the promise of a table that is never pruned. So point 3 does not mean "forever". It needs a figure, and that figure is open. The same addendum says the token itself never expires, which stands.
- **Retained consent proof is not pruned by this.** ADR-154 point 6 keeps it. A consent event points at the delivery it came through, and that pointer is emptied when the delivery goes (`backend/app/recipients/db_models.py:79-81`).
- **An order matters when pruning.** Interest signals can point at an engagement event, and engagement events point at a delivery execution (`backend/app/recipients/db_models.py:235`, `backend/app/insight/db_models.py:14-19`). The build must handle these links, or the clean-up fails.
- **The fatigue rule needs its data.** [[ADR-142 — Autonomous Workflows and the Automation Boundary]] point 9 says its window must fit inside the retention period.
- **The demo reset is unaffected.** ADR-197's addendum of 2026-10-17 lets an explicit command on a demo or development database empty the library. The product and its API never delete.
- **Content blocks have their own rule.** A developer archives a block by moving its files ([[ADR-207 — The Standard Package Ships Three Content Blocks as Worked Examples]], addendum 2026-12-24).
- **Login failures.** The integration failures are the table `integration_auth_failures`. The sign-in rate-limit counters are already pruned on write, and task-136 calls them limits, not evidence. Which records count as login failures is for the final-design pass.
- **Not decided here.**
  - How long the unsubscribe data is kept, and in which form.
  - Snapshots and decision resolutions: whether and when they are pruned.
  - Interest signals. [[ADR-132 — Signal Layer Implementation Event-Sourced Contributions with Decay-on-Read]] asks for a bounded window and an export, without a figure.
  - The audit log. [[ADR-153 — Audit and Accountability]] left its retention to task-136, and this record does not settle it.
  - The pause log of [[ADR-208 — A Pause Is an Event on the Person, With a Reason Code]], the consent sync log, and provider events that matched no delivery.
  - Whether totals are saved before sends are pruned, so old campaign figures survive. ADR-196 asks for that decision together with this one.
  - From which date the period counts, and whether a period can be set to "never".
  - Whether an archived item can be brought back, and what campaigns, variants and audiences do. Point 1 names only content records, categories and images.
  - What erasure does to unsubscribe links. ADR-191 left that open.
- **Decision log:** `docs/playbook-strategy.md` §5, entry of 2026-12-25, point 2.

## Addendum 2026-12-26 — campaign totals are saved first, and the unsubscribe record lasts as long as the person

Decided by the user on 2026-12-26, in answer to questions this record had left open.

**1. Totals are saved before sends are removed.** They are sent, delivered, clicks and unique clickers, per variant and per campaign, and hold no data about people. Clicks per link are not saved, so that detail goes with the sends. Saving totals per link as well, or saving nothing, was offered and not chosen.

**2. The unsubscribe record is kept as long as the person is in the system.** It holds only what the link needs: the token, the person, the brand and the channel. It goes when the person is erased. A company can set a shorter period. Fixed periods of three or five years were offered and not chosen. This replaces the proposal in point 5, which left the length open.

**3. The pause log goes with the person on erasure** ([[ADR-208 — A Pause Is an Event on the Person, With a Reason Code]], addendum 2026-12-26). Whether the daily clean-up also prunes it is still not decided.

**Consequences.**

- *Positive:* old campaigns keep their headline figures, and nobody who can still get mail meets a dead unsubscribe link because of the clean-up.
- *Negative:* a saved total cannot be broken down or recalculated later. A company that shortens the unsubscribe period brings dead links back.

**For the final-design pass:** totals must be saved in the same step that removes the sends, so none are lost or counted twice. A person erased before that step is missing from the total, as [[ADR-154 — Erasure and Retention]] already accepts.

This closes three items under "Not decided here" in Notes: how long the unsubscribe data is kept and in which form, whether totals are saved, and what erasure does to unsubscribe links. The length still goes to legal review. Nothing is built.

## Addendum 2026-12-26 — an open or click goes with its send, even when it is recent

Decided by the user on 2026-12-26, prompted by Codex's review note doc-48.

**An engagement event is removed together with the send it belongs to, even if the event itself is recent.** Every event requires a delivery execution, and that requires a send, so a send cannot be removed while an event points at it. This settles how the separate periods in point 2 meet: an event's own period can only end it earlier. Keeping an emptied send as a shell for as long as a recent event needs it was offered and not chosen.

**What stays:** the interest the click produced, the saved campaign totals with that click included, and the unsubscribe record. The interest is a row of its own (`signal_contributions`) with its own date and category. Its link to the event is emptied, and it keeps fading as usual.

**What is lost:** audience rules such as "clicked in the last 90 days" no longer see that click. The category graph no longer counts it in the link between two topics (`backend/app/insight/graph.py`).

**Proposed by the session with the question, and not objected to:**

- A setting that keeps events longer than their sends is refused, with the reason.
- A click that arrives after its send is gone is not recorded as an engagement event.

**For the final-design pass:** today a provider event that matches no delivery is put in quarantine, because [[ADR-129 — Correlate Provider Events to Delivery Executions]] says it must not be silently discarded. A late click would land there. How the two rules meet is not decided.

Nothing is built (task-438).

## Related ADRs

### Depends On
- [[ADR-132 — Signal Layer Implementation Event-Sourced Contributions with Decay-on-Read]] — interest profiles are built on categories, and decay.
- [[ADR-153 — Audit and Accountability]] — left audit retention to task-136.
- [[ADR-154 — Erasure and Retention]] — erasure, the retained consent proof, and periods as each company's choice.
- [[ADR-183 — A Snapshot Freezes the Composition and Every Delivery Records What It Got]] — the delivery record, and rebuilding an old email.
- [[ADR-191 — Unsubscribe Is a Per-Message Token, a Confirm Page and One-Click]] — the lookup that must survive the clean-up.
- [[ADR-197 — Images Are Brand Assets, Served Publicly From an Unguessable Path]] — images are already hidden, never deleted.

### Related
- [[ADR-142 — Autonomous Workflows and the Automation Boundary]] — the fatigue window.
- [[ADR-196 — Reporting Is the Campaign's Results Section; Analysis Belongs in the Adopter's Tools]] — figures that shrink with pruning.
- [[ADR-207 — The Standard Package Ships Three Content Blocks as Worked Examples]] — archiving a content block.
- [[ADR-208 — A Pause Is an Event on the Person, With a Reason Code]] — another log about a person.
