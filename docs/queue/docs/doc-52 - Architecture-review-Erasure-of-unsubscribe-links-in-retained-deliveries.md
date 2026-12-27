---
id: doc-52
title: Architecture review - Erasure of unsubscribe links in retained deliveries
type: other
created_date: '2026-12-27T17:44:24Z'
updated_date: '2026-12-27T17:44:25Z'
---
**P1 · Erasure of unsubscribe links in retained deliveries**

Sources `577076bf30e5e0760956ccae54ebb86cd33b9143` and `48a792b5872e098161d73ad32abf8ef3aeb5fb3d`.

**Evidence** at `9556295d7c6228937bf9503ee4cea9264b5eadaa`

ADR-154:136, ADR-209:130, task-411 AC 5–6. See `backend/app/subscriptions/service.py:55–78` and `backend/app/delivery/service.py:1679–1683,1775–1782,1858–1862,1894–1899`.

**Counterexample**

A company keeps delivery history after erasure. Clearing the unsubscribe lookup and personal text alone leaves the original token inside the URL in `delivery_record.unsubscribe`. Reconstructing the message can reproduce that credential even after the lookup stops resolving.

**Acceptance criterion**

Remove the token column, any separate lookup and the token-bearing URL in retained delivery records. Confirm that old links fail and reconstruction exposes no original token. Define how intentional redaction is shown when the reconstructed artifact no longer matches the original hash.

**Scope**

The duplicate storage is present. The erasure workflow is pending.
