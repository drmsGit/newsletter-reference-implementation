---
id: TASK-405
title: >-
  A module dropped in while the manager app is open is offered under its file
  name, then reported as one that does not exist, until a page reload
status: Done
assignee:
  - '@claude'
created_date: '2026-10-17T17:34:00Z'
updated_date: '2026-12-12 16:58'
labels:
  - frontend
milestone: m-0
dependencies: []
type: bug
ordinal: 100400
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Surfaced 2026-10-17 by the trailer pre-production checks (a side session's results file, docs/design/trailer/PREPRODUCTION-CHECKS.md section 5.1, with sections 5.0 and 9 item 3): a block dropped into storage/modules/email while the manager app was open, on a scratch database. Re-checked on main (cf3fab0) by reading the code.

**What happens.** Two sources feed the editor's module picker and its module panel, and they go stale on different clocks. The composition's `accepted_module_types` comes from the server on every load (backend/app/campaigns/service.py:1434-1437, from `list_manifests(channel)`). The manifests come from `useModuleManifests` (frontend/src/api/resources.ts:927-937), cached with `staleTime: Infinity`, with the comment "Manifests are files the backend reads at startup. Cached until a page reload". That premise is stale for new files: the modules registry compares the folder's newest modification time on each request and rescans when it changed (backend/app/modules/registry.py:404-420, read through `list_manifests` at :434), so a dropped file is served on the very next request without a restart; the checks confirmed it on the running app, and the strategy registry does the same (backend/app/decision/strategies/registry.py:48-69). Once the composition reloads, the picker lists the new type, but takes its name from the manifest map and falls back to the type id (frontend/src/screens/VariantEditor.tsx:450-453), so it is offered as `quote`, not "Quote". Adding it works. The module's panel then finds no manifest and prints "This channel has no module called quote, so it cannot be edited or rendered." (VariantEditor.tsx:504-514), and the stack row reads `quote · Typed in`. That message is false: the module exists, and the preview renders it. A page reload fixes everything (label, fields, hints).

**Why it matters.** This is exactly the moment the project's "drop a file and it is there" claim is shown (trailer scene S13), and the viewer, or a developer trying it for the first time, reads a failure that is not one. The checks' honest sequence for the film is "files, build, reload the page, then Quote in the list", which is the workaround the film would have to carry. The asymmetry is the cause: ids are fresh, labels and fields are not. The strategy list has the same cache (resources.ts:1616-1621) and fails quietly instead, by simply not offering the new strategy until a reload; the content-fields read too (resources.ts:1218). The AI-task and provider lists live in the settings read, which is not cached that way and refetches on focus, which is why those two appear without a reload.

**A recorded decision is reversed here.** task-334 item 1 (docs/queue/completed) wrote the page-reload boundary into the comments on purpose, "keep in POC", from the 2026-10-09 interview review, Client Q2, on the reasoning that manifests do not change under a session. New evidence: with the drop-a-file story they do. Read that item before changing the cache, and update its comments, which this task makes wrong. No ADR governs the cache.

**Where the fix could land, not decided.** (a) When the composition names a type the cached manifests lack, refetch the manifests once, then the picker and panel agree; the smallest, and the cache stays. (b) Drop `staleTime: Infinity` for manifests and refetch on window focus as the settings read does; simpler, with a larger, repeated read of field lists. (c) Keep the cache and offer only types that have a manifest, which hides a fresh module until a reload and is the worst answer for the story. Say in the task notes whether the strategy list and the content fields get the same treatment.

Not a duplicate: task-334 only changed the comments; TASK-398 is about labels in reasons and help text, not about this.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 With the editor open, a module file dropped into storage/modules/email is offered under its label, and once added shows its fields, without a page reload
- [x] #2 The message that a channel has no module called X appears only when the server lists no such module
- [x] #3 The comments that say manifests are read at startup and cached until a reload say what holds now
- [x] #4 A client test: a composition that names a type the cached manifests lack leads to a refetch, then the label and fields show; it fails without the fix
- [x] #5 The task notes say whether the strategy list and the content fields get the same treatment, and why
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Option (a): useModuleManifests takes the types the screen needs; a type the cache lacks makes it read the manifests once for that set, and the panel says it is reading instead of calling the module missing. The editor stays mounted, so drafts survive.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-12, option (a) built (frontend/src/api/resources.ts useModuleManifests; frontend/src/screens/VariantEditor.tsx). The editor passes the accepted types plus the stack's types; a type the cached manifests lack triggers one read again for that missing set (a ref holds the set already asked for, so a type the server truly lacks is asked about once, not in a loop), and settling is true meanwhile. The editor is not replaced by a loading state while settling, because that would unmount it and drop unsaved drafts; only the panel of a module without a manifest says Reading this module from the server. The false message now appears only after the fresh read still lacks the type (AC 2). Cache comments rewritten (AC 3); task-334 item 1's keep-in-POC boundary is reversed for new types only, a manifest that changes in place (new fields on a known type) still needs a reload.

AC 5, the strategy list and the content fields keep their cache unchanged: option (a) needs a second, fresher source that names an entry the cached list lacks, as the composition's accepted_module_types does for modules. Nothing names a new strategy or a new content field before its own list does, so there is no trigger to read again on; the honest alternative is option (b), refetch on focus, which is a separate choice. Their comments now say so. The campaign page's preview sheet passes no list; it shares the cache, so it is fresh once the editor has read again.

Tests (VariantEditor.test.tsx): a cache seeded before the drop and a server that lists quote: the panel first says it is reading (server answer held), never that the module is missing, then shows the Quote text field and the picker offers Quote, one read of /modules. And a server that still lacks quote: the message appears after exactly one read. Both failed on the old code. Mutants: no refetch (2 fail), settling always false (1 fails); dropping the once-per-set guard survives because the effect re-runs only when the missing set changes, so it is equivalent for looping. Frontend: 460 passed, lint 0 errors (15 existing warnings), build passes, tsc clean.

Not done: AC 1 live, a real file dropped into storage/modules/email with the editor open in the running app, on a scratch campaign. Left open until that check runs.

Live check 2026-12-12 on main ff92a7a, api and client through the preview, signed in with a dev log code. Scratch campaign 13 task-405 live check, variant 14, opened in the editor (module list read once). Then quote.json and a hand-written quote.html (the two-file route, no build) were dropped into storage/modules/email. Leaving the editor to the campaign page and coming back by in-app links (no page reload, a window marker survived): the module list was read a second time, the picker offered Quote by its label, Add put Quote, Typed in on the stack, and the panel showed Text (required) and Heading, with no has-no-module message. Cleaned up: the Quote module removed from the variant, both files deleted (git status of storage clean). Campaign 13 stays as an empty draft named task-405 live check; campaigns have no delete.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
A module file dropped in while the editor is open is now offered by its label and edited with its fields, without a page reload: the manifests hook reads the module list again once for a type it lacks, and calls a module missing only when the fresh list still lacks it. Verified by two client tests (fail on the old code, two mutants caught), the full frontend suite (460 passed, lint 0 errors, build passes), and a live check in the running app on scratch campaign 13.
<!-- SECTION:FINAL_SUMMARY:END -->
