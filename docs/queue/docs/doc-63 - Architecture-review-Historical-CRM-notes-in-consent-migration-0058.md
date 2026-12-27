---
id: doc-63
title: Architecture review - Historical CRM notes in consent migration 0058
type: other
created_date: '2026-12-27T17:44:44Z'
updated_date: '2026-12-27T17:44:45Z'
---
**P1 · Historical CRM notes in consent migration 0058**

Source `ce2a0116c2aa889c4284c0cdda3f22308459da48`.

**Evidence** at `9556295d7c6228937bf9503ee4cea9264b5eadaa`

ADR-163:284–293, task-246 AC 4 and task-454 AC 1–2. See `backend/scripts/migrate_0058_consent_reason.sql:17–45`. Before migration, `8bf16045134ab035a26c13a3ca97ae67cd3f9104` allowed both fields in `backend/app/recipients/models.py:154–159` and stored them in `backend/app/recipients/service.py:463–488`.

**Counterexample**

An old CRM entry could carry the source `web_push` and a note beginning like a browser acceptance. Migration 0058 treats that pair as evidence even on a different channel or status. A malformed timestamp or wording over 200 characters could also abort the upgrade.

**Acceptance criterion**

Before dropping notes, verify provenance, push channel, marketing purpose, grant status, wording length and any supplied time. Preserve genuine historical push grants with and without a timestamp. Flag ambiguous rows for explicit resolution without treating them as proof. Define a check for installations already upgraded. Task-454 restricts future input only.

**Scope**

The old input path permitted this data. No affected installation has been identified.
