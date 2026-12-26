---
id: TASK-363
title: >-
  Measure an integration-fired send end to end: does it work, how long does it
  take, and what if the caller times out first
status: Done
assignee:
  - '@claude'
created_date: '2026-10-11T12:26:00Z'
updated_date: '2026-12-26 14:38'
labels:
  - backend
milestone: m-1
dependencies: []
type: chore
ordinal: 200900
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
**[Test / investigation]** Raised by the user on 2026-10-11: does an integration firing a send directly (POST /delivery/send-instances/{id}/send), which in turn calls the provider's API, actually work end to end? What is the time delay, and is it a problem that one API call triggers further API calls?

**What the code does today** (read 2026-10-11, not yet measured):
- The send runs inside the HTTP request. `send_send_instance` (backend/app/delivery/service.py, the loop around :1213) renders each recipient's email and calls `provider.send()` once per recipient, one after another (:1368). The Resend adapter makes one blocking `httpx.post` with a 15-second timeout per email (backend/app/delivery/providers/resend.py:79).
- So the request takes roughly recipients × (render + provider round trip). The company cap is 1000 by default (250 in dev); an integration's unattended ceiling (task-341) bounds it further.
- An orchestrator calling this (n8n, a webshop) waits for the whole send. Orchestrators and proxies have their own request timeouts, so a long send can outlive the caller's patience.

**Questions this task answers, by measuring rather than guessing:**
1. Does it work end to end for an integration: allowed under its ceiling, the provider called, deliveries recorded, the response returned?
2. How long does it take per recipient and in total, at 1, 50, 250 and the cap? With the mock provider plus an injected delay that matches a measured provider round trip; no real provider calls in testing (agent memory: mock only, never Resend). A real-provider measurement belongs to the live tests, when the webhook is reactivated.
3. What happens when the caller gives up first: the client disconnects or times out while the send continues server-side. Does the send finish? Does a retry by the orchestrator get "already sending/sent" (the row lock, ADR-192's stranded-send handling) rather than a second send?
4. What happens when the provider is slow or failing mid-send (timeouts per call add up; partial sends; ADR-192).
5. Whether chaining is a problem in itself: one inbound request holding a worker thread for the whole send, and how many concurrent sends a deployment can carry.

**Outcome:** a short written result (numbers, what broke, what held) and, if the delays are a real problem, evidence for task-127, which owns the fix (worker/job boundary, batching through the provider's batch endpoint, bounded concurrency). This task does not change the send path itself.

Related: task-127 (bulk send batching and send timing, parked, needs ADR), task-341 (the unattended ceiling), ADR-192 (stranded sends), ADR-100/ADR-101 (provider adapter and capabilities), task-103 (performance notes).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 An integration-fired send is run end to end with the mock provider at several sizes, with timings written down
- [x] #2 A caller that times out or disconnects mid-send is tested: the send's outcome and a retry's answer are recorded
- [x] #3 The result names whether task-127's worker boundary is needed now, with the numbers
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
1. Scratch database bench363 on the dev Postgres, demo content, extra consenting people; the dev database is not touched. 2. The API on its own port with the mock provider, a per-call delay injected and every call logged. 3. An integration with a ceiling fires sends at 1, 50, 250 and 1000. 4. A caller that disconnects, a retry during and after, a killed process, a slow and failing provider, several sends at once. 5. Results in the task and in task-127; no change to the send path.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-01: tier A (must be done by summer 2027) in docs/business/ROADMAP-2027.md; ordinal and milestone set from its timeline.

Measured 2026-12-26 at commit 237605b, on a MacBook: a scratch database with the Grathaus demo (a campaign email with one decision slot), one uvicorn process as in the image, an integration with sends.execute and a ceiling of 1000, the mock provider with an injected delay. No real provider was called.

**1. It works.** Allowed under the ceiling, provider called once per person, deliveries and the audit entry recorded, the outcome returned. People the provider has suppressed were left out.

**2. Time**, one person after another:
| People | No provider delay | Provider 200 ms |
|---|---|---|
| 1 | 0.06 to 0.16 s | 0.28 s |
| 50 | 1.4 s | 15 s |
| 249 | 7.2 s | not run, about 60 to 75 s by calculation |
| 990 | 35 s | not run, about 4 to 5 min by calculation |
About 30 ms of our own work per person; about 100 ms with pauses between, because the laptop clocks down when idle (pure arithmetic slowed by the same factor). The 200 ms is an assumption, not a measured provider round trip; that belongs to the live test.

**3. The caller gives up.** The send runs on and finishes. A retry during it and after it gets 409 (already sending, already sent). 50 calls for 50 people, no duplicate.

**4. The provider fails.** Refused for every fifth person: partial_failed with HTTP 200; a retry sends only the refused ones. No answer for every tenth: those become uncertain and are never sent again. Process killed mid-send: the send stays sending, a retry gets 409, and a person can release it after 30 minutes (ADR-192); the retry then sent the other 40 and nobody twice.

**5. Many sends at once is the weak point.** Each running send holds one database connection throughout, and the app has 15 (SQLAlchemy's default, backend/app/database.py). Five sends at once: everything else stays fast. Eighteen: with sends of about 45 s, a health check waited 28 s; with longer ones, three sends and a normal read got a 500 and /health a 503 after 30 s. The three had sent nothing and could be retried. While it lasts, the whole app is unusable for people too, and a container health check fails.

**Is task-127's worker boundary needed now? No**, for one or a few sends at a time: nothing is lost or sent twice, and the caller need not wait. It is needed when sends regularly go to many hundreds of people while a caller has to wait for the answer, or when many run at once. A small limit on sends running at the same time would close point 5 without it.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Measured end to end with an integration, the mock provider and an injected delay. Correct in every case tried, no duplicate mail; about 30 to 100 ms per person plus the provider's time. The weak point is more than 15 sends at once, which blocks the whole app. task-127's worker boundary is not needed now. The send path was not changed.
<!-- SECTION:FINAL_SUMMARY:END -->
