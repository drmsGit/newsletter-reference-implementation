---
id: doc-49
title: Architecture review - Task-441 subject suggestions for unrestricted slots
type: other
created_date: '2026-12-25T17:10:30Z'
updated_date: '2026-12-25T17:10:33Z'
---
**P2 · ADR-141 addendum of 2026-12-25 point 2 / task-441 AC 1–3**

Source `76214b638368a3501b8a6a2c40109d556946c0ad` (local main). ADR source `5a450f8e05edce7476e28bc4212a2ab7fe2bfb41`.

**A valid slot can have no category names to pass on.** Take a variant with one decision slot, eligible content and no fixed records. An omitted or empty `category_ids` means all eligible categories (`backend/app/campaigns/router.py:932–936`, `backend/app/decision/strategies/base.py:292–307`). Reading only the configured IDs yields no names. ADR-141 line 365 and task-441 lines 26–28 require category context and suggestions even for a variant made solely of slots. With no input, `backend/app/ai/tasks/subject_preheader.py:115–130,193–204` refuses the call.

**Proposed criterion.** Both omitted and empty filters describe an unrestricted slot to the model and mark the variable content in the UI. If category names are included, derive them from eligible candidates in the variant’s brand and language. Do not send the whole installation’s category list or a real recipient’s picks. The eligible slot-only variant reaches the normal three-option flow. A genuinely empty variant still makes no paid call.

Static review. The fallback wording and the case with zero eligible candidates remain open.
