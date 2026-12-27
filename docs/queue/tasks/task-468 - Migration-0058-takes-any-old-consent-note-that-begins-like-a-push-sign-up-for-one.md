---
id: TASK-468
title: >-
  Migration 0058 takes any old consent note that begins like a push sign-up for
  one
status: To Do
assignee: []
created_date: '2026-12-27T18:28:35Z'
labels:
  - backend
dependencies: []
references:
  - backend/scripts/migrate_0058_consent_reason.sql
documentation:
  - docs/architecture/ADR/ADR-163 — Per-Channel Consent and Addressability.md
type: bug
ordinal: 106600
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Found by Codex (doc-63, architecture review of 2026-12-27). Found by reading the code at 19a3c0a5, not reproduced. Accepted as a bug by the user on 2026-12-27. Low in the range: no affected installation is known.

**The defect.** `backend/scripts/migrate_0058_consent_reason.sql:31` picks the entries by source `web_push` and the beginning of the note, not by channel, purpose or status. Until task-454 a CRM could send both freely. Such an entry would then carry a wording and a time as proof of a push sign-up that never happened. A time that is not one, or a wording over 200 characters, would stop the upgrade; it is one transaction, so it rolls back.

**What it cannot do.** Where 0058 has already run, the notes are gone and a stricter script changes nothing. It helps installations that still have to upgrade. Whether a check for the others is worth writing is open.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Only an opt-in on the push channel for marketing is taken over as a push sign-up, with and without a time
- [ ] #2 An entry with an unusable time or a wording that is too long does not stop the upgrade, and is reported
- [ ] #3 The script can still be run twice
<!-- AC:END -->
