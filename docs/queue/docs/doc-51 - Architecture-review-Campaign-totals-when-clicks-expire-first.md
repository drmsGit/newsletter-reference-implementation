---
id: doc-51
title: Architecture review - Campaign totals when clicks expire first
type: other
created_date: '2026-12-27T17:44:23Z'
updated_date: '2026-12-27T17:44:23Z'
---
**P1 · Campaign totals when clicks expire first**

Sources `577076bf30e5e0760956ccae54ebb86cd33b9143` and `48a792b5872e098161d73ad32abf8ef3aeb5fb3d`.

**Evidence** at `9556295d7c6228937bf9503ee4cea9264b5eadaa`

ADR-209:128–139,147–149, ADR-196:77–85,188–194, task-438 AC 1–2 and 5–6. See `backend/app/campaigns/results.py:107–124,145–157`.

**Counterexample**

A company keeps sends for 24 months and clicks for 12. One delivery gets two clicks in different months. The first can disappear before cleanup saves totals for the send. Summing unique clicker counts from successive cleanups could instead count this delivery twice. Doc-48 covered a recent click on an expiring send, the reverse ordering.

**Acceptance criterion**

Preserve sent, delivered, clicks and unique clickers per variant and campaign before the first contributing data expires. Across cleanups, the example must retain two clicks and one distinct clicking delivery. Include mixed live and removed sends and repeated cleanup. Decide what minimal per-delivery state is needed until final aggregation.

**Scope**

Design review. Cleanup is pending.
