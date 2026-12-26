---
id: TASK-444
title: An integration can read who received a send without the broad view permission
status: To Do
assignee: []
created_date: '2026-12-26 09:24'
labels:
  - backend
  - nice-2027
dependencies: []
type: feature
ordinal: 221930
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Decided with the user on 2026-12-26 (task-119, point 5 of the list of what the package promises other systems; [[ADR-142 — Autonomous Workflows and the Automation Boundary]], addendum 2026-12-26).

**Today.** An integration that plans and sends can read the send itself with `sends.plan`, but not who got it: `GET /delivery/send-instances/{send_instance_id}/executions` is not in `MACHINE_READS` (`backend/app/auth/policy.py`), so it needs `view`. That also opens the list of recipients and everything else a viewer sees. Found by the reader-queue trial of 2026-12-24, which worked with four narrow permissions until this one read.

**Wanted.** A system that starts a send can read its per-person result with a narrow permission.

**For the final-design pass:** whether an existing permission covers it (`sends.plan` or `sends.execute`, through `MACHINE_READS`) or a new one is needed. The table's rule is that a machine may read back what its write permission covers; who received a send is a fact about people, so [[ADR-166 — Inbound Machine Callers Are Authenticated Principals]] and its addendum have to be read for it. Also which fields the answer needs: the person's external id and the status, and no address.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 An integration without view can read each person's delivery status for a send of its own brand
- [ ] #2 The same integration still cannot list recipients or read their addresses
<!-- AC:END -->
