---
id: TASK-451
title: >-
  An alert about an earlier run of a send still goes out after the send was
  started again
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
ordinal: 105400
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Found by Codex (86078f2, source 53666ee, task-127.10). A failed send is noted, and started again before the note is mailed (30 seconds, or up to 60 minutes when the mail provider refused). backend/app/delivery/notices.py _still_needs_somebody only asks whether the send is under way right now, so once the second run has ended the old alert goes out beside the new one, or alone although everybody was mailed.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Starting a send closes its older alerts that were not mailed yet
- [x] #2 A send that went well the second time sends no alert
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Verified 2026-12-27: the Codex test failed before and passes now, own tests beside it, full suite passed, deliberate breaks caught.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Starting a send closes its older alerts that were not mailed yet, except a request waiting for approval. ADR-213, addendum 2026-12-27.
<!-- SECTION:FINAL_SUMMARY:END -->
