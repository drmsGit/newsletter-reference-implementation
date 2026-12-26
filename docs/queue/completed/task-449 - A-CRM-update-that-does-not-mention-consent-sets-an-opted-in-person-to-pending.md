---
id: TASK-449
title: A CRM update that does not mention consent sets an opted-in person to pending
status: Done
assignee:
  - '@claude'
created_date: '2026-12-26 12:50'
updated_date: '2026-12-26 13:01'
labels:
  - backend
dependencies: []
type: bug
ordinal: 100120
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Found while building task-446 and reproduced on 2026-12-26 in the test database.

**The defect.** `RecipientCreate.consent_status` (`backend/app/recipients/models.py`) defaults to `pending`. When a CRM updates a person through `POST /recipients/` and leaves consent out, `create_recipient` (`backend/app/recipients/service.py`) reads that as "the CRM says pending", finds it differs from `opted_in` and writes a `pending` event. Only `opted_in` is a grant, so the person silently stops getting mail. Changing a last name is enough. It fails on the safe side, but subscribers are lost and nobody is told. On a person who opted out it writes `pending` over the refusal, which hides it as the latest state.

**Not a recorded decision.** The default dates from the first consent gate (commit d5fa89b, task-145), when consent was one field on the person. No ADR or playbook entry was found that asks for it.

**Beside it, read in the code and not run:** the route checks `if declared and ...`, and `declared` is never empty because of the default. So a caller with `recipients.manage` alone is always refused, although ADR-150 point 5 means to allow a pure contact import and the error text advises "Omit consent_status".

**A direction, not decided.** Consent left out writes no consent event and asks for no consent permission. A new person then has no event, which already counts as no consent. For the final-design pass: what an explicit `null` means, and whether an explicit `pending` may still replace an `opted_in`.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 An update without consent_status leaves the person's consent as it was
- [x] #2 A new person created without consent_status is not opted in
- [x] #3 A caller with recipients.manage alone can create a contact without consent_status
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Proposed 2026-12-26, waiting for the user's approval; no code changed yet.
1. RecipientCreate.consent_status and create_recipient default to None. None writes no consent event and no audit row. An explicit null means the same as left out.
2. The route asks for recipients.consent only when consent is sent. The check that the body's brand is the declared brand stays for every call, because the answer shows that brand's consent.
3. A new person without consent has no event, which already counts as no consent; email_consent_status still reads pending.
4. Unchanged: an explicit pending is recorded as the CRM says, also over opted_in; an unknown consent value is still refused.
5. Files: models.py, service.py and router.py in backend/app/recipients, tests, frontend/src/api/schema.d.ts, docs/architecture/Code/recipients.md.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-26, the permission problem reproduced too: a caller with recipients.manage alone gets 403 for a contact without consent_status, and no person is created. An opted-out person updated without consent ends as pending.

2026-12-26: approved by the user as planned, and built. People already reset by the old behaviour are not restored; an event written as pending cannot be told from one the CRM meant.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
A create or update without consent_status, or with null, writes no consent event and needs no consent permission, so an opted-in person stays opted in and a contacts-only connection works. The body's brand must be the declared one on every call. Verified: seven new tests failed on the old code and pass now; seven deliberate breaks of the code are each caught; the full backend suite, ruff and the client type check pass. The client types are regenerated.
<!-- SECTION:FINAL_SUMMARY:END -->
