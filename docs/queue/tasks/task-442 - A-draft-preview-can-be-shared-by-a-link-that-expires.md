---
id: TASK-442
title: A draft preview can be shared by a link that expires
status: To Do
assignee: []
created_date: '2026-12-25T16:39:39Z'
labels:
  - backend
  - frontend
  - nice-2027
dependencies: []
documentation:
  - >-
    docs/architecture/ADR/ADR-211 — A Draft Preview Can Be Shared by an Expiring
    Link.md
type: feature
ordinal: 222100
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Decided 2026-12-25 (ADR-211, from task-230). Someone without an account, such as an agency or a legal reviewer, can only see a draft today through a test send. The link shows one draft to anyone who has it, so it must show no real person and must be possible to withdraw. Who may create one is left to the final-design pass.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Someone without an account can open the link and sees the draft read-only, with sample data and no real recipient
- [ ] #2 The link stops working after 7 days
- [ ] #3 A withdrawn link stops working at once
- [ ] #4 The link opens nothing else on the platform
<!-- AC:END -->
