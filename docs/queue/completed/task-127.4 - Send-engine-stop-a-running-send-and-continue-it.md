---
id: TASK-127.4
title: 'Send engine: stop a running send and continue it'
status: Done
assignee: []
created_date: '2026-12-26 16:52'
updated_date: '2026-12-27 11:05'
labels:
  - backend
dependencies:
  - TASK-127.2
documentation:
  - >-
    docs/architecture/ADR/ADR-213 — Large Sends Run in Portions Through a
    Worker.md
  - docs/architecture/interview-prep/Send Engine - final design pass.md
  - docs/how-to-choose-your-send-engine.md
parent_task_id: TASK-127
type: feature
ordinal: 200540
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Decided with the user, who knows it as a regular problem in companies. Whoever may start a send may stop it. Workers finish the batch in hand, then nothing more goes out. Continuing checks audience and consent again and skips everyone already sent to. The content cannot change in between (ADR-183); a corrected mail is a new send that leaves out those already reached. Both actions are written to the audit.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Stopping ends the send after the batches in hand, and shows how many were reached
- [x] #2 Continuing mails only those not yet reached, with consent and audience checked again
- [x] #3 Someone without the right to start sends can neither stop nor continue one
- [x] #4 Both are in the audit with the person
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Plan 2026-12-27, waiting for the user's yes. Governing record: ADR-213 point 8; ADR-183 (content fixed), ADR-153 (audit), ADR-192 (release), ADR-166 (integrations).

1. Two new states, no migration (status is a free text column). stopping: a person asked, workers finish the batch in hand. stopped: nothing goes out any more. If nobody is left to mail when the last batch ends, the send gets its normal outcome instead of stopped.
2. service.stop_send: row lock; queued or sending becomes stopping; if no worker holds the send (held_by_a_worker) it ends at once, so it works without a running worker and for a send that stands still. Repeating it on stopping is allowed and does the same. Anything else is refused with 409.
3. Workers (queue.py, _hand_over_batch, handover.py): the send's state is read before every batch is marked, and once a second while waiting for a provider that said too fast. A person's stop drops the open portions and the worker goes on with other sends; a worker asked to stop keeps today's behaviour. A lost answer is still cleared up with its repeats, because otherwise a whole batch would become uncertain for nothing. Resolving the audience ends as stopped before any portion is made. _resolve, _hold and _finish read the state under the lock so none of them overwrites stopping. An execution left sending by a dead worker becomes uncertain when the stop ends, so the numbers are right.
4. Continuing is the existing start (accept_send): it already resolves the audience again, checks consent and skips sent and uncertain. New: from stopped it is audited as send.continued, also through an approval; an integration is refused with 409 (point 8: a person may continue), without an alert email.
5. Route POST /delivery/send-instances/{id}/stop, SENDS_EXECUTE in policy.py above the broad prefix, people only. Audit send.stopped with the person; the worker's send.finished carries the outcome and the numbers.
6. Everything that reads a status: UNDER_WAY, standing-still alert (stopping too), monitoring (stopping is under way, stopped has ended), results, approval wording. No alert email for a stop.
7. Screen: Stop on a waiting or running delivery, Continue on a stopped one, with how many were reached. Live progress stays with task-127.5.
8. Tests first; deliberate breaks; full suite in parts and in one database; live try with a real worker on scratch data; addendum to ADR-213, guide, code map.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Built 2026-12-27. Added to the plan: MAILS_PER_CALL in handover.py, asked for by the user, lowers how many mails one call takes; the screen asks once before continuing, because Continue stands where Stop was and a double click would have restarted the send; an integration is refused while a send is stopping too; the audience rule received this send offers every send that reached somebody (it offered only those that ended as sent, so a stopped one could not be left out).

Verified: tests before code; every deliberate break is caught in the end (six were not at first: five got tests, one line was redundant); full suite in parts on the final code and in one database just before the last small change; client tests. Live on a scratch database with the real app, screen and worker, 1000 invented people and a provider answering after one second: stopped after 100, continued, stopped again after 300, nobody handed over twice, audit complete.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
A person who may start sends can stop one that waits or runs, and continue it. Each worker finishes the call it is in; the send then reads stopped with how many were mailed. Continuing is the ordinary start: audience and consent as of now, whoever was mailed or is uncertain left out. Integrations can do neither. Route POST /delivery/send-instances/{id}/stop, buttons on the delivery page, audit send.stopped and send.continued. ADR-213, addendum 2026-12-27; guide updated.
<!-- SECTION:FINAL_SUMMARY:END -->
