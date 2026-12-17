---
id: TASK-432
title: Editor says a module does not exist when re-reading the module list failed
status: Done
assignee:
  - '@claude'
created_date: '2026-12-15 14:09'
updated_date: '2026-12-17 20:13'
labels:
  - frontend
milestone: m-0
dependencies: []
type: bug
ordinal: 100300
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Found 2026-12-15 by Codex's regression test cc6cf6e (codex-intake by hand; proposal in .claude/codex-intake/PROPOSALS.md, 2026-12-15). A gap in task-405 (Done), whose AC 2 says the no-such-module message appears only when the server lists no such module.

**What happens.** When the editor's stack holds a module type the cached manifests lack, `useModuleManifests` reads the module list again (`frontend/src/api/resources.ts:941-965`). If that read fails (a 503, the network), `settling` turns false as soon as the fetch is no longer in flight (`resources.ts:963`), and the panel then treats "not settling and no manifest" as "the server does not list it" (`frontend/src/screens/VariantEditor.tsx:521-524`), printing "This channel has no module called quote, so it cannot be edited or rendered." A failed read is not such a listing; the module may well exist.

**Decided 2026-12-15 (the user, at triage):** the panel says the module list could not be read, with a Try again button that reads it again. Not a reload instruction: reloading drops unsaved drafts, which task-405 avoided on purpose by keeping the editor mounted. Not a silent endless "Reading…" either. A plain button; styling and keyboard work stay for the later sessions.

**Bringing in Codex's test.** Codex's branch copy of `frontend/src/screens/VariantEditor.test.tsx` is older than main and lacks about 237 lines added since; checking out the whole file makes 10 existing tests fail. Apply only its diff (`git diff cc6cf6e^ cc6cf6e -- frontend/src/screens/VariantEditor.test.tsx | git apply --3way`) and keep main's import line, which already has makeQueryClient and A_BRAND_PROFILE. Codex's test asserts only that the false message is absent; the fix adds the positive assertion for the new text and the retry. It lands together with the fix, failing test first.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 When the re-read of the module list fails, the panel says the list could not be read and never that the channel has no such module
- [x] #2 A Try again button reads the list again; when that read succeeds the module shows its label and fields, with no page reload and no unsaved draft lost
- [x] #3 The no-such-module message still appears when a successful read lacks the type (task-405 AC 2 holds)
- [x] #4 Codex's test from cc6cf6e, brought in by diff, passes and fails with the fix removed; a client test covers the retry; the frontend suite passes
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
1. Bring in Codex's test (cc6cf6e) as a diff, keeping main's import line; its own commit, failing until the fix.
2. useModuleManifests (frontend/src/api/resources.ts): report unread when the re-read for a missing type ended in an error; a paused (offline) read counts as settling, since it has not answered either.
3. VariantEditor module panel: on unread, say the module list could not be read, with a plain Try again button calling the query's refetch. The editor stays mounted.
4. Tests: failed read then Try again shows the fields, with a draft elsewhere in the editor kept; the no-such-module message stays after a successful read (existing task-405 test).
5. Mutation-check, full frontend suite, lint, tsc, build, then a live check on a scratch database.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-17, built as planned (commits 44bd2d5 test, bfd2366 fix). `useModuleManifests` (frontend/src/api/resources.ts) also returns `unread`: a needed type is missing and the last read ended in an error. `settling` now uses fetchStatus instead of isFetching, so a read paused while the browser is offline counts as still reading; before, it led to the same false message (found while building, not in the entry). The module panel (frontend/src/screens/VariantEditor.tsx) shows the alert The module list could not be read. and a plain Try again button that calls the query's refetch, so the editor stays mounted. CampaignDetail uses the hook without needed types and is unaffected.
Tests (VariantEditor.test.tsx): Codex's block brought in by itself; a failed read, a failed retry, then a good one shows the fields with a half-typed subject kept; offline keeps reading and recovers on reconnect. Mutants: never unread, unread after a good read, paused not counted as reading, dead button, retry that remounts the editor; each caught. Frontend 465 passed, lint 0 errors (15 existing warnings), tsc and build clean. Backend untouched, not run.
Live check 2026-12-17, dev app, scratch campaign 13 variant 14: a temporary quote module dropped in, this tab's /modules reads made to answer 503. The panel showed the new message, Try again while still failing kept it, and Try again after recovery showed the Quote label and its field, without a page reload. The draft-kept part was checked by the test only. Cleaned up: module removed from the variant, both files deleted.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
When re-reading the module list fails, the editor now says the list could not be read and offers Try again, instead of claiming the module does not exist; the retry keeps unsaved drafts, and an offline read no longer gives the false message either. Verified by Codex's test plus two new ones, five mutants each caught, the full frontend suite (465 passed), and a live check on a scratch campaign.
<!-- SECTION:FINAL_SUMMARY:END -->
