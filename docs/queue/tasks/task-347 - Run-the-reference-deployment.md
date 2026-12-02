---
id: TASK-347
title: Run the reference deployment
status: To Do
assignee: []
created_date: '2026-10-10T20:54:00Z'
updated_date: '2026-12-01T14:11:05Z'
labels:
  - docs
  - backend
milestone: m-1
dependencies: []
priority: p1
type: feature
ordinal: 200600
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
**[Feature, parked]** docs/reference-deployment.md describes one honest reference deployment: one box, a reverse proxy in front, the app, PostgreSQL, every environment setting, the API-gateway and egress-proxy seams, and what the adopter is responsible for. It is marked 'designed, not yet run'. task-55 asked for a deployment that is actually run, because only a setup we operate survives follow-up questions. But installation and deployment are deferred by decision at the proof-of-concept stage, so on 2026-10-10 the user chose to write it now and park the running.

When the deployment phase starts, this task:
- runs that setup;
- fills the page's 'Not covered yet' gaps: a container image or install for the application, health checks, logging, a tested backup and restore;
- decides whether the egress proxy can inject the provider credential. Today the Resend adapter refuses to send with an empty RESEND_API_KEY.
- flips the page's status line, after which the positioning may rest on it.

Parked: it must be prioritised before anything else happens to it.
<!-- SECTION:DESCRIPTION:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-01: tier A (must be done by summer 2027) in docs/business/ROADMAP-2027.md; ordinal and milestone set from its timeline.

2026-12-01: unparked by the user's roadmap decision (docs/business/ROADMAP-2027.md, tier A, January–February 2027). The pilot client hosts the platform themselves; this run is what the Q2 talk with their IT needs.

Priority set to P1 on unparking: the CLI cannot clear a priority, and Parked had to be replaced by an actual one. P1 because the Q2 2027 IT talk with the pilot client depends on it.
<!-- SECTION:NOTES:END -->
