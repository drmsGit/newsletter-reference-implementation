---
id: TASK-446
title: An unknown gender from the CRM no longer refuses the person and their consent
status: Done
assignee:
  - '@claude'
created_date: '2026-12-26 12:08'
updated_date: '2026-12-26 12:50'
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
- [x] #1 A call with an unknown gender and an unsubscribe saves the unsubscribe
- [x] #2 The answer names the ignored field and does not repeat its value
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Proposed 2026-12-26, waiting for the user's approval; no code changed yet.
1. A personal field with an unusable value (gender not one of the three in any type, a name that is not text or over 255 characters) is ignored, reported and cleared. The rest of the call is saved.
2. Gender is matched without regard to capitals and surrounding spaces. An empty one clears it and is not reported.
3. A blocked attribute name is not stored and is reported; the other attributes are saved. task-422 later replaces the check, not this behaviour.
4. POST /recipients/ answers with ignored_fields, names only, for example gender or attributes.phone. The server log gets the same names, never values.
5. Files: models.py, service.py and router.py in backend/app/recipients, their tests, frontend/src/api/schema.d.ts, docs/architecture/Code/recipients.md.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-26: the refusal sits in two places. RecipientCreate.gender is typed as the Gender enum (backend/app/recipients/models.py), so POST /recipients/ answers 422 from the request model before validate_personal_fields runs. Changing only the service function would not fix the route. Two tests in backend/tests/test_recipient_personal_fields.py expect the refusal and change with it: test_any_other_gender_is_refused_with_the_allowed_values, and the gender "f" case. Read in the code, not run.

2026-12-26, reproduced in the test database: for an opted-in person, a call with opted_out and gender "Mr" answers 422 and the person stays opted in. The same happens with "Female" (capital F), an empty gender, a first name over 255 characters (422), and an attribute named phone (400).

2026-12-26: approved by the user as planned, and built. Beyond ADR-199's addendum, which names the gender only: a name that is not text or is over 255 characters is treated the same, and a gender is matched whatever its capitals and spaces. A field name that does not exist is still an error in the service, since only our own code can cause it.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
A CRM call with an unusable gender or name, or a blocked attribute, is saved without that field, and the answer names it in ignored_fields. An unsubscribe in the same call is no longer lost. Verified: the new cases failed on the old code and pass now; fifteen deliberate breaks of the code are each caught; the full backend suite, ruff and the client type check pass. The client types are regenerated.
<!-- SECTION:FINAL_SUMMARY:END -->
