---
id: TASK-311
title: >-
  Should unused imports (Ruff F401) block CI? — a widening of ADR-190's blocking
  set
status: To Do
assignee: []
created_date: '2026-10-08T22:46:00Z'
updated_date: '2026-12-25T16:40:02Z'
labels:
  - backend
  - nice-2027
dependencies: []
type: chore
ordinal: 222700
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
**Decision: should "unused import" (Ruff F401) block CI?** Found by the code-slimmer sweep of 2026-10-08 (D6). The ADR-190 decision is to widen the blocking set; `backend/ruff.toml` says widening is a decision, not a cleanup.

**Why it matters.** The list-paging work (task-88, ADR-185) left six dead service functions and about a dozen unused router imports behind for weeks. F401 would have flagged them at the commit that orphaned them. They were removed on 2026-10-08 (commit 5a2d653), but nothing stops the next refactor leaving the same residue.

**What blocking would need first.** On 2026-10-08, after that cleanup:
- `backend/app/` outside the Jinja router is clean.
- `backend/main.py` has 31 hits. They are deliberate: model imports so `create_all` knows every table. Only a few carry `# noqa: F401`. They need marking, or rewriting as `import app.x.db_models  # noqa: F401`.
- The frozen Jinja router (`backend/app/frontend/router.py`) has 8. Its freeze test pins routes, not content, so removing them is allowed.
- `backend/tests/` has 36 and `backend/scripts/` has 2.

**A related report-only fix.** B008 is about 300 hits, all FastAPI `Depends`/`Query` defaults, all false positives. They drown the report-only output CI prints. A `[lint.flake8-bugbear] extend-immutable-calls` entry for `fastapi.Depends`, `fastapi.Query`, `fastapi.Header` and similar would make that report readable. It changes no blocking behaviour.

**The options:**
- (a) Make F401 blocking after clearing the hits above. Record it as an ADR-190 addendum, through the adr-author agent.
- (b) Keep it report-only, and rely on the next slimmer sweep.
- (c) Block F401 in `app/` only, excluding tests and scripts.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Ruff F401 is in the blocking set for app, scripts and tests, and CI fails on a new unused import
- [ ] #2 All existing hits are removed, or marked where the import is deliberate
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-01: tier B (nice to have, along the way) in docs/business/ROADMAP-2027.md; ordinal moved to the 22xxxx range.

2026-12-25, decided by the user: option (a), block everywhere after a one-time clean-up (ADR-190 addendum 2026-12-25). Counted that day over backend/: 104 hits. What is left is the build. The B008 report fix in the description was not part of the question and stays a suggestion.
<!-- SECTION:NOTES:END -->
