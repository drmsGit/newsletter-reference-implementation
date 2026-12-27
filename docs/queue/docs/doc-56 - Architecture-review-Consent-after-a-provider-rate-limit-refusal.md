---
id: doc-56
title: Architecture review - Consent after a provider rate limit refusal
type: other
created_date: '2026-12-27T17:44:32Z'
updated_date: '2026-12-27T17:44:32Z'
---
**P1 · Consent after a provider rate limit refusal**

Sources `a5b22ee362effd2c0914c73e27b12c99457942b7` and `ed3cab315a68f720916391e4504d4f630513d212`.

**Evidence** at `9556295d7c6228937bf9503ee4cea9264b5eadaa`

ADR-213:68–76,108,269–273, task-127.3 AC 2–5. See `backend/app/delivery/handover.py:22–27,51–76,82–99` and `backend/app/delivery/service.py:1390–1404,1702–1710`.

**Counterexample**

A provider confirms it accepted nobody and asks the worker to slow down. A recipient opts out during the wait, which can total five minutes. The worker retries the prepared messages without another eligibility check. The same issue applies to individual calls.

**Acceptance criterion**

After a confirmed refusal and a wait, recheck consent and exclusions before the next submission. Omit anyone who opted out. If a prior answer was lost, preserve the identical-payload and same-key rules for uncertain delivery. Do not treat a later refusal as proof the original call failed.

**Scope**

Static review. No provider traffic was observed.
