---
id: TASK-411
title: Erasing a person, built to the deletion policy task-136 sets
status: To Do
assignee: []
created_date: '2026-12-01T14:10:01Z'
updated_date: '2026-12-27T18:28:36Z'
labels:
  - backend
milestone: m-2
dependencies:
  - TASK-136
  - TASK-437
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
- [ ] #5 Personal texts in delivery records are cleared for the erased person even where a company keeps its history
- [ ] #6 No pause, legal block, company-wide refusal or unsubscribe record of the person is left after erasure
- [ ] #7 The operator guide says that the person must also be erased in the CRM and every other connected system
- [ ] #8 After erasure the unsubscribe link and its token are gone from the person's delivery records too, not only from the lookup
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-25: task-136 is decided (ADR-209 and the ADR-154 addendum of that day). Personal texts in delivery_record["personal"] are always cleared, also under ADR-154's documented variation. The pause log of task-437 is one more place erasure must reach.

2026-12-26: erasure keeps nothing to recognise the person by. If the CRM supplies them again, they arrive as a new person (ADR-154, addendum of that day).

2026-12-26 (from task-127.2): delivery_executions.address_key holds an unsalted SHA-256 of the address a send went to, so that two people sharing one address get one mail. It is personal data on a row ADR-154 describes as holding internal ids only. It is needed until the send can no longer be retried. Cover it here: clear it when history is kept without the person, and with old sends.

2026-12-27, added with the user from Codex doc-52: the full link with its token is also stored in delivery_record["unsubscribe"] (footer_for, backend/app/subscriptions/service.py; _record_outcome, backend/app/delivery/service.py). To decide in the final-design pass: what a rebuilt mail shows once its hash can no longer match.
<!-- SECTION:NOTES:END -->
