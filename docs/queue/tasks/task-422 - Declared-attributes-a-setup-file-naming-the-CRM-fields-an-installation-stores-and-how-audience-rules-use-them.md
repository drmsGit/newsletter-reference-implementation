---
id: TASK-422
title: >-
  Declared attributes: a setup file naming the CRM fields an installation stores
  and how audience rules use them
status: To Do
assignee: []
created_date: '2026-12-02T15:48:49Z'
updated_date: '2026-12-26 12:50'
labels:
  - backend
milestone: m-2
dependencies:
  - TASK-294
documentation:
  - docs/business/ROADMAP-2027.md
type: feature
ordinal: 202250
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Roadmap 2027, tier A, opened 2026-12-02. Today RecipientDB.attributes (backend/app/recipients/db_models.py) is a JSON column the CRM sync fills and no audience rule reads. The task-293 audience-editor interview proposed a declaration file — label and kind (one of, number, yes/no) per attribute — and parked it until task-294 decides how related data enters the platform. Once it does, this is the seam the intake document (task-420) fills in and the setup session (ADR-201) writes: which extra fields an installation stores, and which of them audience rules may use. Checked at startup like storage/brand_profile.json, so a bad file fails the deploy. Built to whatever task-294 decides; if that decision makes it unnecessary, this task is closed with that note.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 An installation declares its stored attributes in one file, checked at startup, unknown keys refused
- [ ] #2 Audience rules can use a declared attribute with the operators its kind allows
- [ ] #3 An undeclared attribute sent by a CRM is refused or dropped, as task-294 decides, and the choice is tested
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-26: task-294 is decided ([[ADR-212 — Related Data Stays in the CRM Unless It Is Declared, Carried or Pulled]]), so this is needed. What it settles: an entry names the CRM's field, the label, the kind (text with a length, one of a list, number whole or decimal, date, yes/no) and whether audiences may use it. Values are open or fixed per field: departure airport is open text of length 3, a customer tier is a fixed list. Criterion 3: an undeclared field is ignored and reported, and the person and their consent are saved; today a blocked field name refuses the whole call. A value the field does not allow counts the same and removes the old value; the report names the field, never the value (both proposed, not objected to).

Left to the final-design pass: where the report appears; how a manager picks values of an open field (suggested: those actually stored, as languages work today); what happens to a rule whose field leaves the file; what happens to what the attributes column holds today and to the list of blocked names; when texts may use a declared field (ADR-199 point 2).

2026-12-26: task-446 already leaves out a blocked attribute name, names it in ignored_fields and saves the rest (storable_attributes in backend/app/recipients/service.py). The setup file replaces the list of names, not that behaviour.
<!-- SECTION:NOTES:END -->
