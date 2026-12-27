---
id: TASK-450
title: >-
  A send held for approval can be left without a request when the worker dies in
  between
status: Done
assignee: []
created_date: '2026-12-27 08:50'
updated_date: '2026-12-27 08:58'
labels:
  - backend
dependencies: []
documentation:
  - >-
    docs/architecture/ADR/ADR-213 — Large Sends Run in Portions Through a
    Worker.md
type: bug
ordinal: 105300
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Found by Codex (ab74444, source e8be6a6, task-127.2). A send an integration fired grows over that integration's limit before it begins. backend/app/delivery/queue.py _hold puts the send back to its earlier status and commits, and only then writes the approval request. A worker that dies between the two leaves a send that is neither under way nor waiting for a person: nobody is mailed, nobody is told, and no other worker picks it up.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 The status and the approval request are saved together or not at all
- [x] #2 After a worker died there, another worker holds the send and nobody is mailed
- [x] #3 A send that already has an open request still returns to its earlier status
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Verified 2026-12-27: the Codex test failed before and passes now, own tests beside it, full suite passed, deliberate breaks caught.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
The status and the approval request are saved in one transaction, so a worker that dies there leaves the send under way for the next worker. A send whose request was already open is put back as well. ADR-213, addendum 2026-12-27.
<!-- SECTION:FINAL_SUMMARY:END -->
