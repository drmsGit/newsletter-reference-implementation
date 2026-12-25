---
id: TASK-435
title: Archive a content block on a live platform instead of deleting it
status: To Do
assignee: []
created_date: '2026-12-24T14:40:00Z'
updated_date: '2026-12-25T16:40:04Z'
labels:
  - backend
  - frontend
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
The user, 2026-12-24: "in live platforms I'd recommend to archive content blcoks instead of deleting them." [[ADR-207 — The Standard Package Ships Three Content Blocks as Worked Examples]] point 9 records the recommendation; its addendum of 2026-12-24 records how.

**Why it matters on a live platform.** Deleting a block's files leaves a gap in saved emails that use it, may make a planned send fail when it fires (`missing_required_in_frame`, `backend/app/rendering/frame.py`, read in the code and not run), and means a past delivery cannot be rebuilt in full. It should be there before the first live installation, so it sits before task-419 (v1.0).

**The user's simpler design, 2026-12-24** (replaces the first version of this text, which asked for a mark in a manifest and a possible screen):
- A developer adds a block by dropping its files into the folder, and archives it by moving them into an archive folder. No screen, no setting, no database field.
- Old emails still find the block there.
- The email builder no longer offers it.
- Someone who edits an old email that uses it, or duplicates its campaign, has to choose a different block ("maybe", in the user's words).

**Confirmed by the user, 2026-12-24 ("Yes, keep it marked"):** one rule for the last point. An archived block renders what is already planned or sent; anything new needs a current block. In a draft or a copy the block stays in its place, marked as archived, and planning a send is refused until it is replaced or removed. That keeps its position and content, where dropping it from a copy would lose both without a word.

**Where it lands** (read in the code 2026-12-24, not run):
- `backend/app/modules/registry.py`: discovery reads only the files directly in a channel's folder, so an archive subfolder is ignored today and its blocks would be unknown. It has to read that folder too. `get_manifest` (used to render) then finds an archived block, and `list_manifests` (used to offer) leaves it out: the split exists already.
- `get_template_html` and the pair template in `backend/app/rendering/service.py` build the path from the channel folder and need the archive folder as well.
- `frontend/scripts/build-modules.mjs` reads only the channel folder. `_mjml_head.html` is collected from every block, so archived ones must still count, or their columns may stop stacking on a phone.
- `_refuse_module_type` in `backend/app/campaigns/service.py` refuses unknown blocks; it has to refuse archived ones too.
- The block's fields stay defined in `storage/fields.json`.
- The content record form takes its fields from `list_manifests` too (`content_field_groups` and `catalogue_fields`, `backend/app/content/service.py:142` and `:228`), as do AI drafting and translation of a record. If that list leaves out archived blocks, a field only an archived block uses disappears from the form, while drafts may still show it: archiving Single text would hide "Body text (long)". *Proposed:* keep such a field visible.
- The templates fingerprint (`backend/app/rendering/frame.py:97`) reads only the channel folder, so a later edit to an archived template would go unreported unless the archive folder is included.
- *Proposed:* if an upgrade puts the same block back in the main folder, the archived one wins.

Task-381 (commit `6ce82c5`) removed an earlier version of this, a `retired` key in the manifest.

Recorded in ADR-207, addendum of 2026-12-24. The folder's name and the wording of the mark are left to the final-design pass.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Moving a block's files into the archive folder is all it takes to archive it, and moving them back undoes it
- [ ] #2 An archived block is not offered in the email builder or placed by an AI draft, and adding it is refused with a clear reason
- [ ] #3 Planned sends and past deliveries that use it render as before, on a phone too
- [ ] #4 A draft or a duplicate that holds it says so and asks for a different block
- [ ] #5 Archiving a block hides no text already written in a content record
- [ ] #6 Planning any new send whose snapshot or variant holds an archived block is refused, naming the block, and leaves no send, executions or snapshot behind
- [ ] #7 If the same block is also in the main folder, all its files come from the archived copy and the platform reports both paths
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-25: the user confirmed that the archived copy wins and that two copies are reported (ADR-207 addendum 2026-12-25). The refusal criterion comes from Codex's note doc-46: today a send can be planned from an older snapshot without opening the editor (prepare_send_from_audience and create_send_instance in backend/app/delivery/service.py do not look at the module types).
<!-- SECTION:NOTES:END -->
