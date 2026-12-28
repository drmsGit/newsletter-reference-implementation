---
type: adr
status: accepted
topic:
  - architecture
  - delivery
  - provider
  - operations
created: 2026-12-26
modified: 2026-12-27
source:
  - "[[Send Engine - final design pass]] (task-127), decided by the user on 2026-12-26, one question at a time"
depends_on:
  - "[[ADR-095 — Use Send Instances for Technical Execution Tracking]]"
  - "[[ADR-101 — Provider Capabilities Are Explicit]]"
  - "[[ADR-142 — Autonomous Workflows and the Automation Boundary]]"
  - "[[ADR-153 — Audit and Accountability]]"
  - "[[ADR-161 — Channel Execution Shapes]]"
  - "[[ADR-163 — Per-Channel Consent and Addressability]]"
  - "[[ADR-176 — A Negative Decision Outranks a Positive One]]"
  - "[[ADR-183 — A Snapshot Freezes the Composition and Every Delivery Records What It Got]]"
  - "[[ADR-192 — A Stranded Send Is Flagged, and a Person Releases It]]"
  - "[[ADR-201 — An Adopter's Setup Session Changes Only the Installation's Seams]]"
---

## Status
Accepted

**Nothing in this record is built yet.** Until it is, a send runs as the Context describes.

## Context

**A send runs inside the request that starts it, one person after another.** `send_send_instance` in `backend/app/delivery/service.py` prepares each mail, calls the provider once and saves, then takes the next person. The caller waits until the last one is done.

**That does not fit the audiences companies have.** The user expects 100,000 to 500,000 people as the normal case, and the pilot client has over a million. The project's own installation starts small, on the smallest server. One engine has to serve all three.

**The measurements are in task-127's notes.** In short, for one million people on the smallest server considered (4 shared cores):

- Today's code would take about 3.5 days, with an assumed 200 ms per provider call.
- Parallel sending in batches, with the avoidable work removed, would take about 3.25 hours (range 2.3 to 5.5). On 8 dedicated cores it would take about 1.25 hours.
- Planning and the checks load the whole audience into memory. For a million people that is about 6 GB, by extrapolation.

These are estimates. They were measured on a laptop and converted by published processor scores. No real server was measured.

**The consent check has a gap that grows with the size of the send.** The gate of [[ADR-163 — Per-Channel Consent and Addressability]] point 7 runs once, before the loop starts. In a send that takes an hour, someone who opts out after the start is still mailed.

**Options that were not taken:**

- **Preparing the mails before the send time.** Only the hand-over would remain at send time, so the provider would set the speed. It would mean storing finished personal HTML, which [[ADR-183 — A Snapshot Freezes the Composition and Every Delivery Records What It Got]] dropped, and fixing the picks before the audience is resolved ([[ADR-176 — A Negative Decision Outranks a Positive One]] point 4). It is only worth that for a large audience that must be reached in under 30 minutes. For everyone else, a faster server is the answer.
- **Redis or another queue product.** The work is a few thousand portions per send, not millions of jobs. Every installation already runs and backs up PostgreSQL.
- **A separate direct path for small sends.** It would be a second path with its own behaviour to keep correct.

## Decision

**1. Starting a send queues it.**

- **Everything that can refuse a send is checked first,** and a refusal is given at once, as today.
- **Then the send is queued and the caller gets "accepted".** Accepted never means sent.
- **The send itself is the one place for progress and outcome:** waiting, sending (how many of how many), stopped, sent, partly failed, failed.
- **An approval is complete when the send is accepted.**
- **The audit gets two entries:** one at the start, with who started it, and one at the end, with the outcome.
- **Every send takes this path,** small ones too.

**2. Separate worker processes do the sending.** They run from the same image as the app. How many run is a setting.

**3. The queue is a table in PostgreSQL.** No new component is added.

**4. A send is worked off in portions.** The audience is resolved when the send goes out, not when it is planned, and is split into portions. For each portion a worker:

1. checks consent and exclusions,
2. prepares the mails,
3. records the people as "sending" and commits,
4. hands the mails to the provider,
5. records the results.

An opt-out during a long send therefore counts for every portion not yet checked.

**Requirement: two people with the same address get one mail, even when they are in different portions.** Today's gate finds duplicates because it sees the whole audience at once (`backend/app/delivery/exclusion.py`). A check inside one portion is not enough.

**5. Mails are prepared when the send starts, not beforehand.** Finished personal HTML is not stored. Preparing beforehand is described in the guide for companies, as a change to the core.

