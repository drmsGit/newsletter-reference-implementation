---
id: TASK-127.7
title: 'Send engine: measure it, and put real figures into the guide'
status: Done
assignee: []
created_date: '2026-12-26 16:52'
updated_date: '2026-12-27 13:55'
labels:
  - docs
dependencies:
  - TASK-127.1
  - TASK-127.3
  - TASK-127.6
documentation:
  - >-
    docs/architecture/ADR/ADR-213 — Large Sends Run in Portions Through a
    Worker.md
  - docs/architecture/interview-prep/Send Engine - final design pass.md
  - docs/how-to-choose-your-send-engine.md
parent_task_id: TASK-127
type: chore
ordinal: 200570
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
The guide's speeds are converted from a laptop. Measure the finished engine at 10,000, 100,000 and a million people with the mock provider, on the smallest server once it exists, and replace the estimates in the guide. Covers much of task-106. Check the providers' limits again at the same time.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 The guide names measured speeds for at least one real server, or says plainly that none was available
- [x] #2 A run with a million people finishes, with time, memory and database size written down
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Plan 2026-12-27, waiting for the user's yes. Governing record: ADR-213; no design decision and no migration. Which machine is the user's choice (point 5).

1. A repeatable measurement, so that the same command runs on this laptop now, on the first real server later, and at a company: backend/scripts/measure_send.py makes a scratch database with invented people, plans one send with the mock provider answering a batch of 100 after 0.2 seconds, starts the real workers (app.send_worker), and writes down the results. It refuses any database whose name does not say that it is for measuring. A small compose file runs it with the app image, limited to a number of cores and an amount of memory.
2. What is written down: time until the first mail (audience resolved, portions made), mails a second, time in all, highest memory of a worker and of the database, processor use, database size before and after, how long the delivery page takes meanwhile, and that everyone was mailed exactly once.
3. Runs, each with the same content for everyone and with one personalised block: 10,000 and 100,000 people on 4 and on 8 cores; one million once with one personalised block on 4 cores and 8 GB, which is criterion 2. By the earlier measurement (580 people a second on 4 cores) the million takes about half an hour. Not on the user's data: own containers and volumes, removed afterwards.
4. If a run shows a defect (memory that grows, a step that does not finish) it is reported with its cause; a small fix is made here with a test first, a larger one becomes a proposal.
5. Real server: none exists. Either the laptop's figures are converted as before and the guide says plainly that no server was measured, with the command to run on the first install; or the user rents the two sizes for a few hours and the same command runs there.
6. The guide: replace the table of step 1 and the section on where the figures come from, replace the advice on measuring your own by the command, add memory and disk space for a million people. Check the providers' limits again on their own pages, including the cells marked 'to confirm' and 'not checked'.
7. Note in task-106 what this covers. No speed test in CI: it would fail by chance.

What could break: nothing in the platform, only a script, a compose file and documents are added, unless point 4 finds something. The laptop is busy during the runs, so other tests should not run at the same time.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-27, the user chose the laptop; the command runs again on the first real server. Results, with one personalised item per person: 1,000,000 people on 4 cores with 8 workers in 14.5 minutes (1145 mails a second), 130 MB per worker, database memory at most 368 MB, database 1250 MB before and 1696 MB more after, about 1 GB of write-ahead log, 210 MB of worker log, the delivery page 0.29 s in the middle and 1.25 s at worst. The other runs are in the guide. Found and fixed: a redundant index and a query on decision_resolutions made a send with several items per person up to three times slower, by chance (657 to 1810 mails a second at 100,000 people, 8 cores, without automatic statistics).
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
One command measures how fast a machine sends (backend/scripts/measure_send.py, docker/measure/compose.yml): invented people, the real workers, a stand-in provider, its own database. The guide has measured figures, times converted to two server sizes, new advice on the number of workers, disk space, and the providers' limits as checked on 2026-12-27. It says plainly that no real server was available. A slowdown found by measuring is fixed (migration 0057). Verified: full suite in six parts and in one database (2724 passed, 1 skipped), both fixes broken on purpose and caught, a million people mailed exactly once.
<!-- SECTION:FINAL_SUMMARY:END -->
