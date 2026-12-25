---
id: doc-46
title: Architecture review - ADR-207 archived blocks and new send plans
type: other
created_date: '2026-12-25T09:00:52Z'
updated_date: '2026-12-25T09:00:57Z'
---
**P1 · ADR-207 / task-435 · Before final design**

Reviewed origin/main `b57eaa23eec19e49dbfe849db7abb907817c59fd`. Addendum source `ce4fd8c0f6ca566617d23b65b3c0fb309fca22c8`. Task source `592d754b8ad0aee0ad5344e0f7d9267cb2ea3fec`.

**An old snapshot can start a new send.** Plan S1 using block X, archive X, then request S2 from S1's snapshot without opening the editor. ADR-207 addendum points 1–2 (lines 175–181) and task-435 line 34 allow S1 and refuse S2. AC 1–5 (lines 53–57) cover adding a block and marking a copy but omit that planning refusal. The module check in `backend/app/campaigns/service.py:698–706` only runs on create or update. The API accepts existing snapshots separately from freezing a variant (`backend/app/delivery/router.py:79–138,383–411`). Two paths insert send instances (`backend/app/delivery/service.py:410–426,560–573`).

**Proposed criterion.** Every new plan checks the frozen module types against current archive status. Refuse S2, a new plan from a marked draft or duplicate, and direct send creation with X. Name X and leave no new send, executions or orphan snapshot. S1 can still fire and be reconstructed. Replacing X permits a new plan.

**Decide the upgrade collision explicitly.** ADR-207 line 183 and task-435 line 44 only propose archive precedence. A package update can restore a different X under the same channel and name. The registry keys by that pair, but template and paired-template paths are separate (`backend/app/modules/registry.py:391,459–464`, `backend/app/rendering/service.py:531–535`). The build collects shared styles separately (`frontend/scripts/build-modules.mjs:99–112`).

**Recommended criterion if confirmed.** With both copies present, S1 uses the archived manifest, body, pair and matching styles together. The restored copy neither changes S1 nor makes X selectable or eligible for S2. Report both paths and require explicit resolution before reactivation, preserving both copies.

Static review only. Archiving is unbuilt and precedence needs Diede's decision.
