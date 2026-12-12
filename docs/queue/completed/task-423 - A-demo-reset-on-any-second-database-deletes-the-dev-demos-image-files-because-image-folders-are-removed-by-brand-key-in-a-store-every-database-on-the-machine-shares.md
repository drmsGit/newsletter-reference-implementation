---
id: TASK-423
title: >-
  A demo reset on any second database deletes the dev demo's image files,
  because image folders are removed by brand key in a store every database on
  the machine shares
status: Done
assignee:
  - '@claude'
created_date: '2026-12-12T16:21:06Z'
updated_date: '2026-12-12 16:44'
labels:
  - backend
milestone: m-0
dependencies: []
type: bug
ordinal: 100350
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Found 2026-12-12 while checking task-404's figures (AC #5): a demo reset run on a scratch database (`DATABASE_URL` pointed at a new `app_demoscratch`, so the live demo served through ngrok was not touched) emptied `storage/assets/` of the dev demo. All 80 image files were gone and `/media/<token>` would have answered 404 for every image of the demo. They were restored the same day byte for byte from `scripts/demo/images` (matched to each dev asset row by label and size, written under the row's token; the dev database was only read), and the demo serves them again. Nothing is lost now; the hazard stays.

**Why it happens.** `run` begins with `remove_image_files(empty(db))` (backend/app/demo/reset.py:246). `empty` returns every brand key in the database it empties (reset.py:80-92), and `remove_image_files` deletes `<store root>/<brand key>/` for each (reset.py:110-118). The store root is not per database: `LocalAssetStore` takes `ASSETS_DIR` or else the repo's `storage/assets` (backend/app/assets/store.py:15-21). Brand keys are not per database either: every database has the default brand under the same key, and the demo adds `grathaus-touren` (reset.py TOUREN_KEY). So a reset of any other database that does not also set `ASSETS_DIR` removes the dev database's folders, and then writes its own files beside them under new tokens. Emptying the scratch database afterwards (to clean up) removed those too, which is how the store ended up empty. The first scratch reset already deleted the dev folders: `main`'s import creates the default brand in an empty database, so `empty` returned its key.

**Who is exposed.** Not the test suite: conftest points `ASSETS_DIR` at a temporary directory (`TEST_ASSETS_DIR`), so `test_demo_reset`'s full run and its clean-up at tests/test_demo_reset.py:248-252 touch only that. Exposed is anyone who runs `scripts/demo_reset.py` against a second database on the same checkout: the trailer pre-production checks did exactly that ("run twice against a demo reset on a scratch database", task-404, 2026-10-17), and the `trailer_capture` copy (TRAILER-BRIEF section 15) shares the same store, so a reset there would take the dev demo's images with it, and a reset of the dev demo takes the capture copy's. The guard in scripts/demo_reset.py refuses only test databases (`_test` in the name, pytest, CI).

**Options, not decided here.** (1) The reset removes only the files its own asset rows name (collect the tokens before the TRUNCATE and delete `<key>/<token>` for those), so another database's files beside them survive; this is the narrow fix and keeps the store layout. (2) The store root carries the database name (e.g. `storage/assets/<database>/<brand key>/<token>`), separating databases entirely; wider, it moves every existing file and touches `store.py`, `public.py`, `inline.py` and the asset service. (3) The script refuses unless the database is the configured dev one, or unless `ASSETS_DIR` is set for any other; cheapest, but a rule a person must remember. (1) is probably right; (3) can come with it as the error message. Whatever is chosen, the clean-up at the end of a scratch check (`empty` then `remove_image_files`) is the same code path and must become safe too.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 A demo reset of one database leaves another database's image files in the shared store untouched, whatever the two have in common in brand keys
- [x] #2 A reset still removes the image files its own previous demo wrote, so repeated resets of one database do not pile up orphaned files
- [x] #3 A test resets a second database (or simulates its rows) against a store that already holds files of another database with the same brand keys, and fails on today's code
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
1. empty() collects (brand key, token) of its own asset rows before the TRUNCATE and returns them (option 1).
2. remove_image_files() deletes only those files, then a brand folder only if it is left empty.
3. Tests: a planted file of another database under the same brand key survives a full run (fails on today's code); a reset removes the files its own rows name (AC 2).
4. Option 3 (refusal) left out: with option 1 it would only be a rule to remember.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-12, option 1 built. empty() now collects (brand key, token) for every asset row of its own database before the TRUNCATE (backend/app/demo/reset.py, empty), and remove_image_files() deletes exactly those files, then a brand folder only if it is left empty. The call remove_image_files(empty(db)) is unchanged, so the run and the scratch clean-up (tests/test_demo_reset.py finally block) both became safe. Option 3 (refusing unless ASSETS_DIR is set) was left out: with option 1 it would only be a rule to remember. Accepted leftovers: files on disk that no asset row names (orphans from older resets, or a run that failed after its TRUNCATE) are no longer swept.

Test: the full-run test plants a file under the default brand's key as another database would (the same key every database has) and uploads one image of its own first; after run() the planted file is byte-identical and the own file is gone. On the old code it failed with FileNotFoundError on the planted file. Mutation checks: deleting nothing fails on the own-file assertion; deleting the whole folder again fails on the planted file. Full backend suite: exit 0, 2249 passed (the mode-names check passes only with the parallel session's uncommitted fix in the working tree).
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
A demo reset now removes only the image files its own database's asset rows name, plus a brand folder left empty, instead of whole brand folders in the store every database on the machine shares. Verified by the full-run test in tests/test_demo_reset.py (fails on the old code; two mutants caught) and the full backend suite (exit 0, 2249 passed).
<!-- SECTION:FINAL_SUMMARY:END -->
