---
id: doc-53
title: Architecture review - Exact CRM identifiers for audience membership
type: other
created_date: '2026-12-27T17:44:26Z'
updated_date: '2026-12-27T17:44:27Z'
---
**P1 · Exact CRM identifiers for audience membership**

Source `30a94462bf7775c6ba124c7fbe0b654de8d5c8f4`.

**Evidence** at `9556295d7c6228937bf9503ee4cea9264b5eadaa`

ADR-142:829, task-443:21–31, especially the final-design choice to reuse paste. See `backend/app/audience/service.py:325–360,376–388` and `backend/app/recipients/models.py:97–103`.

**Counterexample**

The paste route treats an entry containing `@` as email and splits on whitespace, commas and semicolons. If one person's CRM identifier equals another person's email address, a machine call using paste can enroll the wrong recipient. A single ID containing a space may become two entries.

**Acceptance criterion**

Require exact, whole `external_id` matches for both add and remove. Report unknown IDs without falling back to email. With an ID equal to another person's email, change only the CRM-identified person's membership. Keep the existing interactive paste behavior separate.

**Scope**

The API design is open. The ambiguity applies if the current parser is reused.