**6. Mails go to the provider in batches where its adapter supports that,** and one at a time where it does not.

- **The adapter states three things:** its batch size, its rate limit, and whether a repeated call with the same unique key is safe. The workers share the rate limit.
- **When a call gets no answer** and a repeat is safe, the worker repeats the identical call a few times.
- **When a repeat is not safe, or still no answer comes,** the people in that batch are "uncertain" and are not mailed again.

**7. Another worker takes over by itself when one dies.** A worker holds a database lock on its portion. When its database connection ends, PostgreSQL releases the lock and another worker takes the portion.

- Whoever was sent to stays sent.
- Whoever was being handed over becomes "uncertain".
- The rest are sent.

**Requirement: a worker that has lost its lock must not go on.** It has to save before each hand-over, and that save must fail once the connection holding the lock is gone. Silently opening a new connection and continuing would break this.

**8. A running send can be stopped and continued.**

- **A person who may start a send may stop it.** Each worker finishes the batch it is handing over, then nothing more goes out. The send reads "stopped", with how many were reached.
- **A person may continue it or leave it.** Continuing checks audience and consent again, and skips everyone already sent to and everyone "uncertain".
- **The content cannot change in between.** What was approved is what is sent (ADR-183). A corrected mail is a new send.
- **Stopping and continuing are both audited.**

**9. What a company may change.**

- **Settings:** the number of workers, the highest speed in mails per hour, and the largest allowed audience.
- **The server:** more cores, or workers on a second server with the same database.
- **The provider adapter,** which an installation may write itself.
- **Not the engine.** The send path is core ([[ADR-201 — An Adopter's Setup Session Changes Only the Installation's Seams]] point 2). Consent right before the hand-over, nobody mailed twice, and a record of what each person got always hold.

The present send cap of 1000 people is a working default. It is not the one to ship. Each company sets its own.

## Consequences

### Positive

- **Large audiences become possible,** and memory use no longer has to grow with the audience.
- **An opt-out during a long send is respected,** up to the check of that person's portion.
- **The website and the manager no longer share a process with the send.**
- **A dead worker needs no person.** The send goes on by itself.
- **A mistake noticed during a send can be stopped.**
- **One engine for every size.** A company grows by settings and server, not by other code.

### Negative

- **One more process to run and watch.** If no worker runs, sends are accepted and then wait.
- **Callers must read the outcome separately.** "Accepted" says nothing about delivery. The scheduler, integrations and the approval screen all have to learn this.
- **One lost answer can concern a whole batch,** up to 100 people with Resend and 500 with Postmark. Today it concerns one person.
- **One more state, "stopped",** which every screen and caller has to know.
- **A small gap in the consent check remains:** between a portion's check and its hand-over.
- **Takeover is not always immediate.** If a server vanishes without closing its connections, PostgreSQL notices only after its own network timeout.
- **The speeds are estimates** converted from a laptop. They have to be measured on a real server before anyone promises them.
- **A faster server does not raise the provider's limits,** nor what a new sending domain may send.

## Notes

- **Not a supersession.** Four records get a dated addendum on 2026-12-26: [[ADR-142 — Autonomous Workflows and the Automation Boundary]], [[ADR-161 — Channel Execution Shapes]], [[ADR-163 — Per-Channel Consent and Addressability]] and [[ADR-192 — A Stranded Send Is Flagged, and a Person Releases It]].
- **Point 6 narrows a rule in the decision log.** The 2026-10-09 entry "A provider timeout counts as 'maybe sent'" says such a mail is never resent. An identical repeat under the same key is now allowed where the provider recognises it. Everywhere else the rule stands.
- **Provider facts, looked up on 2026-12-26.** Resend accepts a unique key on batch calls for 24 hours. The same key with the same content returns the first answer and sends nothing again. Postmark's API pages mention no such key.
- **The guide for companies** is `docs/how-to-choose-your-send-engine.md`. It starts from the largest audience and names the cases that can cause trouble.
- **Left to the final-design pass before the build:**
  - **How "accepted" differs from "held for approval".** A held machine send already answers 202 today.
  - **What happens when the audience changes between acceptance and resolution:** it may be empty, or above the send cap or an integration's unattended ceiling ([[ADR-166 — Inbound Machine Callers Are Authenticated Principals]]).
  - **Where today's outcome `no_recipients` goes.** The list in point 1 does not name it.
  - **How many people are marked "sending" at once when the adapter sends one at a time.** Marking a whole portion would make all of them "uncertain" after a crash, although most were never handed over.
  - **How a waiting send is noticed when no worker runs.** ADR-192's flag only looks at sends in `sending`.
  - **Whether these workers also run the CRM outbox** of [[ADR-202 — The CRM Sits Behind an Adapter Contract, Called Through an Outbox]], which needs a background worker too.
