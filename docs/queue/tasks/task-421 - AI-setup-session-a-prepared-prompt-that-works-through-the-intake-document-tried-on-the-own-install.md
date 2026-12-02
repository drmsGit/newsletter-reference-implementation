---
id: TASK-421
title: >-
  AI setup session: a prepared prompt that works through the intake document,
  tried on the own install
status: To Do
assignee: []
created_date: '2026-12-02T15:48:48Z'
updated_date: '2026-12-02T15:49:06Z'
labels:
  - docs
  - backend
milestone: m-3
dependencies:
  - TASK-420
  - TASK-347
documentation:
  - docs/business/ROADMAP-2027.md
  - >-
    docs/architecture/ADR/ADR-201 — An Adopter's Setup Session Changes Only the
    Installation's Seams.md
type: feature
ordinal: 202950
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Roadmap 2027, tier A, raised by the user 2026-12-01: not a click-through wizard but a prepared prompt. The company posts its intake document (task-420) with the prompt to the AI assistant of its choice, connected to its copy of the repository in the best case. The assistant works through the document section by section, asks the defined questions where answers are missing, and then opens a first setup session that turns the starter package into the company's setup. ADR-201 bounds what it may change (the installation's seams only; a need no seam meets is written down as a gap), and ADR-143 governs how (a pull request a person reviews, development only, no secrets). Tried first on the own install in May 2027, so it is tested before the pilot's kickoff and shows the 'first working integration in a weekend' claim. Ships with the v1.0 release (task-419). Playbook Phase 4D, the 'AI-open' package, made concrete.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 An instructions file in the repository, readable by any assistant, with one worked example for one assistant
- [ ] #2 A dry run on the own install produces a pull request that changes only seams ADR-201 lists, and a list of gaps
- [ ] #3 Revised after the dry run and shipped with v1.0
<!-- AC:END -->
