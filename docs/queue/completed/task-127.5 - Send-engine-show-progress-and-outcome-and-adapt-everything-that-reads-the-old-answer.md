---
id: TASK-127.5
title: >-
  Send engine: show progress and outcome, and adapt everything that reads the
  old answer
status: Done
assignee: []
created_date: '2026-12-26 16:52'
updated_date: '2026-12-27 11:30'
labels:
  - frontend
dependencies:
  - TASK-127.2
  - TASK-127.4
documentation:
  - >-
    docs/architecture/ADR/ADR-213 — Large Sends Run in Portions Through a
    Worker.md
  - docs/architecture/interview-prep/Send Engine - final design pass.md
  - docs/how-to-choose-your-send-engine.md
parent_task_id: TASK-127
type: feature
ordinal: 200550
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Accepted no longer says how a send ended, so everything that read the outcome from the answer changes: the delivery screen shows progress, stopped and the outcome, with a clear Stop button; the approval is complete once the send is accepted and links to it; process-due returns what it started; the own install's scheduler no longer reports a long send as failed after 60 seconds; the audit gets one entry at the start and one at the end. The API client types are regenerated.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 The delivery screen shows waiting, sending with counts, stopped, sent, partly failed and failed
- [x] #2 Approving returns at once and never says sent before it is
- [x] #3 process-due answers within seconds with a large send due
- [x] #4 The audit has the start with its actor and the end with the outcome
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Plan 2026-12-27, waiting for the user's yes. Governing record: ADR-213 point 1; ADR-142 and ADR-166 (held for size), ADR-153 (audit). No migration.

Measured before planning, with 1,000,000 recipients on this Mac: the delivery page reads one row per recipient, 707 ms per look, and looks every three seconds since task-127.4; counting in the database takes 44 ms. Counting an audience of a million, which process-due does for every due send of an integration, takes 13.4 s, so criterion 3 is not met yet for a large send. Criterion 4 and most of 2 came with tasks 127.2 and 127.4.

0. First, Codex 4835b438 (task-127.3): Resend answers OK to a single mail with a body that cannot be read; it is recorded as sent, though nothing confirms it. It becomes uncertain, as in a batch. Its test comes in with the fix. The second file of that commit changes a test we did not take over, so it is left out.
1. Counts while a send is under way: sent, failed and excluded are read from its people, plus how many are left (left_count). Once ended, the stored numbers as now. One grouped query for the delivery page (it replaces the row by row reading) and one for all sends under way on the list page. Files: delivery/service.py, delivery/models.py.
2. One wording for all screens, in one place in the client: planned, scheduled, waiting, sending with 4,200 of 10,000, stopping, stopped, sent, partly failed, failed, nobody to mail. Used by the delivery list, the delivery page and the send screen. The delivery page gets a progress bar with the numbers; it can be read by screen readers.
3. The send screen follows the send after pressing Send (today it stays on accepted), with the same progress and Stop button.
4. Approving: the answer links to the delivery, where the progress is. It already never says sent too early; a test pins it.
5. process-due stops counting. It queues what is due and the worker, which counts right before the first mail anyway, holds what is over the integration's limit, also at limit 0. A send that already waits for approval is skipped and named in held_send_instance_ids; one that is over the limit for the first time is in send_instance_ids and appears in approvals, with the email, once a worker has counted. The own install's scheduler keeps its 60 seconds, which now is ample.
6. API client regenerated, guide, code map, flow page, addendum to ADR-213.
7. Tests first, deliberate breaks, full suite in parts and in one database, measured again with a million people, live try with the real screen and worker on scratch data.

Left out: an estimate of the remaining time, and live updates pushed by the server; the screen asks every three seconds.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Built 2026-12-27 as planned. Codex 4835b438 came in with its fix; its second file changes a test that is not on main and was left out. Codex's test for an empty send at limit 0 (test_unattended_empty_due.py) and one of test_unattended_ceiling.py expected the scheduler's call itself to count; what they guard is now asked of the worker in tests/test_send_progress.py.

Found while building: a send without an audience group was compared with the integration's limit only by the call, not by the worker; the worker does it now. Found by the reviewer of the addendum: a retry of such a send counted only people never attempted, so an integration could have mailed more people than its limit; fixed, with a test.

Measured with a million people on this Mac: a look at the delivery page 56 ms (707 before); process-due 47 ms, where counting the same audience takes 8.8 s (13.4 s in the measurement before planning, on another set of data).

Live try on scratch data, real screens and worker, a stand-in provider with 3 seconds per call: 1,000 people, waiting, sending with counts, stopped at 500 from the send screen, continued on the delivery page, sent; 1,000 handed over, nobody twice; the audit has fired, stopped, finished, continued, finished.

Left as it is: an integration that starts one send through the fire route still has its audience counted within that request.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
The delivery list, the delivery page and the send screen show a send live, in one wording, with progress and Stop; an approval links to its send; process-due only queues, and the worker holds what is over an integration's limit. Verified with the full suite in parts and in one database, client tests, deliberate breaks, a measurement with a million people and a live try.
<!-- SECTION:FINAL_SUMMARY:END -->
