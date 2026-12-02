---
id: TASK-422
title: >-
  Declared attributes: a setup file naming the CRM fields an installation stores
  and how audience rules use them
status: To Do
assignee: []
created_date: '2026-12-02T15:48:49Z'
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
