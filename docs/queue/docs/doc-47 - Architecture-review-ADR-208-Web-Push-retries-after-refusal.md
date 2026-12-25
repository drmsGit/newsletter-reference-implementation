---
id: doc-47
title: Architecture review - ADR-208 Web Push retries after refusal
type: other
created_date: '2026-12-25T17:10:07Z'
updated_date: '2026-12-25T17:10:15Z'
---
**P1 · ADR-208 point 6 / task-437 AC 5 · Before final design**

Source `76214b638368a3501b8a6a2c40109d556946c0ad` (local main). ADR source `5a450f8e05edce7476e28bc4212a2ab7fe2bfb41`.

**A retry can look like a fresh opt-in.** A website submits a push subscription. The platform accepts it, the reply is lost, and the person then chooses “stop everything”. The website retries the original request. ADR-208 lines 93 and 146 leave freshness open. Task-437 line 37 covers CRM sync and imports, but the existing website route can grant consent too.

ADR-205 lines 66 and 103–106 allow repeated subscriptions and record the accepted wording. `backend/app/recipients/models.py:294–308` has no identifier or time for the original consent action. `backend/app/recipients/push.py:153–165` reactivates the address and writes a grant when the latest status is not opted in. `backend/app/recipients/consent.py:138–148` orders events by database time and ID. A later arrival alone cannot establish a later choice.

**Proposed criterion.** After a company-wide refusal, retrying an earlier subscription or refreshing device keys leaves marketing blocked. A newly evidenced action after the refusal may grant only the brand, channel and purpose chosen. An automated grant elsewhere must still fail. Define how the integration distinguishes an original action from retries and how to handle older clients with no such evidence. Keep the refusal effective when freshness cannot be established.

Static review. Task-437 is unbuilt. This concerns the new refusal rule, not a claim that a real message was sent.
