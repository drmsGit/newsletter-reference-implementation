---
id: TASK-446
title: An unknown gender from the CRM no longer refuses the person and their consent
status: To Do
assignee: []
created_date: '2026-12-26 12:08'
updated_date: '2026-12-26 12:11'
labels:
  - backend
dependencies: []
type: bug
ordinal: 100100
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Proposed to the user on 2026-12-26 and not objected to ([[ADR-212 — Related Data Stays in the CRM Unless It Is Declared, Carried or Pulled]], Notes; ADR-199, addendum 2026-12-26).

**The defect.** `validate_personal_fields` (`backend/app/recipients/service.py`) raises for a gender that is not female, male or diverse, and `POST /recipients/` then saves nothing: neither the person nor the consent in the same call. An unsubscribe sent with "Mr" as gender is lost, and the person can still be mailed. Read in the code, not reproduced yet.

**The fix.** An unknown gender is ignored and reported in the answer, by field name and never by value; the old gender is removed, and the rest of the call is saved. The formal salutation then uses its fallback.

**The same defect with a blocked field name** (`validate_recipient_attributes`: `invoice`, `phone` and others) is task-422's, because the setup file replaces that check. If task-422 is far off when this is built, fix both here.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A call with an unknown gender and an unsubscribe saves the unsubscribe
- [ ] #2 The answer names the ignored field and does not repeat its value
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-26: the refusal sits in two places. RecipientCreate.gender is typed as the Gender enum (backend/app/recipients/models.py), so POST /recipients/ answers 422 from the request model before validate_personal_fields runs. Changing only the service function would not fix the route. Two tests in backend/tests/test_recipient_personal_fields.py expect the refusal and change with it: test_any_other_gender_is_refused_with_the_allowed_values, and the gender "f" case. Read in the code, not run.
<!-- SECTION:NOTES:END -->
