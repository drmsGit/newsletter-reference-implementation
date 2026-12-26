---
id: TASK-448
title: >-
  Repeating the first person's old push sign-up takes a shared browser back from
  the second
status: To Do
assignee: []
created_date: '2026-12-26 12:41'
labels:
  - backend
dependencies: []
type: bug
ordinal: 100200
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Found while designing task-447 and reproduced on 2026-12-26 in the test database.

**The defect.** Two people use one browser. Anna signs up for push, then Ben does, and `subscribe` (`backend/app/recipients/push.py`) moves the browser to Ben: ADR-205 point 2, whoever subscribed in it last holds it. When the website repeats Anna's old request, the browser moves back to her: her address turns active again and Ben's invalid. Anna's notifications then appear for whoever uses the browser, and Ben gets none.

task-447 fixed the same kind of repeat for consent. This is about the address, which its rule deliberately leaves out: the address is stored in every case.

**A direction, not decided.** Keep `accepted_at` with the address as well, and move a browser between people only for a later yes than the one that holds it. Open: what happens when no time is sent, and whether the time belongs in the address value or a column. Goes to the user in the final-design pass.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Repeating the first person's older sign-up leaves the browser with the second person
- [ ] #2 A later sign-up by the first person moves the browser back to them
<!-- AC:END -->
