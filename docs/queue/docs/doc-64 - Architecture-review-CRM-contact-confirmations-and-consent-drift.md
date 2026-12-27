---
id: doc-64
title: Architecture review - CRM contact confirmations and consent drift
type: other
created_date: '2026-12-27T17:44:46Z'
updated_date: '2026-12-27T17:44:46Z'
---
**P2 · CRM contact confirmations and consent drift**

Source `b4350d3732066f082f5d08f17fe27d814690bc9a`.

**Evidence** at `9556295d7c6228937bf9503ee4cea9264b5eadaa`

ADR-163:310–318, task-314 AC 2. See `backend/app/recipients/router.py:113–123`, `backend/app/recipients/service.py:343–361,454–478,516–555` and `backend/app/subscriptions/service.py:84–91`.

**Counterexample**

The CRM reports an opt-in. The reader unsubscribes. The CRM then explicitly confirms the opt-out via `POST /recipients`. The effective state already matches, so the upsert skips the import event. The drift report still compares the unsubscribe to the old opt-in and says the CRM has not been told.

**Acceptance criterion**

An explicit CRM confirmation for the same recipient, brand, channel and purpose must clear the resolved difference, even when the effective status is unchanged. Omitted or null consent must leave it open. Preserve the original unsubscribe and its evidence. Verify both contact and dedicated consent sync routes.

**Scope**

Static review. The dedicated consent sync records matching assertions. This is separate from transaction timestamp ordering and source validation.
