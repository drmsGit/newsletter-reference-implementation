---
id: TASK-127.2
title: 'Send engine: queue, portions and the worker process'
status: Done
assignee: []
created_date: '2026-12-26 16:52'
updated_date: '2026-12-26 21:03'
labels:
  - backend
dependencies: []
documentation:
  - >-
    docs/architecture/ADR/ADR-213 — Large Sends Run in Portions Through a
    Worker.md
  - docs/architecture/interview-prep/Send Engine - final design pass.md
  - docs/how-to-choose-your-send-engine.md
parent_task_id: TASK-127
type: feature
ordinal: 200520
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
The core of the engine. Starting a send runs every check that can refuse it, resolves nothing more, queues it and answers accepted. A worker process from the same image resolves the audience, splits it into portions in a PostgreSQL table and works through them: consent and exclusions per portion, prepare, record as sending, commit, hand over, record. A worker holds a database lock on its portion, so another takes over when its connection ends. The audience is not loaded into memory as a whole. An address shared by two people has to be found across portions, not only inside one. The number of workers is a setting; the own install gets a worker service. Startup work runs at import in every process today (docker/app/Dockerfile), so the worker must not race the app on an empty database.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Starting a send answers accepted at once; a small send takes the same path
- [x] #2 An opt-out recorded during a running send is honoured for every portion not yet begun
- [x] #3 A worker killed mid-portion: another finishes it, nobody is mailed twice, only people being handed over become uncertain
- [x] #4 Two people sharing one address in different portions get one mail
- [x] #5 Memory use does not grow with the audience, shown at two sizes
- [x] #6 The manager stays usable during a large send
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Final-design pass 2026-12-26. All seven open points are settled: 2, 3 and 4 with the user (notes), the technical ones here.

**States of a send:** draft or scheduled -> queued (accepted) -> sending -> sent, partial_failed, failed or no_recipients. A new column says why a send ended without going out.

1. **Accepting (app/delivery/service.py accept_send, new).** Every check send_send_instance does before its claim, then status queued and commit. The fire route answers 202 with {status: queued}; a held machine request answers 202 with {status: pending_approval} as today, so the two differ by the status, not the code (point 1). process-due, the approval and the old Jinja screen accept instead of sending. An approval is complete once accepted.
2. **Tables (migration 0054).** send_portions: send, position, range of execution ids, open or done, when. On send_instances: why it ended without sending, and for a send started by an integration its id and unattended ceiling at that time. On delivery_executions: address_key, a hash, with a partial unique index per send.
3. **Resolving in slices.** The audience is worked out for a range of recipient ids at a time with the existing rules (find_by_criteria and operational_signals_for_category take a range), so memory does not grow with the audience. First pass: write the executions and count. Only when the count is within the limits are the portions made and the first mail sent. Over the company's limit: failed with the reason. Over the integration's ceiling: back to its state before, and held for approval in the integration's name. Nobody left: no_recipients. Planning uses the same slices.
4. **Portions of 500 people.** Workers take the open portion of the send that was served longest ago, so sends alternate. Inside a portion today's loop runs as it is, in groups of 100, with the gate (consent, suppression, address) run for the portion at its start. People are marked sending one at a time as today; batches come with task-127.3.
5. **One address, one mail, across portions.** address_key is written together with the mark sending; the unique index lets only one of two people in. The other is excluded with today's reason. The first one reached gets the mail, not always the lowest id.
6. **The worker (app/send_worker.py, python -m app.send_worker).** Starts SEND_WORKERS processes (default 2) and restarts one that ends. Each works on ONE database connection that cannot be reopened, with an advisory lock on its portion. Tried out: with SQLAlchemy's pool, and also with a single ordinary connection, a session whose connection was killed failed once and then carried on over a new connection without the lock; with reconnecting forbidden it stopped for good. A portion whose lock is free and which is not done is taken over; sending becomes uncertain, sent stays, the rest goes out. An advisory lock needs a direct connection, not a pooler in transaction mode: into the guide.
7. **An error inside a portion** ends the send as failed and retryable, as today, once the other workers have finished theirs. A lost connection is not an error of the send.
8. **Release (ADR-192)** is refused while a worker holds a lock on one of its portions (point 6), and closes the open portions.
9. **Startup.** The worker creates and seeds nothing; it waits until the app has brought the database to its schema. Loading .env moves out of main.py into a module both use.
10. **Running it.** A worker service in docker/own-install/compose.yml from the same image; .claude/launch.json starts one beside the app for development and the demo.
11. **send_send_instance stays** as accept plus working it off in the same process, for the demo data and the tests: the same path, no second one.
12. **Audit:** one entry when accepted, with who; one when finished, with the outcome.
13. Both screens say that a send was accepted; progress and the rest is task-127.5.

