---
id: doc-60
title: Architecture review - Recover individual deliveries after batch rejection
type: other
created_date: '2026-12-27T17:44:39Z'
updated_date: '2026-12-27T17:44:39Z'
---
**P1 · Recover individual deliveries after batch rejection**

Sources `ed3cab315a68f720916391e4504d4f630513d212` and `5284784d274e469b345963e9f8485d29506c5ecd`.

**Evidence** at `9556295d7c6228937bf9503ee4cea9264b5eadaa`

ADR-213:88–94,262–282, task-127.2 AC 3 and task-127.3 plan point 4. See `backend/app/delivery/handover.py:71–99` and `backend/app/delivery/service.py:1441–1449,1678–1683,1702–1710`.

**Counterexample**

A provider definitively rejects a batch of 100 because one message is invalid. The first individual retry succeeds and the worker crashes. All 100 rows are still marked sending, and recovery can classify even the 99 unattempted individual deliveries as uncertain. They are then skipped on continuation.

**Acceptance criterion**

After definitive batch rejection, persist the return to pending work before starting individual calls. Mark only the individual call in progress, persist each completed result and permit recovery of untouched recipients. A crash during an individual call may leave only that call uncertain.

**Scope**

Static recovery review. The separate stop-before-first-call defect was fixed by `dec4f4dcbe99166fb12877d1dc36a95959d5b23f`.
