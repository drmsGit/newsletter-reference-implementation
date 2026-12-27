---
id: doc-65
title: >-
  Regression tests — separate clicks on articles with the same title — source
  a2d38d9
type: other
created_date: '2026-12-27T19:15:01Z'
updated_date: '2026-12-27T19:15:53Z'
---
## Source and publication

- Source commit `a2d38d9c126b46a4063e59e60d8b92ae98b2b96d` (task-440.3, ADR-182).
- Test batch `4bc7477f8ea83476261cab57023b5f8540f35e06` on `codex/regression-tests`. The fast-forward push succeeded and GitHub confirmed this tip.
- Added `frontend/src/screens/RecipientDetail.clicks.test.tsx`. Validated in the isolated `regression-dec27-a2d38d9` worktree. The publication branch retains its earlier production base.

## Verification

- `npm test -- src/screens/Recipients.test.tsx src/screens/RecipientDetail.clicks.test.tsx` passed 13 tests and failed the new click case.
- `npm test` at the source passed 530 tests and failed the same case. `./node_modules/.bin/tsc -b --pretty false` and `./node_modules/.bin/eslint src/screens/RecipientDetail.clicks.test.tsx` passed.
- The full frontend suite on `397885ee9cb7b9e9e4e0543608e0ecf3edcc709c` passed 530 tests and failed the new click case and the existing task-469 brand-switch case.
- The recipient view groups events by display title. Two different content record IDs named “Spring walks” are presented as one click group with both interests. The underlying event payload retains both content IDs. The new assertion requires a separate row and the correct interest for each record.
- No infrastructure error affected these frontend checks. The new test is pending integration with a fix.
