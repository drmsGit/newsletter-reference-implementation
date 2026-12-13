---
id: TASK-425
title: Recalculate leaves a kept suggested rule on its variant's old language
status: Done
assignee:
  - '@claude'
created_date: '2026-12-13 11:22'
updated_date: '2026-12-13 11:37'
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
- [x] #1 The user has decided whether a surviving suggested block's language is rewritten, and how a hand-edited language is treated; ADR-188 carries it as a dated addendum if needed
- [x] #2 Codex's test from 10c3c12 is on main and fails before the fix
- [x] #3 After the fix, Recalculate updates the language of a surviving suggested block and keeps its thresholds; the full backend suite passes
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-13, decided with the user, question 1: when the variant's language has changed, Recalculate updates only the language field of a kept suggested rule and keeps everything else (thresholds, status, added categories). Not: leave it untouched; not: remove and re-suggest (would lose tuned thresholds).

2026-12-13, decided with the user, question 2: only single-topic suggested rules (the ones Recalculate may also remove) take the variant's language; a widened suggested rule (several categories, the manager's since task-300) is left untouched. A hand-set language on a single-topic suggested rule is overwritten; a manager who wants another language makes a manual rule. Not: all suggested rules; not: storing the original language to detect hand edits.

2026-12-13: ADR-188 addendum 2026-12-13 written by the adr-author agent (only additions, checked by diff). Fix in recalculate_suggested_blocks (backend/app/audience/service.py): a surviving single-category suggested rule takes the variant's current language, keeps its thresholds, and a label ending in ' · old' moves to ' · new'; no language for the variant leaves the rule's own. Codex's test from 10c3c12 failed on main and passes; three more tests: tuned threshold kept and label moved, widened rule untouched, no-language case. Mutation checks: no update, no-language guard, label, threshold overwrite each caught; dropping the explicit single-category check survives as equivalent (a widened rule has no single category, so it never matches a suggestion). Full backend suite 2256 passed, ruff clean. Not checked live: it would need writing a scratch group and changing a profile's language.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Recalculate now gives a kept single-topic suggested rule its variant's current language and keeps its thresholds; widened rules, campaign-wide groups and a variant without a language are left as they are. Decided with the user and recorded as ADR-188's addendum of 2026-12-13; Codex's regression test (10c3c12) lands with the fix.
<!-- SECTION:FINAL_SUMMARY:END -->
