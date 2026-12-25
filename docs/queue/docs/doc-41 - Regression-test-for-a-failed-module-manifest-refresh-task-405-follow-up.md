---
id: doc-41
title: Regression test for a failed module manifest refresh (task-405 follow-up)
type: other
created_date: '2026-12-12T17:38:12Z'
updated_date: '2026-12-12T17:38:28Z'
---
# Regression test for a failed module manifest refresh

Source commit `ff92a7a35f6bd37b40c52b31d20cd18e73cd718b` (task-405 follow-up, ADR-160 and ADR-177). Test batch `cc6cf6e28f2428fabc4dff23d1da93bafd5a470a`. Modified file `frontend/src/screens/VariantEditor.test.tsx`.

When composition names a module missing from the cached manifests, the editor asks for a fresh manifest list. A failing request supplies no authoritative answer. The regression test returns HTTP 503 after the editor starts the request and asserts that the screen does not report the module as missing. On the source commit it does. The two existing task-405 tests cover successful refreshes that include or omit the module. Integration of the new test is pending with a fix for the failed refresh. No task-315–323 mapping applies.

Commands from `frontend/` in the managed `regression-manifest-refresh` worktree on the exact source:

- `npm test -- src/screens/VariantEditor.test.tsx -t 'does not report a module missing when its manifest refresh fails'` exited 1. The test confirmed the HTTP error and failed because the editor rendered “This channel has no module called quote”.
- `npm test` exited 1. 460 tests passed, including both existing task-405 tests. Only the strict new test failed.
- `./node_modules/.bin/eslint src/screens/VariantEditor.test.tsx` exited 0.
- `npm run build` exited 0 with Vite warnings about JSON import attributes and bundle size. No infrastructure failure.

The test branch keeps its older production base and needed one additional import in the test file. The test body is identical to the validated source copy. The explicit fast-forward push to `refs/heads/codex/regression-tests` succeeded. Direct GitHub verification returned `cc6cf6e28f2428fabc4dff23d1da93bafd5a470a`.
