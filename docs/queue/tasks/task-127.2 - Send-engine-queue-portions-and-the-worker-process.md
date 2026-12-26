---
id: TASK-127.2
title: 'Send engine: queue, portions and the worker process'
status: To Do
assignee: []
created_date: '2026-12-26 16:52'
updated_date: '2026-12-26 16:58'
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
- [ ] #1 Starting a send answers accepted at once; a small send takes the same path
- [ ] #2 An opt-out recorded during a running send is honoured for every portion not yet begun
- [ ] #3 A worker killed mid-portion: another finishes it, nobody is mailed twice, only people being handed over become uncertain
- [ ] #4 Two people sharing one address in different portions get one mail
- [ ] #5 Memory use does not grow with the audience, shown at two sizes
- [ ] #6 The manager stays usable during a large send
<!-- AC:END -->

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
<!-- SECTION:NOTES:END -->
