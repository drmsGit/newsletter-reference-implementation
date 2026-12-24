---
id: TASK-435
title: Archive a content block on a live platform instead of deleting it
status: To Do
assignee: []
created_date: '2026-12-24 14:40'
updated_date: '2026-12-24 14:40'
labels:
  - backend
  - frontend
  - needs-adr
milestone: m-3
dependencies: []
documentation:
  - >-
    docs/architecture/ADR/ADR-207 — The Standard Package Ships Three Content
    Blocks as Worked Examples.md
type: feature
ordinal: 203275
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
The user, 2026-12-24: "in live platforms I'd recommend to archive content blcoks instead of deleting them." [[ADR-207 — The Standard Package Ships Three Content Blocks as Worked Examples]] point 9 records the recommendation and says the platform cannot do it. The user asked for this task the same day.

**Why it matters on a live platform.** Deleting a block's files leaves a gap in saved emails that use it, may make a send planned before the deletion fail when it fires (`missing_required_in_frame`, `backend/app/rendering/frame.py`, read in the code and not run), and means a past delivery that used it cannot be rebuilt in full. Archived means: no longer offered to add, still rendered where it is already used. It should be there before the first live installation, so it sits before task-419 (v1.0).

**It existed once.** A `retired: true` key in a block's manifest did this for Single Stack (ADR-198 point 5, now superseded) and was removed with it by task-381, commit `6ce82c5`. That commit shows every place it touched: the manifest dataclass and allowed keys, `list_manifests(offered=True)`, `_refuse_module_type`, the API's module manifest and the tests. A module already of a retired type could still be edited, and duplicating an email kept it.

**To decide first, hence needs-adr:**
- Where the mark lives. In the manifest it sits in a file the package ships, so archiving a shipped block means editing a file the next upgrade may overwrite. ADR-201 expects a company's changes in files an upgrade leaves alone.
- Who archives: whoever maintains the installation, in a file, or a manager on a screen.
- What a duplicated campaign or variant does with an archived block. The old mechanism copied it.
- Whether AI drafts and the block set of `variant_from_topic.py` must skip archived blocks.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 An archived block is not offered when adding a block, and adding it or switching to it is refused with a clear reason
- [ ] #2 Saved emails, planned sends and past deliveries that use an archived block render as before, and the block can still be edited in place
- [ ] #3 Archiving can be undone
- [ ] #4 Archiving a shipped block survives an upgrade of the package
- [ ] #5 An AI draft never places an archived block
<!-- AC:END -->
