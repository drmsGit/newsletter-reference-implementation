---
id: TASK-374
title: 'Sketch: how an installation and an implementation go'
status: Done
assignee: []
created_date: '2026-10-11T20:44:00Z'
updated_date: '2026-12-04T12:08:43Z'
labels:
  - docs
milestone: m-0
dependencies: []
documentation:
  - docs/business/INSTALL-AND-IMPLEMENTATION.md
type: docs
ordinal: 200300
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
**[Docs]** For the November 2026 presentations (docs/business/PRESENTATIONS-2026-11.md), raised by the user 2026-10-11: a rough sketch of "how to install it" and "how implementation will go", for agencies and a potential client. Not the install itself (task-347 stays parked until positioning and naming are settled), but the honest outline: what an install needs (docs/reference-deployment.md: one box, a proxy, the app, PostgreSQL, a sending domain, environment secrets), the steps of an implementation project (brand profiles, modules, catalogue import, CRM and consent sync, integration keys, first send), who does what, and roughly how long. Says plainly what has not been run yet.
<!-- SECTION:DESCRIPTION:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-01: tier A (must be done by summer 2027) in docs/business/ROADMAP-2027.md; ordinal and milestone set from its timeline.

2026-12-02: the intake document (task-420) grows out of this sketch.

2026-12-03: draft written in docs/business/INSTALL-AND-IMPLEMENTATION.md, checked against the code; under review with the user.

2026-12-04: reviewed with the user. Estimates kept for now (2-4 IT days, 6-12 weeks to first send); they are updated per company. An interactive first-session sheet built from both docs (checkboxes and inputs, nothing stored) is a private artifact: https://claude.ai/artifact/USugxPXqVY98pheArQt2Yq — a feel for how the intake session could run, feeding task-420.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Wrote docs/business/INSTALL-AND-IMPLEMENTATION.md: the shape of an install (one per company, brands inside, self-hosted), where every kind of data lives and what leaves the box, an install table for IT with what is built today and estimates, the implementation steps with who does what, and the gaps (no container image, health endpoint, bulk import, backups, erasure, retention). Checked against the code on 2026-12-03. Estimates are not measured; they are replaced once task-347 has been run.
<!-- SECTION:FINAL_SUMMARY:END -->
