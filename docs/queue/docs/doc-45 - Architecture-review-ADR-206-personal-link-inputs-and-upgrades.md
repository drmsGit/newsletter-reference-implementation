---
id: doc-45
title: Architecture review - ADR-206 personal link inputs and upgrades
type: other
created_date: '2026-12-25T09:00:45Z'
updated_date: '2026-12-25T09:00:47Z'
---
**P1 · ADR-206 / tasks 366, 409 and 433 · Before final design**

Reviewed origin/main `b57eaa23eec19e49dbfe849db7abb907817c59fd`. ADR-206 source `40f1112e77f6a30c13c4379460204e503a0d1fcc`.

**Reserve the personal parameter before storing a link.** A manager copies a still-valid link from reader A's email into content for B. Keeping the original query value or appending a second one could identify B as A. Even replacing it at final render leaves A's code in the snapshot or recorded pick. ADR-206 points 6 and 8 (lines 83–87, 94–98) require lookup-only storage and a code per message. Task-433 AC 1–3 (lines 41–43) also lets a brand choose parameter names. See `backend/app/rendering/tracking.py:55–64` (existing keys win), `backend/app/brand_profiles/theme.py:59–69`, `backend/app/rendering/frame.py:166–170,343–350` and `backend/app/delivery/service.py:1570–1574`.

**Proposed criterion.** Reserve one key across content, profile extras and campaign parameters. Reject it on input or strip all occurrences before freezing values or recording picks. Handle old inputs and duplicate keys too. Only an eligible outbound email or push may carry one freshly issued code for that execution. A preview, test send, reconstruction or stored click must contain neither A's nor B's code. Preserve unrelated parameters and fragments.

**Upgrade decision already open.** ADR-206 point 2 and Notes (lines 64–69, 153–155) share ADR-203 point 8's redirect address (lines 85–86). Confirm whether to require separate per-brand activation. Recommended criterion for task-409 installations upgraded later: an existing redirect still works, while neither a pre-upgrade plan nor a new send issues codes solely because the address exists. Enabling brand A leaves B unchanged.

These are design criteria. The key and activation policy remain undecided, and no live disclosure was observed.