**Not in this task:** batches and the provider's limits (127.3), stopping (127.4), progress on screen (127.5), the speed setting and the 1000 limit (127.6), system emails (127.10). The CRM outbox (point 7) is not run by these workers: it does not exist yet and gets its own process when built.

**What can break:** existing tests that fire over HTTP and expect the outcome in the answer have to read it from the send; every place that treats a send as sending or sent has to know queued (approvals, monitoring, results, both screens, cancelling and deleting). An installation updated without a worker accepts sends and never sends them.

Governing: ADR-213, with ADR-142, ADR-163, ADR-166, ADR-176, ADR-183, ADR-192.

**Tests first:** accepted at once and nothing sent by the app; opt-out between two portions; a worker process killed with SIGKILL while handing over; a worker whose connection is cut stops; one address in two portions, also with two workers at once; memory at two sizes; small beside large; growth over each limit; release refused while a worker lives; no worker on an empty database.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Settle these before writing code (found while writing ADR-213, 2026-12-26):
1. How "accepted" differs from "held for approval": a held machine send already answers 202 today.
2. The audience can change between acceptance and resolution: it may be empty, or above the send cap or an integration's unattended ceiling (ADR-166).
3. Where today's outcome no_recipients goes; ADR-213's list does not name it.
4. If no worker runs, a send waits and nothing shows it. ADR-192's flag only looks at "sending".
5. A worker must save over the same connection that holds its lock. A connection pool could open a new one unnoticed, and the worker would go on without the lock.
6. A release by a person (ADR-192) must not start a second run beside a worker that is still alive.
7. Whether these workers also run the CRM outbox of ADR-202.

Decided with the user, 2026-12-26, one question at a time:
- **Point 2, the audience grew past a limit between acceptance and start: nobody is mailed.** The worker counts again before the first mail. Over the company's limit the send ends as not sent and says why (how many people, which limit). Over an integration's unattended ceiling it is held for a person's approval, as a send that is too large from the start is today (ADR-166 addendum 2026-10-09). Growth inside the limits goes out to everyone who matches then.
- **The user's addition: that nothing was sent has to reach people who are not signed in,** as a system email. ADR-204 applies: a template in code, sent by the platform from its system sender. ADR-142's notification-only rule applies: the mail links to the send, it decides nothing. Who receives it: next question.

- **Who receives such a system email (2026-12-26, with the user): everyone who may start sends for that brand** (permission sends.execute there). No address to set up; it follows a person's access. A fixed address may come later as an extra setting.

- **Which events send a system email (2026-12-26, with the user): four, each needing a person.** Not gone out, waits for approval, stands still, ended with errors. Easy to sort with mail rules. All of it, with the recipients, is task-127.10; this task only has to give a send the states it reads.
- With that, point 3 is settled: no_recipients stays an outcome (nobody matched) and counts as not gone out.

- **Several sends at once (2026-12-26, with the user): they run alongside each other.** Workers alternate between running sends, a portion of each in turn, so a small send never waits for a large one. No priorities now. A company that regularly runs large sends in parallel raises its number of workers; the guide has to say so.

Verified 2026-12-26. Memory, mock provider, laptop: planning peaked at 122 / 128 / 128 MB for 10,000 / 50,000 / 200,000 people, a worker at 120 / 131 / 134 MB; the process alone is 96 MB. Response times with two workers sending beside the app: monitoring 21 to 24 ms, sends list 35 to 36 ms, one send of 200,000 people 196 to 210 ms (median, idle to sending). Accepting that send took about 40 ms, planning it 6 s. The new tests were written after the change, not before it; deliberate breaks were used to show they can fail. The first round left one unnoticed (a portion closed while a worker reaches for its lock); a test for it was added. The real program was run on an empty database (it waits for the app, creates nothing), with a killed worker (started again) and with a stop signal (nobody left uncertain). Migration 0054 applied to the development database. An existing installation needs the worker started beside the app when it updates, or accepted sends wait.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Starting a send now checks everything that can refuse it, queues it and answers 202. A separate program (python -m app.send_worker) works the queue off in portions of 500, holding a database lock per portion, so another worker takes over when one dies and a worker that lost its connection stops. Each address is claimed once per send across portions. A send whose audience grew over a limit mails nobody and says why, or waits for approval. Verified with new queue tests (a really killed worker process among them), deliberate breaks, the full backend and client suites, and measurements in the notes. ADR-213 has an addendum; the own-install stack, launch configuration and guides include the worker.
<!-- SECTION:FINAL_SUMMARY:END -->