- **Left out at first:** a speed for a single send, such as "spread this one over two hours".
- **The business side** is in the decision log (`docs/playbook-strategy.md` §5, 2026-12-26). The build is split into the subtasks of task-127.

## Addendum 2026-12-26 — the queue and the worker as built (task-127.2)

Prompted by the build of the queue, the portions and the worker process. It answers the points the Notes left to the final-design pass. The user decided the first three points below; the rest come from the final-design pass. The line under Status, "Nothing in this record is built yet", no longer holds for this part. Batches (task-127.3), stopping and continuing (task-127.4) and system emails (task-127.10) are not built.

**Decided by the user**

- **The audience grew over a limit between acceptance and start: nobody is mailed.** The worker counts again before the first mail.
  - Over the company's limit, the send fails and shows the reason.
  - Over an integration's unattended ceiling, it is held and waits for a person's approval ([[ADR-166 — Inbound Machine Callers Are Authenticated Principals]]).
- **A system email will report four events:** a send that did not go out, one waiting for approval, one that stands still, and one that ended with errors. It goes to everyone who may start sends for the brand. Not built yet (task-127.10).
- **Sends run alongside each other, without priorities.** Workers alternate between the running sends, a portion at a time, so a small send does not wait for a large one to end. A company that regularly runs large sends in parallel raises its number of workers.

**What a caller sees**

- **"Accepted" is HTTP 202 with `status` `queued`.** "Held for approval" stays HTTP 202, with `status` `pending_approval` and its own fields. Callers tell them apart by `status`, not by the code.
- **`no_recipients` stays an outcome of the send.** A worker sets it; it is not a refusal at acceptance.

**How a send is worked off**

- **One person at a time is marked "sending"** while adapters send one mail at a time. A crash leaves at most one person per worker "uncertain", not a whole portion. This refines point 4, step 3, until batches arrive (task-127.3).
- **A portion is 500 people.** The audience is resolved in slices of 10,000, so memory does not grow with it.
- **The same address in different portions gets one mail.** When a portion begins, its addresses are claimed for the send as a hash, and a unique index in the database lets only one person hold each.
  - The claim does not look at consent. An opted-out person's address still blocks its second holder, as the gate within one audience does.
  - The hash is personal data. The retention and erasure rules that came out of task-136 must cover it: [[ADR-209 — Catalogue Items Are Archived, and Person-Related Records Are Pruned on a Schedule]] and [[ADR-154 — Erasure and Retention]], built in task-438 and task-411.

**Locks, stopping a worker, and release**

- **The lock is a PostgreSQL advisory lock** on a connection the worker keeps. The worker refuses to go on over any other connection.
- **Workers need a direct database connection,** or a pooler in session mode. A pooler in transaction mode does not work.
- **A worker asked to stop** finishes the person in hand and gives its portion back.
- **A person can release a stranded send only while no worker holds it** ([[ADR-192 — A Stranded Send Is Flagged, and a Person Releases It]]).
- **Sends that were under way before this change are never picked up by a worker.**

**The CRM outbox**

- **These workers do not run the outbox** of [[ADR-202 — The CRM Sits Behind an Adapter Contract, Called Through an Outbox]]. It does not exist yet, and gets a process of its own when it is built.

**Still open**

- **A waiting send is not noticed when no worker runs,** until task-127.10 is built.

Nothing in the Decision text is edited.

## Addendum 2026-12-26 — send alerts as built (task-127.10)

Prompted by the build of the system emails for a send that needs a person. The user approved the plan on 2026-12-26. It closes "Still open" in the addendum above: a waiting send is now noticed when no worker runs. The mails themselves are in [[ADR-204 — System Mail Is Written in Code, Sent by the Platform and Kept on Its Own Sender]], addendum of the same day.

**Noting and mailing are apart**

- **Workers and approvals only write a note,** in the table `send_notices`, in the transaction they are in. The app mails the notes.
- **A mail problem therefore cannot stop or change a send,** and workers need no system-mail settings.
- **The app checks every minute while it runs,** one app process at a time (a PostgreSQL advisory lock).
- **This is a check for notices, not a scheduler.** It starts no send.

