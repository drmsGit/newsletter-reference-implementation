---
id: TASK-127
title: 'Send engine: large sends run in portions through a worker'
status: Done
assignee: []
created_date: '2026-09-27T13:57:00Z'
updated_date: '2026-12-27 13:55'
labels:
  - backend
dependencies: []
type: decision
ordinal: 200500
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
📋 **Bulk send: batching strategy + send-timing model — not designed yet, parked for later (don't answer now).** **Update 2026-08-07 (code review P2-04) — the review quantified the shape of the problem.** Per recipient the send path loads the recipient separately, executes every decision slot with its own queries and commits, renders HTML, makes **one blocking 15-second-timeout `httpx.post`**, and commits again. One worker thread can therefore sit occupied for a very long time, and a process restart leaves a half-sent batch with no idempotent recovery. The reviewer's recommendation matches the direction already sketched here and adds two pieces worth carrying into the design: move execution to a **worker/job boundary** rather than a request, and give retries **idempotent semantics** so a restart cannot double-send. Batch-loading recipients, reducing commits and bounded concurrency are the rest. Two linked open questions surfaced 2026-07-26 while reviewing the outbound Resend adapter (interview-prep Q8). **(1) Batching.** Today `send_send_instance` (`delivery/service.py:185-232`) does **one `provider.send()` call per recipient** in a serial synchronous loop (15s-timeout `httpx.post` each), so a real send is O(N × latency) wall-clock. This is fine at demo scale (~40 recipients) but doesn't scale. Open question: send per-recipient vs. in packages (e.g. batches of ~1000) — note that per-recipient rendering (decision-slot personalization, ADR-083) does **not** block batching, since Resend's batch endpoint (`POST /emails/batch`) accepts N *already-rendered* distinct emails; we'd render the batch then submit it as one call. Provider-capability-dependent (ADR-101) — not every provider has a batch API, so the `DeliveryProvider` contract would need an optional batch capability with a per-recipient fallback. Also relates to the async/concurrency direction (a bounded-concurrency `httpx.AsyncClient` is the other way to kill the O(N×latency) cost). **(2) Send timing — how do managers decide *when* a send goes out?** Range of models to think through, not decide now: (a) the classic fixed calendar slot a manager picks ("this Thursday 9:00"); (b) system-chosen optimal time per recipient (send-time optimization — the content is dynamic, so the *time* could be dynamic too); (c) a hybrid where **specific field/content types carry their own cadence** — e.g. a "news" module that must go "every Sunday" regardless of the recipient-optimal time, so a single send may have both fixed-cadence and dynamically-timed components. These interact: send-time-optimization implies many small per-recipient sends (favoring per-recipient calls or small batches), while a fixed calendar blast favors one large batch. No decision needed now — captured so batching and scheduling get designed together rather than separately. Source: user, 2026-07-26 (post-Resend-outbound, interview-prep Q8).
<!-- SECTION:DESCRIPTION:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
1. Draft and questions: docs/architecture/interview-prep/Send Engine - final design pass.md
2. Answer its six questions with the user, one at a time
3. New ADR for the engine, addenda where it touches ADR-161, ADR-192 and others (adr-author)
4. Write the guide for companies: choosing a send engine by largest audience
5. Split the build into tasks, each measured against the figures in the notes
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Migrated 2026-09-27 from `docs/backlog.md` line 455, section "Needs ADR", position 11 in that section (top = do next). The description is the original entry, verbatim.

2026-12-01: tier C (after the pilot's go-live, or only when a client asks or pays) in docs/business/ROADMAP-2027.md; ordinal moved to the new 4xxxxx range.

2026-12-26: task-363 measured the present send loop. Correct under timeouts, retries, provider failures and a killed process. About 30 to 100 ms of our own work per person plus the provider's time, so 1000 people take about 4 to 5 minutes with an assumed 200 ms provider. More than 15 sends at once exhaust the database connections and block the whole app. The numbers are in task-363.

2026-12-26, corrected after the user's question about a company sending 1 million emails on Sunday at 8:00. task-363's "not needed now" holds only for small sends. By calculation from its numbers, with an assumed 200 ms provider: one million people take about 2.7 to 3.5 days, and with an instant provider still about 8 to 28 hours, because one process handles one person after another. The send cap of 1000 refuses such a send anyway. Finishing in one hour means about 280 people a second, so roughly 8 to 28 people prepared in parallel, plus the provider's batch call and its own rate limit. That is this task: sending as a background job, in parallel and in batches, with the caller answered at once. A limit on how many sends run at the same time protects the app and does nothing for a large send.

2026-12-26, THE ANSWER for one mailing to 1 million people, measured at the user's request so it is not recalculated each time. Use this instead of the calculation above.

**The user's requirement:** companies regularly mail 200,000 to over 1 million people, so days are not acceptable. The send cap of 1000 is only our working default; it is not a default to ship, each company sets its own limit.

**The provider is not the limit.** Resend: 10 requests a second by default, 100 mails each with their own HTML, so 1 million in about 17 minutes, more on request. Postmark: 500 own-HTML mails per call, no rate published. Mailgun (1,000 per call), SendGrid (1,000) and Amazon SES (bulk calls) share one template per call and fill in small values, which suits a newsletter with the same content for everyone, not one with per-person modules. SES and mailbox providers set the rate per sender. A new sending domain or IP has to be warmed up over weeks before a million a day is accepted, whatever the software does.

**Our side**, scratch database, 200,000 people, the unchanged send code run in parallel processes, a simulated 200 ms batch call per 100 mails. Database and send processes in containers held to 4 (or 8) cores on an M4 Pro; the CPU was the limit (366% of 400%), so the times are converted by published Geekbench 6 single-core scores: M4 Pro about 3,900, CX33 about 1,300 (runs from 750 to 1,800), CCX33 about 1,850. Factor 3 and 2.1. The converted figures are estimates; no real server was measured.

| 1 million people | CX33, 4 shared vCPU | CCX33, 8 dedicated vCPU |
|---|---|---|
| Today, one after another, 200 ms provider | about 3.5 days | about 3 days |
| Unchanged code in parallel, one decision slot | about 7.5 h | about 3.3 h |
| Same, avoidable work removed | about 3.25 h (2.3 to 5.5) | about 1.25 h |
| Same content for everyone, avoidable work removed | about 1.5 h (1 to 2.5) | about 0.5 h |

Measured before conversion, people a second: 4 cores 109 / 258 / 580, 8 cores 178 / 467 / 1,096 (rows 2 to 4).

**The avoidable work** (task-363 profile: 25 SQL statements and 2 commits a person): two commits per person instead of per batch, records reloaded after every commit, and app/modules/registry.py checking the module files on disk on every lookup. Not tried: rendering once per distinct version and filling in the personal values, which should help most where many people get the same version.

**Also found:** planning and the checks load the whole audience into memory: 200,000 people took 19 s and 1.3 GB on the laptop. Extrapolated, 1 million needs about 6 GB, too much for the CX33's 8 GB. It has to work in portions.

**Options for the design:** (a) a background job in parallel processes with batch calls, (b) the avoidable work removed, (c) preparing the mails before the send time, so that at 8:00 only the consent check and the hand-over remain and the provider sets the speed even on a small server. (c) touches ADR-176 point 4 (the audience is resolved at send time) and freezes picks earlier, so it needs a decision.

2026-12-26, the user: design it now. The own platform starts on the smallest server with few subscribers. The average company has 100,000 to 500,000; only larger enterprises have over a million, but the pilot client does, so it is built now. **Most important is a record or guide that explains a company's options for its send engine, starting from its largest audience:** what limit the provider has, what limit the server has, how the standard send engine is built, and which parts can be changed to scale.

2026-12-26: designed with the user, all six questions decided; moved from the after go-live range to the front of the features, because the user wants it built now (the pilot client mails over a million people). The design, the ADR and the guide for companies are written; the build is split into the subtasks.

2026-12-26, the user's question before task-127.1: should people with the same content be grouped first, since a million people do not mean a million different mails? It was **missing from the design**; the notes above only name it as "not tried". It fits what task-125 worked out on 2026-08-02: different mails come from the number of slot combinations, not from the audience (with 50 candidates a slot: 1 slot 50, 2 slots 2,500, 3 slots 125,000, more slots up to one per person).
What stays per person: choosing the content, the personal entries such as the name (ADR-199), the unsubscribe link, the record. What can be shared: the finished mail around them, including the CSS inlining, which today runs for every person.
Suggested: group inside a portion, not over the whole audience beforehand. A worker chooses the content for its portion, groups people with the same choice, builds each version once, fills in the personal parts, and keeps versions for its next portions. Grouping everyone first would mean choosing content for all before the first mail goes out: a longer wait, older choices, and most of what preparing beforehand costs. Grouping also suits providers that take one template per call (Mailgun, SendGrid, Amazon SES), which could then carry personalised mails in batches.
To check when building: a filled-in version must be byte for byte the mail built the old way, because the stored hash and the rebuild depend on it (ADR-183). A name must be escaped and kept out of tags and links as today, and a person whose entry is missing is still skipped.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Designed with the user (ADR-213) and built in ten parts: a queue in PostgreSQL, workers that send in portions and batches, stop and continue, live progress and outcome, alerts, one highest speed, a starting limit of 1000 people that says so, and a guide for companies with measured figures. A million people take 14.5 minutes on four laptop cores. Open: a real server and a real provider, both at the first install.
<!-- SECTION:FINAL_SUMMARY:END -->
