---
id: TASK-425
title: Recalculate leaves a kept suggested rule on its variant's old language
status: To Do
assignee: []
created_date: '2026-12-13 11:22'
labels:
  - backend
  - needs-adr
dependencies: []
type: bug
ordinal: 100500
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Found by Codex (commit 10c3c12 on codex/regression-tests; its note is the untracked, unnumbered doc-37 about recalculation and variant language, source 0e4bd69), confirmed against main on 2026-12-13.

What goes wrong: a system-suggested audience rule is created for a variant whose brand profile speaks en. The profile then changes to de, and the manager runs Recalculate. The rule survives because its category is still covered, but it keeps language ["en"]. The ADR-188 addendum of 2026-10-18 says Recalculate follows the source variant, its topics and its language, so the rule should now say ["de"]. Existing tests miss it because they remove all original blocks before recalculating.

Why it is not a plain fix: recalculate_suggested_blocks in backend/app/audience/service.py (docstring at service.py:1579) says on purpose that a surviving category's suggested block is left untouched, preserving any threshold the manager already tuned on it. Refreshing the language means editing a surviving block in place. Two questions must be settled first: (1) does only the language term change, with every threshold kept; (2) what if the manager changed the language by hand (Codex's note leaves manual edits out of scope). The likely answer is a dated addendum line to ADR-188 (via the adr-author agent): Recalculate rewrites only the language term of a surviving suggested block, and keeps thresholds. Confirm with the user before writing it.

The failing test exists: test_recalculate_refreshes_language_on_a_surviving_topic in Codex's new file backend/tests/test_audience_variant_recalculation.py (apply the diff of 10c3c12, not the branch). It lands together with the fix.

Housekeeping: Codex's note for this batch clashes with main's doc-37 and needs the next free doc number; Claude does not write in docs/queue/docs/, so Codex or the user renumbers it.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The user has decided whether a surviving suggested block's language is rewritten, and how a hand-edited language is treated; ADR-188 carries it as a dated addendum if needed
- [ ] #2 Codex's test from 10c3c12 is on main and fails before the fix
- [ ] #3 After the fix, Recalculate updates the language of a surviving suggested block and keeps its thresholds; the full backend suite passes
<!-- AC:END -->
