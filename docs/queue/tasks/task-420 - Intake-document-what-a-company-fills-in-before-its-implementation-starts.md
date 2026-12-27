---
id: TASK-420
title: 'Intake document: what a company fills in before its implementation starts'
status: To Do
assignee: []
created_date: '2026-12-02T15:48:48Z'
updated_date: '2026-12-27 12:04'
labels:
  - docs
milestone: m-2
dependencies:
  - TASK-294
  - TASK-374
documentation:
  - docs/business/ROADMAP-2027.md
  - >-
    docs/architecture/ADR/ADR-201 — An Adopter's Setup Session Changes Only the
    Installation's Seams.md
type: docs
ordinal: 202850
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Roadmap 2027, tier A, raised by the user 2026-12-01. Before an implementation starts, the company fills in one document: its brands and brand profiles, legal details, languages, channels, blocks, categories, roles and who holds them, sending domain, hosting, expected volumes, and the master data it delivers — which CRM fields map to the stored projection, the customer identifier (including a composite key per brand), where opt-in is recorded per brand and channel, which source fields are empty in reality, which flag means never contact, and what the CDP hands over as audiences and as interests. Its master-data questions follow from task-294's decision. The document is the input of the AI-assisted setup session (task-421, ADR-201) and is needed just as much if the company's IT works without an AI. The Q2 2027 workshops with the pilot client are where it gets filled in, so it has to exist by April. Grows out of task-374's sketch.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A template exists with one section per seam ADR-201 names, plus master data, hosting and volumes, each with defined questions
- [ ] #2 Every question says which file or setting its answer ends up in
- [ ] #3 The master-data section follows task-294's decision: stored fields, fields left in the source, values carried or pulled
- [ ] #4 A filled-in example for the own install exists
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-26: task-294 is decided ([[ADR-212 — Related Data Stays in the CRM Unless It Is Declared, Carried or Pulled]]). The document asks its four questions for every piece of data a company names: is it sensitive, are people chosen by it, does it belong to one event, is it only shown and changes often. Every "no" means it stays in the CRM. For a stored field it asks what the setup file needs (task-422): name in the CRM, label, kind, open or fixed values, usable in audiences.

2026-12-27, from task-127.6: two questions for the document. How many people does your largest mailing reach (the platform starts at 1000 per send as a safety limit, and an administrator raises it once the setup is tested)? And how fast may mails go out: does your provider or your website need a highest speed, in mails per hour?
<!-- SECTION:NOTES:END -->
