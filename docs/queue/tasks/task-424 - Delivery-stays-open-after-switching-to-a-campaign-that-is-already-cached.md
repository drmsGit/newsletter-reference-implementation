---
id: TASK-424
title: Delivery stays open after switching to a campaign that is already cached
status: To Do
assignee: []
created_date: '2026-12-13 11:22'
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
- [ ] #1 Codex's test from 1a4ae0c is on main and fails before the fix
- [ ] #2 After the fix, every campaign view starts with Delivery folded, including one reached from an opened campaign whose data is cached
- [ ] #3 The frontend suite, lint and build pass
<!-- AC:END -->
