---
id: TASK-454
title: >-
  The CRM consent sync accepts any source, so a caller can write a provider
  suppression
status: Done
assignee:
  - '@claude'
created_date: '2026-12-27 15:17'
updated_date: '2026-12-27 15:27'
labels:
  - backend
dependencies: []
type: bug
ordinal: 105600
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
**[Bug, consent]** Found 2026-12-27 while building task-246. ConsentSyncRequest.source (backend/app/recipients/models.py) is free text with the default crm, and sync_consent_from_crm stores it as sent. The platform gives some sources a meaning: provider is read as a bounce or complaint, which also stops transactional mail and cannot be overridden (ADR-195 point 2), and crm is the baseline for drift (ADR-163 addendum 2026-09-12). A caller that sends provider by mistake blocks a person from order mails; one that sends its own name never shows up in drift. It is also a second place for free text, up to 100 characters, in a record that is kept as proof of consent. Found by reading, not reproduced.

Direction, not decided: the route accepts only what a CRM can truthfully say, for example crm, form, import and manual, and treats anything else as crm and names it in ignored_fields, because an opt-out in the same call has to count (task-246). Caller needs only recipients.consent.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 A consent sync can no longer write source provider, and an opt-out in the same call still counts
- [x] #2 What happens to an unknown source is decided and tested
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Decided by the user 2026-12-27. 1. The sync accepts crm, form, import and manual as source; anything else is stored as crm and named in ignored_fields, and the consent always counts. 2. The same value goes into the sync log. 3. Tests first; generated client refreshed.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-27: built. A source longer than 100 characters used to make the request fail, and the opt-out with it; that is solved with it. Correction to the description: a CRM that sent unsubscribe was never counted in a campaign's results, because those need a delivery.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
The CRM sync stores crm, form, import or manual as source; anything else becomes crm and is named in the answer, and the consent always counts. ADR-163 has a second addendum of 2026-12-27. Verified: full suite in six parts and in one database, client tests, all deliberate breaks caught.
<!-- SECTION:FINAL_SUMMARY:END -->
