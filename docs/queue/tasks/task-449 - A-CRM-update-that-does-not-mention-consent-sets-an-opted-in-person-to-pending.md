---
id: TASK-449
title: A CRM update that does not mention consent sets an opted-in person to pending
status: To Do
assignee: []
created_date: '2026-12-26 12:50'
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
- [ ] #1 An update without consent_status leaves the person's consent as it was
- [ ] #2 A new person created without consent_status is not opted in
- [ ] #3 A caller with recipients.manage alone can create a contact without consent_status
<!-- AC:END -->
