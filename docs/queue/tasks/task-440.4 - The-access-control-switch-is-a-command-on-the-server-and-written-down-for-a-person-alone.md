---
id: TASK-440.4
title: >-
  The access-control switch is a command on the server, and written down for a
  person alone
status: To Do
assignee: []
created_date: '2026-12-27 17:05'
labels:
  - backend
  - docs
dependencies: []
parent_task_id: TASK-440
type: feature
ordinal: 201640
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Fourth step of task-440, approved by the user 2026-12-27. The switch sits on the old users page, so anyone who may manage users can turn off all protection in a browser. It becomes a command that works only on the server and is recorded in the audit log. The user asked for the command to be written down with an explanation they can follow alone, without an AI: what it does, when to use it and when not, the exact lines to type, how to see the state, how to turn it back on, and what to do when nobody can sign in. ADR-150 (addendum with point 5, the switch stays on the old page) needs a dated addendum.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The command shows, turns off and turns on access control, and each change is in the audit log
- [ ] #2 The web route is gone
- [ ] #3 docs/reference-deployment.md explains it step by step for a person without help
- [ ] #4 The steps were followed as written on a test installation
<!-- AC:END -->
