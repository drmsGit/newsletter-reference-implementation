---
id: doc-48
title: Architecture review - ADR-209 retaining recent clicks on old sends
type: other
created_date: '2026-12-25T17:10:24Z'
updated_date: '2026-12-25T17:10:27Z'
---
**P1 · ADR-209 point 2 / task-438 AC 1–2 · Before enabling daily deletion**

Source `76214b638368a3501b8a6a2c40109d556946c0ad` (local main). ADR source `5a450f8e05edce7476e28bc4212a2ab7fe2bfb41`.

**Deletion order alone cannot preserve independent periods.** A 25-month-old email was clicked yesterday. With both periods at 24 months and time counted from each event, the send expires while the click remains current. The same conflict arises with shorter send retention. ADR-209 lines 60–64, 107 and 119 acknowledge dependencies and leave the clocks open. Task-438 lines 28–31 do not specify which data survives this case.

`backend/app/insight/db_models.py:14–25` requires each event to reference a delivery execution. That execution requires a send (`backend/app/delivery/db_models.py:86–87`). Event reads enforce the working brand through both rows (`backend/app/insight/service.py:75–81`). Deleting the parent fails, cascading loses a recent click, and dropping the reference alone makes the event disappear from scoped reads.

**Proposed criterion.** Count each record from its own agreed timestamp. At the first cleanup, remove expired delivery content while preserving the recent event and the minimum linkage needed for brand-scoped access. Brand A can still read its click and brand B cannot. At the event cutoff, remove the event and release unneeded linkage without breaking separately retained unsubscribe or consent data. Repeating either run is harmless.

The storage shape remains open. If send expiry should also end event retention, decide and document that exception before enabling cleanup.