**What is reported**

- **A send that stands still,** once per incident. That is one of two cases:
  - No accepted send has moved for 10 minutes, so probably no worker is running.
  - One send has been quiet for the 30 minutes of [[ADR-192 — A Stranded Send Is Flagged, and a Person Releases It]] while others move.
- **A due send that is refused at its start,** once per reason. It stays scheduled, and before this it was only logged.
- **An integration's refused start.** A person's refused start is not reported, because they see it.
- **Several sends of one brand noted together make one mail** per kind of alert.

**What is not covered**

- **The app, the server, the database, the scheduler or the mail provider being down.** The alerts come from the platform, so they cannot report this. The guide `docs/how-to-choose-your-send-engine.md` lists what a monitoring service outside the server must watch.

**How long notices are kept**

- **A notice is kept with its send and is deleted with it** (a cascade in the database). The clean-up of task-438 therefore covers notices too, once it is built.

Nothing in the Decision text is edited.

## Addendum 2026-12-27 — three corrections after review tests (task-450, task-451, task-452)

Prompted by review tests that showed three defects in what was built. The user approved fixing them on 2026-12-27.

**Holding a send that outgrew an integration's limit (task-450)**

- **The send's status and the approval request are saved in one transaction.**
- **Before,** a worker that died between the two left a send that was neither under way nor waiting for a person.

**Alerts about an earlier run (task-451)**

- **Starting a send closes its older alerts that were not mailed yet.** A request waiting for approval is the exception: its alert ends with the decision.
- **Before,** people could get an alert about an earlier run after the send had gone well.

**Mails shared between people (task-452)**

A shared mail is built once and filled in per person. What each person got is still recorded by its hash ([[ADR-183 — A Snapshot Freezes the Composition and Every Delivery Records What It Got]]).

