---
id: TASK-411
title: Erasing a person, built to the deletion policy task-136 sets
status: To Do
assignee: []
created_date: '2026-12-01T14:10:01Z'
labels:
  - backend
milestone: m-2
dependencies:
  - TASK-136
documentation:
  - docs/business/ROADMAP-2027.md
type: feature
ordinal: 202300
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Roadmap 2027, tier A, opened 2026-12-01. The own website will hold real subscribers, and the pilot client's data protection officer will ask what happens when a person asks to be deleted. Today nothing builds it: PRESENTATIONS-2026-11.md notes 'deleting a person (task-136 decides the policy; nothing builds it yet)'. ADR-154 (Erasure and Retention) and ADR-153 (audit records carry ids, not contact details) set the frame; task-136 sets the policy this task implements.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A person can be erased on request, with the action in the audit log and who did it
- [ ] #2 After erasure no contact detail of the person remains outside what the policy keeps on purpose
- [ ] #3 Snapshots and delivery records follow the policy, and the test shows which is kept and why
- [ ] #4 The operator guide says how to run an erasure
<!-- AC:END -->
