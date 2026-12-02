---
id: TASK-336
title: >-
  Restoring or comparing old content versions is promised by ADR-128 and tracked
  nowhere
status: To Do
assignee: []
created_date: '2026-10-09T18:13:00Z'
updated_date: '2026-12-01T14:10:47Z'
labels:
  - backend
  - frontend
  - after-golive
dependencies: []
priority: parked
type: feature
ordinal: 402600
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
**[Feature, parked]** A content record's versions are listed read-only on its page (Content Write Surface decision 3), but nobody can restore an older version or compare two. The Content Write Surface final design pass deferred both by the user's choice (docs/architecture/interview-prep/Content Write Surface - final design pass.md:71-73, :120). ADR-128 names restoration as part of the versioning design. So the architecture promises something no task tracks.

Filed on the user's decision in the 2026-10-09 interview-review triage, so the promise stays visible. Parked: it must be prioritised before anything else happens to it.
<!-- SECTION:DESCRIPTION:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-01: tier C (after the pilot's go-live, or only when a client asks or pays) in docs/business/ROADMAP-2027.md; ordinal moved to the new 4xxxxx range.
<!-- SECTION:NOTES:END -->
