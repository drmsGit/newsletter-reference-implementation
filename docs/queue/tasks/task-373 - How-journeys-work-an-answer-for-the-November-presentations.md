---
id: TASK-373
title: 'How journeys work: an answer for the November presentations'
status: Done
assignee: []
created_date: '2026-10-11T20:44:00Z'
updated_date: '2026-12-04T12:08:43Z'
labels:
  - docs
milestone: m-0
dependencies: []
documentation:
  - docs/business/JOURNEYS-AND-TRIGGERS.md
type: docs
ordinal: 200400
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
**[Docs]** Raised by the user 2026-10-11: agencies and a client will ask "how do you do journeys?". The platform has no journey canvas on purpose: [[ADR-169 — Operational Flows Are Sequenced Variants, Not a Canvas]]. Follow-up sends are an open decision (task-299), triggers come from outside (a CRM or n8n through integration keys, ADR-166), and the send can be fired by an integration within its ceiling (task-341). This task writes the answer: what a journey looks like here, what runs where, a worked example (welcome series after double opt-in, a re-engagement send), and what is not built. Short, for the talk and for the playbook.
<!-- SECTION:DESCRIPTION:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-01: tier A (must be done by summer 2027) in docs/business/ROADMAP-2027.md; ordinal and milestone set from its timeline.

2026-12-03: draft written in docs/business/JOURNEYS-AND-TRIGGERS.md, checked against the code; under review with the user.

2026-12-04: reviewed with the user. The worked examples (welcome series as self-emptying groups, re-engagement as received-minus-clicked) are not yet run end to end; task-363 is the first measured integration-fired send. Also used in the interactive first-session sheet: https://claude.ai/artifact/USugxPXqVY98pheArQt2Yq
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Wrote docs/business/JOURNEYS-AND-TRIGGERS.md: no canvas on purpose (ADR-142, ADR-169); triggers come from the CRM, CDP or n8n through integration keys with a per-key ceiling (ADR-166, task-341); what runs where; the trigger steps over the REST API; two worked examples using only built rule blocks; and what is not built (follow-up rows task-299, transactional triggers task-134, double opt-in task-409, outbound events, frequency capping task-104, a send worker task-127). Checked against the code on 2026-12-03.
<!-- SECTION:FINAL_SUMMARY:END -->