- **A mail is shared only if its templates just show the personal texts** ([[ADR-199 — Inline Personalisation Is a Brand's Expression Dictionary, Substituted After Escaping]]). The template's structure is read with Jinja's parser. Filling in a test value, the only check before, could not prove this.
- **Otherwise the mail is built for each person:** slower, always correct, and logged. This happens when a template compares a personal text, changes it with a filter, loops over it, uses a macro, or does something similar.
- **Leaving a place out when the text is empty stays shareable.**
- **A template that depends on the length of a text is now recognised too.** Before, it could be missed.
- **All shipped modules stay shareable.** A test pins this.

Nothing in the Decision text is edited.

## Addendum 2026-12-27 — batches as built (task-127.3)

Prompted by the build of point 6: mails now go to the provider in batches. The user approved the plan on 2026-12-27.

**What an adapter states**

- **`BatchSending` is a second interface beside `DeliveryProvider`** ([[ADR-161 — Channel Execution Shapes]] point 1). An adapter without it sends one mail at a time.
- **It states two things:** its batch size, and whether a repeated call with the same key is safe.
- **It does not state its rate limit as a number.** The provider's own answer "too fast" is followed. A highest speed shared by the workers stays with task-127.6. This narrows "states three things" in point 6.
- **Resend and the mock have it.** Web Push does not. A channel where one person has several addresses always goes one person at a time.

**Who is marked "sending", and the key**

- **Only the batch being handed over is marked "sending",** in one commit, never the portion. A crash leaves at most one batch per worker "uncertain". This replaces "one person at a time" in the addendum on the queue and the worker.
- **Right before marking, the state is asked again.** Someone another run has reached meanwhile is left out.
- **The key of a batch is new for every hand-over.** It only connects a call with its own repeats. A later run mails only people who were certainly not accepted, so it needs no old key.
- **Mails sent alone keep the key per person.**

**What each answer to a batch leads to**

- **No clear answer:** where a repeat is safe, the identical call is made up to three more times, then the people are "uncertain". Where it is not safe, they are "uncertain" at once.
- **One mail is not valid and the provider refuses the batch:** the mails go out one by one, and only that one fails.
- **Too fast, or no connection could be opened:** the worker waits as long as the provider says, or a second if it says nothing, and tries again. After at most five minutes of waiting, the people are "failed".
- **The allowance is used up, or the key to the provider is wrong:** "failed" at once.
- **After a lost answer, a later refusal proves nothing.** The first call may have been accepted, so the people are "uncertain".

**A single mail with Resend**

- **A server error (5xx) or a conflict (409) now counts as "uncertain" too.** Before, it was "failed" and relied on the key per person, which a later batch does not carry.

**Stopping a worker, and saving**

- **A worker asked to stop does not wait.** People who were certainly not accepted go back to open, and the next worker mails them.
- **Outcomes are saved per batch, not per person.** What is recorded for each person is unchanged ([[ADR-183 — A Snapshot Freezes the Composition and Every Delivery Records What It Got]]).

**The provider's allowance**

- **Decided by the user on 2026-12-27: the platform does not count a provider's allowance and does not warn before a send.** The guide `docs/how-to-choose-your-send-engine.md` says what providers do when it is used up.
- **It can be added when several companies ask,** on the model of the AI token limit.

**Not verified**

- **Batches were not tried with the real provider.** The Resend adapter is built from its documentation as read on 2026-12-27.

Nothing in the Decision text is edited.

## Addendum 2026-12-27 — stopping and continuing as built (task-127.4)

Prompted by the build of point 8: a person can stop a send and continue it. The user approved the plan on 2026-12-27.

**Stopping**

- **There are two states.** "Stopping" while workers finish the batch in hand, "stopped" once it has ended.
- **When no worker has the send, it is stopped at once.** Stopping therefore needs no worker.
- **Asking again is allowed, and ends a stop whose worker died.** The people that worker was handing over become "uncertain".
- **A waiting send can be stopped too, and one whose audience is being worked out.** Nobody is mailed in that run.
- **When nobody is left to mail after the last batch,** the send gets its usual outcome, not "stopped".
- **A stop is never overwritten.** The lock on the send's row decides when a stop meets the begin, the end or the way back to approval.

**What still goes out**

- **At most one call per worker.** On a channel where one person has several addresses, it is one person with all their addresses.
- **A lost answer is still cleared up with its repeats.** Otherwise a whole batch would be "uncertain" for nothing.
- **A provider that said "too fast" is not waited for,** unless an answer to the same batch was lost before.

**Continuing**

- **Continuing is the ordinary start.** People who joined the audience since are mailed, and those who failed are tried again.
- **The screen asks once before continuing,** because Continue stands where Stop was.

**Who may**

- **Only a person stops and continues.**
- **An integration that starts a stopping or stopped send is refused with 409,** without an approval request and without an alert. A scheduler's retry must not undo a stop made because of a mistake.
- **An approval that is already open may still be given by a person.** They are told that the send was stopped, and approving counts as continuing.

**What is recorded and shown**

- **The audit gets `send.stopped` and `send.continued`,** with the person. `send.finished` has the outcome and, for a stopped send, how many are left.
- **A stop sends no system email.** It was a person's own doing.
- **In the campaign overview a stopped send counts as ended,** because a person may leave it so.

**How many mails one call takes**

- **It can be lowered in code,** with `MAILS_PER_CALL` in `backend/app/delivery/handover.py`. The user asked for this on 2026-12-27. It never goes above what the provider accepts.
- **For a small audience this alone does not make stopping useful:** the send is over within seconds. A highest speed (task-127.6) is what gives a person time.

**A corrected mail**

- **The audience rule "received this send" offers every send that reached somebody,** also a stopped or partly failed one. Before, it offered only sends that ended as "sent", so the people a stopped send had reached could not be left out by it.

Nothing in the Decision text is edited.

## Addendum 2026-12-27 — progress and outcome as built (task-127.5)

Prompted by the build of the rest of point 1: a send shows how far it is and how it ended, and everything that read the old answer now follows. The user approved the plan on 2026-12-27.

**Progress**

- **While a send is queued, sending or stopping, its people are counted as they stand,** in the list and on the detail: sent, failed, excluded, and `left_count` (created or in hand). "Uncertain" counts as failed, as it does at the end.
- **Once it has ended, the stored numbers count.** Retention may later remove people's rows.
- **The database counts, in one grouped query per page.** No row per person is read. Measured with a million people on a development Mac: 56 ms per look, 707 ms before.
- **The screens ask every three seconds** while a send is under way.
- **The exclusions by stage count excluded people only.** Before, an uncertain delivery was counted there too.

**What the screens show**

- **One wording for each status,** on the delivery list, the delivery page and the send screen (`frontend/src/components/sendStatus.ts`).
- **The send screen follows the send it started,** with progress and Stop.
- **An approved request shows what became of the send and links to it.** The approval itself is complete when the send is accepted, as point 1 says.

**A scheduler's call (`process-due`)**

- **It no longer counts the audience of each due send.** It only queues what is due. For the same audience of a million, counting took 8.8 s and the call now takes 47 ms.
- **The worker compares the audience with the unattended ceiling** of the integration that started the send ([[ADR-166 — Inbound Machine Callers Are Authenticated Principals]]). It works out the audience before the first mail anyway. A send over the ceiling is held for a person.
  - At a ceiling of 0 every send is held, even an empty one.
  - A send without an audience group is checked too. Its size is the people planned, with those an earlier run failed to reach or excluded, because they are tried again. Before, the worker did not check this case, and a retry counted only people never attempted.
- **The call's answer lists a send that is over the ceiling for the first time among the started ones.** It turns up in approvals, with the email, once a worker has counted.
- **Later calls name it in `held_send_instance_ids`** and leave it alone while a request for it is open.
- **The audit then has a `send.fired` entry for a send that was held** before anybody was mailed.
- **A person running the call is not held,** as before.
- **Not changed: an integration that starts one send through the fire route** still has its audience counted within that request. With a very large audience that answer takes seconds.

**One provider answer**

- **When Resend accepts a single mail but its answer names no id, the person is "uncertain",** not "sent", as already in a batch. Codex found this (commit 4835b438).

**Not built**

- **An estimate of the time left.** It needs the highest speed of task-127.6 to be reliable.
- **Pushing updates to the screen.**

Nothing in the Decision text is edited.

## Addendum 2026-12-27 — the highest speed and the starting limit (task-127.6)

Prompted by the build of the highest speed in point 9, and by a decision of the user on 2026-12-27 about the limit of 1000 people. That decision changes one sentence of the Decision.

**The starting limit: this changes the Decision**

- **A new installation keeps the limit of 1000 people per send.** The Decision says that this number is a working default and "not the one to ship". That no longer holds.
- **The user's reason:** at the start a company connects its CRM and runs tests. That is the most critical moment for mailing the full database by mistake.
- **Settings says so,** with a notice, until an administrator has saved a limit. Any size counts, 1000 too.
- **A send over the limit carries the same explanation:** when planning is refused, on the send screen, and when the audience grew before the worker began.
- **Each company still sets its own limit,** once it trusts its setup.

**The highest speed**

- **It is one setting for the whole company, in mails per hour.** It is empty by default: then only the provider's own limit applies.
- **It is at least 60, one mail a minute.** Slower, a running send would look to the alerts like one that stands still.
- **All sends and all workers share it,** through one row in the new table `send_pace` (migration 0056). The row says when mails were last handed over, and how many.
- **A worker locks that row before each call.** If those mails' share of the time has passed at the speed set now, it takes its turn. Otherwise it waits. The database's clock counts.
- **A changed setting counts at once,** for a waiting worker too.
- **A crash holds nobody up.** At most the turn that worker had taken is lost.

**While a worker waits for its turn**

- **Nobody is marked "sending",** so waiting makes nobody "uncertain".
- **A person's stop ends the waiting,** and so does a worker being asked to stop.

**What the speed promises**

- **In any stretch of time, at most the speed's share plus one call.**
- **Not counted again:** a repeat of the same call after an unclear or "too fast" answer, and a batch the provider refused that is then sent one by one.
- **Each address counts** on a channel where one person has several.
- **Test mails and system mails do not count.**

**Smaller steps at a low speed**

- **Mails go out in about ten calls a minute at a low speed.** 100 mails a minute go out as 10 every six seconds. Below ten mails a minute it is one mail per call.
- **A worker hands its portion back after a minute,** and the rest of it is taken anew. Consent is checked when a portion is taken, and sends take turns by portion, so an opt-out counts and a small send gets its turn within about a minute, also when the speed is lowered while a send runs. The last call of that minute may still wait for its turn.
- **This is what gives a person time to stop a send to a small list,** as the addendum on stopping and continuing expected.

**What the screens show**

- **The send screen says before the start about how long the send takes** at that speed.
- **The progress says about how much time is left.** This was "not built" in the addendum on progress and outcome.
- **It takes longer when other sends run at the same time,** because they share the speed.

**Not built**

- **A speed for a single send,** as decided in the Notes.
- **A speed per channel or per provider.**

Nothing in the Decision text is edited.

## Addendum 2026-12-27 — measured (task-127.7)

Prompted by measuring the finished engine. One defect was found and fixed.

**How it was measured**

- **With the real workers and invented people,** by `backend/scripts/measure_send.py` through `docker/measure/compose.yml`. A stand-in provider answers a call of 100 mails after 0.2 seconds.
- **On 4 and 8 cores of a laptop** (Apple M4 Pro). No real server was available. The same command is run on the first install.
- **The figures and their conversion to servers live in the guide,** `docs/how-to-choose-your-send-engine.md`, not here.

**What it showed**

- **One million people took 14.5 minutes,** with one personalised item, 4 cores and 8 workers. That is 1,145 mails a second, and everyone was handed over exactly once.
- **Memory does not grow with the audience:** about 130 MB per worker, and under 400 MB for the database. The database grew by 1.7 GB on disk.
- **This confirms three choices:** portions, the queue in PostgreSQL, and mails shared between people.
- **With enough cores the provider's limit decides, not the platform.** Preparing mails beforehand stays unbuilt.
- **More workers than cores help, up to about twice as many,** because a worker waits for the provider part of its time. Beyond that it gets slower. The default stays 2.

**A defect found by measuring**

- **A send could slow itself down, by chance.** While it fills `decision_resolutions`, PostgreSQL's statistics about that table are out of date. PostgreSQL could then take the index on the slot alone and read everything the send had already chosen, for every person.
- **In the worst case a send to 100,000 people with three items each dropped to about a third of its speed.**
- **It is fixed in two places:**
  - The index on the slot alone is removed (migration 0057). `ix_decision_resolutions_slot_recipient` covers it. The model's comment had left this as a separate, measured decision.
  - The query for a set of picks now names the person (`backend/app/decision/sets.py`).
- **The rule from it: a table that a send fills has no index that a wider one covers.** `backend/tests/test_send_indexes.py` guards this.

**Not verified**

- **A real server, a real provider, and several large sends at once.**

Nothing in the Decision text is edited.

## Addendum 2026-12-27 — an address is looked at again right before the mail goes (task-460)

Prompted by a review finding, reproduced by tests. The user approved the fix on 2026-12-27.

**Before**

- **An address that changed while a portion ran was used unchecked and unclaimed.** The check and the claim happen when the portion begins. Addresses were read again per group of 100, but not compared.
- **One inbox could get two mails,** one of them meant for someone else. A browser that had changed hands or been turned off still got the earlier person's notification.

**Now**

- **Right before a call to the provider, the addresses of its people are read again.** Who is unchanged and active is handed over.
- **Anyone else stays unmailed for the moment,** and the rest of the call goes. Once the portion's other people are done, it is given back and taken anew, as with the highest speed. The whole check, consent included, and the claim then run again with the current addresses.
- **"Changed" means the address itself:** the email, or the push endpoint or token. Renewed keys of the same browser are not a change, and the current keys are used ([[ADR-205 — Web Push Is the First Push Provider, Taken In Server to Server and Expired Per Address]]).
- **A change counts at once,** no longer only from the next group of 100.

**What the new check leads to**

- **A corrected address** gets the mail.
- **An address someone else holds in this send** is excluded as a duplicate.
- **No address left** is excluded with the addressability reason.
- **Where one person has several addresses,** the remaining ones are still used. A reason is recorded only when the person gets nothing at all. A single device dropped before the hand-over is not recorded, just as one turned off before the send is not.

**What it costs**

- **One small query per call.** Measured on a send of 10,000 people: no difference beyond the variation between runs.
- **A person set aside is prepared twice,** so their slot picks are resolved twice.

**Left open**

- **A change while the provider is answering, or while a refused batch goes out one by one.** The addresses are read once, before the first call.
- **A change while a call waits after "too fast".** Task-461 covers that wait.
- **Someone already excluded as the second holder of an address stays excluded in this run,** even if the first holder moves away from it before being mailed.

The code is `_addresses_now` and `_hand_over_now` in `backend/app/delivery/service.py`; the tests are in `backend/tests/test_send_address_changes.py`.

Nothing in the Decision text is edited.

## Addendum 2026-12-27 — a check counts for about a minute (task-461)

Prompted by a review finding, reproduced by tests. The user decided the fix on 2026-12-27.

**Before**

- **Consent was checked when a portion was taken.** With a highest speed the portion was also given back after a minute, but only after a call. Without one, nothing limited how old a check could get.
- **Three waits could outlast it:**
  - A lowered speed. A call of 100 mails, charged at 60 an hour, is 100 minutes of waiting.
  - "Too fast" from the provider, up to five minutes.
  - Several workers sharing a very low speed, where one can wait several turns.

**Now**

- **Right before each call, a check older than a minute is made again,** with and without a highest speed. It covers the people of that call only: the gate, consent included, and their addresses.
- **The same is asked after each "too fast" wait,** and before each mail that goes out one by one.
- **Whoever may no longer be mailed is left out and stays open; the rest go.** The portion is taken anew afterwards, as in the task-460 addendum, and the full check records the reason.
- **The turn is kept,** so the slowest send still moves on.
- **A call with fewer people is another call** and gets a new key.
- **The five minutes of "too fast" are not started again** by a new check.
- **Where one person has several addresses** and may no longer be reached half way, the remaining addresses get nothing. What the earlier ones answered is recorded.

**The exception**

- **After a lost answer the repeat stays the identical call,** and nobody is taken out. The first call may have been accepted.

**What this changes in earlier addenda**

- **The highest speed:** the last call of the minute may still wait for its turn, but is then checked again.
- **Task-460, a change while a call waits after "too fast":** closed, for a check older than a minute.
- **Task-460, a refused batch sent one by one:** narrowed. A change is noticed once the check is a minute old.

**Deliberately unchanged**

- **A finished call is charged at the speed set now,** so the long wait after lowering a speed stays. That is what the company asked for.

**Left open**

- **A wait that ends while the check is under a minute old asks nothing.**

The code is `_Check`, `_no_longer` and `_hand_over_now` in `backend/app/delivery/service.py`, and `still` in `backend/app/delivery/handover.py`; the tests are in `backend/tests/test_send_long_waits.py`.

Nothing in the Decision text is edited.

## Addendum 2026-12-27 — a refused batch is saved person by person (task-462)

Prompted by a review finding, reproduced by tests. The user decided the fix on 2026-12-27.

**Before**

- **The whole batch stayed marked "sending" while its mails went out one by one,** and the outcomes were saved together at the end.
- **A crash in between left everyone "uncertain".** Those certainly not mailed never got the mail, and those who were mailed had the wrong record.

**Now**

- **A refusal proves that nobody was accepted, so everyone goes back to open,** in the same save that marks the first single mail.
- **Each person is marked right before their mail, and the outcome is saved right after it.** From that first save on, a crash leaves at most the one person being mailed "uncertain". Known outcomes stay, and the next worker mails the rest.
- **Someone left out or stopped while their single mail waited** is open again before the next mail goes.

**What this changes in the addendum on batches (task-127.3)**

- **"Outcomes are saved per batch, not per person" and "at most one batch per worker" uncertain after a crash** now hold only for a batch that was not refused.

**Unchanged**

- **After a lost answer to the batch, everybody in it stays "uncertain".** An uncertain person is never tried again.

**What it costs:** two small saves per single mail, only for a refused batch. Not measured.

The code is `alone` in `_hand_over_now` (`backend/app/delivery/service.py`) and in `backend/app/delivery/handover.py`; the tests are in `backend/tests/test_send_refused_batch.py`.

Nothing in the Decision text is edited.

## Related ADRs

### Depends On
- [[ADR-095 — Use Send Instances for Technical Execution Tracking]] — the send that carries progress and outcome.
- [[ADR-101 — Provider Capabilities Are Explicit]] — the adapter states batch size, rate limit and safe repeats.
- [[ADR-142 — Autonomous Workflows and the Automation Boundary]] — approving starts the send.
- [[ADR-153 — Audit and Accountability]] — the entries for start, stop, continue and end.
- [[ADR-161 — Channel Execution Shapes]] — the provider interfaces.
- [[ADR-163 — Per-Channel Consent and Addressability]] — the gate that runs per portion.
- [[ADR-176 — A Negative Decision Outranks a Positive One]] — the audience is resolved when the send goes out.
- [[ADR-183 — A Snapshot Freezes the Composition and Every Delivery Records What It Got]] — what is sent, and what is recorded per person.
- [[ADR-192 — A Stranded Send Is Flagged, and a Person Releases It]] — release by a person, for the cases takeover does not cover.
- [[ADR-201 — An Adopter's Setup Session Changes Only the Installation's Seams]] — the engine is core, the adapter is not.

### Related
- [[ADR-166 — Inbound Machine Callers Are Authenticated Principals]] — the unattended ceiling.
- [[ADR-202 — The CRM Sits Behind an Adapter Contract, Called Through an Outbox]] — the other background worker.
