---
id: TASK-423
title: >-
  A demo reset on any second database deletes the dev demo's image files,
  because image folders are removed by brand key in a store every database on
  the machine shares
status: To Do
assignee: []
created_date: '2026-12-12T16:21:06Z'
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
- [ ] #1 A demo reset of one database leaves another database's image files in the shared store untouched, whatever the two have in common in brand keys
- [ ] #2 A reset still removes the image files its own previous demo wrote, so repeated resets of one database do not pile up orphaned files
- [ ] #3 A test resets a second database (or simulates its rows) against a store that already holds files of another database with the same brand keys, and fails on today's code
<!-- AC:END -->
