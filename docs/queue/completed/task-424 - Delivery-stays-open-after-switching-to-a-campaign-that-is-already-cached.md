---
id: TASK-424
title: Delivery stays open after switching to a campaign that is already cached
status: Done
assignee:
  - '@claude'
created_date: '2026-12-13 11:22'
updated_date: '2026-12-13 11:28'
labels:
  - frontend
dependencies: []
type: bug
ordinal: 100400
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Found by Codex (commit 1a4ae0c on codex/regression-tests, note doc-37 on main), confirmed against main on 2026-12-13.

What goes wrong: the manager opens Delivery on one campaign's Results, then follows a link to another campaign that is already in the query cache. The destination's Delivery button shows aria-expanded=true and the Recipients column is visible. Every campaign view should start with Delivery folded, showing only nonzero problem figures such as Complaints (the 2026-10-18 DESIGN.md decision on the initial fold state, delivered by task-58 and task-372, both Done).

Why: the fold state is a plain useState(false) in frontend/src/screens/CampaignDetail.tsx:217. The route /campaigns/:id keeps the same component instance when only the id changes. When the data is already cached there is no loading state to unmount it, so the open state carries over to the next campaign. On an uncached campaign the loading state hides the bug.

Fix: reset the fold state when the campaign changes, most simply by giving the results section key={campaignId}, or by resetting open on an id change. Prefer the key, since any other local state in that section has the same problem.

The failing test already exists: Codex's "starts with Delivery folded after switching to a cached campaign" in frontend/src/screens/CampaignDetail.test.tsx (in Codex's diff of 1a4ae0c; apply the diff, not the file, since the branch carries old history). It failed on main bbc9962 (15 passed, 1 failed). Its companion, "keeps a reported complaint visible with Delivery folded", already passes. The failing test lands together with the fix, never alone.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Codex's test from 1a4ae0c is on main and fails before the fix
- [x] #2 After the fix, every campaign view starts with Delivery folded, including one reached from an opened campaign whose data is cached
- [x] #3 The frontend suite, lint and build pass
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
1. Apply Codex's 1a4ae0c test diff and confirm the new test fails. 2. Key CampaignResults by the campaign id in CampaignDetail.tsx (the fold state now lives at frontend/src/components/CampaignResults.tsx:26, not CampaignDetail.tsx:217). 3. Mutation-check, run the frontend suite, lint and build.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-13: the fold state now lives in frontend/src/components/CampaignResults.tsx:26 (the description's CampaignDetail.tsx:217 was stale). Fix: CampaignDetail.tsx keys CampaignResults by the campaign, key=results-<id>. A bare key={id} was tried first and broke: BlankVariant in the same fragment is keyed by the bare id, React warned about duplicate keys and left the old Results table in the page. Codex's test failed on main (aria-expanded true), passes with the fix; mutant without the key fails it again. Frontend 462 tests pass, the two files lint clean, tsc and build pass. Live check on the dev data, read-only: Delivery opened on Herbstauftakt, switched to the cached Huettensaison-Finale, Delivery folded, one Results table.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Each campaign's Results now starts with Delivery and Engagement folded, including a campaign already in the cache: CampaignDetail keys CampaignResults by the campaign (results-<id>, so it does not clash with BlankVariant's bare-id key). Codex's regression test from 1a4ae0c lands with the fix.
<!-- SECTION:FINAL_SUMMARY:END -->
