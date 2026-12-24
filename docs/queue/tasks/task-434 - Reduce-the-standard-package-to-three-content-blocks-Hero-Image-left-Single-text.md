---
id: TASK-434
title: >-
  Reduce the standard package to three content blocks: Hero, Image left, Single
  text
status: To Do
assignee: []
created_date: '2026-12-24 14:06'
updated_date: '2026-12-24 14:26'
labels:
  - backend
  - frontend
  - docs
milestone: m-3
dependencies: []
documentation:
  - >-
    docs/architecture/ADR/ADR-207 — The Standard Package Ships Three Content
    Blocks as Worked Examples.md
type: chore
ordinal: 203250
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Decided by the user on 2026-12-24: the standard package ships three content blocks, as worked examples of how a block is written in MJML. A block a company designs for itself belongs to its own installation. Headline, Image right, Column and CTA leave the package. [[ADR-198 — The Email Block Set Is Seven Blocks, Square Images and Text Links]] set seven blocks and is superseded by [[ADR-207 — The Standard Package Ships Three Content Blocks as Worked Examples]], accepted on 2026-12-24.

It comes before task-419, whose page lists what the package contains.

What the four blocks are tied to, checked 2026-12-24:
- Blocks are files in `storage/modules/email/` (a json manifest, the mjml source and the compiled html).
- `backend/app/demo/editions.py` uses Image right; `backend/scripts/seed_demo_data.py` uses CTA; `backend/scripts/reset_all_data.sql` names several blocks.
- `backend/app/ai/tasks/variant_from_topic.py` and `frontend/src/screens/TopicProposal.tsx:107` alternate Image left and Image right. The user decided on 2026-12-24 that AI drafts use Image left for every record (ADR-141, addendum of that date). The slot's block follows as Image left too; the user was not asked about it separately.
- Tests name the blocks directly, cta by far the most (over twenty files). Quoted-name searches also match fields called headline, so count by use, not by grep.
- Only Column uses the pairing in `backend/app/rendering/service.py` (`lay_out`).

What could break: a saved variant, or a reconstruction of an earlier send (ADR-183), that uses a removed block can no longer render it. The user, 2026-12-24: deleting is fine now, because everything is still test data and no real email is sent; on a live platform a block should be archived instead. Archiving is not part of this task: the retired mark that did it was removed with task-381.

The four blocks are copied to the own installation before they are deleted here. Editorial and the visible header and footer stay and are not counted among the three, because AI drafts write into Editorial (ADR-207).

Companies can start from MJML's own examples (https://mjml.io/templates, https://mjml.io/try-it-live). Those are layouts, mostly whole emails, and need adapting to a block; the documentation should show how. The template repository states no licence, so the documentation links to the examples and copies none of them.

Found while drafting ADR-207, read in the code and not run:
- A send planned before the removal can fail when it fires: `missing_required_in_frame` (`backend/app/rendering/frame.py:453`) hands a missing manifest to `required_when_shown`, which reads `.variables` on None. The draft's author reports the same gap in `_picks_for_slot`.
- A variant that still holds a removed block appears to go out with a gap where the block was. The planning route was not traced in full.
- Every earlier email delivery will report changed templates, because the fingerprint covers the whole channel folder.
- Shipped and own blocks share one folder, so an upgrade that deletes a shipped block can delete a company's kept copy.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The add-module offer lists Hero, Image left and Single text as content blocks, beside Editorial, the visible header and the footer
- [ ] #2 The four removed blocks are kept for the own installation and render there
- [ ] #3 Demo data, demo editions and AI drafts use only blocks that ship
- [ ] #4 The documentation on adding a block uses the three as its worked example
- [ ] #5 The documentation on adding a block links to MJML's live examples and shows how one section becomes a block
- [ ] #6 After the removal and a data reset, no variant or planned send holds a removed block, and a test covers what happens if one does
- [ ] #7 AI drafts place every record in an Image left block, and the topic proposal screen says so
<!-- AC:END -->
