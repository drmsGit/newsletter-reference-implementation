---
id: doc-58
title: Architecture review - Email address changes after a worker reserves delivery
type: other
created_date: '2026-12-27T17:44:35Z'
updated_date: '2026-12-27T17:44:36Z'
---
**P1 · Email address changes after a worker reserves delivery**

Source `e8be6a600bba0b490cadfe82e059dc674605509d`.

**Evidence** at `9556295d7c6228937bf9503ee4cea9264b5eadaa`

ADR-213:169–173, task-127.2 AC 4. See `backend/app/delivery/service.py:1294–1305,1390–1404,1573–1579,1697–1702,1785–1819` and `backend/app/recipients/service.py:387–415`.

**Counterexample**

A worker reserves Alice's email. Before her group starts, CRM sync replaces the value on that row with Bob's email. Another worker already reserved Bob's address. The group reloads the changed row by ID, so the provider can receive two messages for Bob while the unique index still sees two different reservations.

**Acceptance criterion**

The email handed over must match the address checked and reserved for that execution. On a change, either exclude with a recorded reason or recheck eligibility and claim the new address atomically. In this example Bob's inbox must receive at most one message and no message intended for Alice. Preserve the actual destination claim across uncertain outcomes.

**Scope**

Static review of the address update and handover paths. No simultaneous send was run.
