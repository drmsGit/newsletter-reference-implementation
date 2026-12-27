---
id: doc-62
title: Architecture review - External interest events after cleanup
type: other
created_date: '2026-12-27T17:44:42Z'
updated_date: '2026-12-27T17:44:43Z'
---
**P2 · External interest events after cleanup**

Source `8bf16045134ab035a26c13a3ca97ae67cd3f9104`.

**Evidence** at `9556295d7c6228937bf9503ee4cea9264b5eadaa`

ADR-142:859–886, ADR-209:147–156, task-453:34–51 and task-438 AC 8. See `backend/app/insight/db_models.py:14–31` and `backend/app/recipients/db_models.py:187–205,235`.

**Counterexample**

The proposed endpoint accepts reading events with no delivery. Existing retention rules allow an event to disappear while its contribution keeps fading. If duplicate detection depends only on the event row, replay after cleanup could add a second contribution to the same reader and topic.

**Acceptance criterion**

Specify retention and the supported replay window for delivery-independent events. Score an event, prune its raw record, then replay it. The score must not rise again. Define how late submissions outside the window are handled, and how any retained duplicate-detection data follows the erasure policy.

**Scope**

Design question for task-453. Storage and retry semantics are still open.
