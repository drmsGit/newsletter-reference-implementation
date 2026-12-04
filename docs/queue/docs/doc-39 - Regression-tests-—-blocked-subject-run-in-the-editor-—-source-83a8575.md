---
id: doc-39
title: Regression tests — blocked subject run in the editor — source 83a8575
type: other
created_date: '2026-12-04T12:41:55Z'
updated_date: '2026-12-04T12:43:09Z'
---
# Regression-test handoff — blocked subject run in the editor

Source tested: `83a8575674192d74bc59b0dd82e92fd8c7b501bc`. Test batch: `aa16248c61f28d7b71a8d7d7571f9adc192f4296`. Changed test file: `frontend/src/screens/VariantEditor.test.tsx`.

Task-403 acceptance criterion 1 and ADR-141 §4. When a new subject run is blocked, the editor reloads the run history, shows the blocked run’s own message, and offers neither its prior approval link nor a use action. The client test exercises the editor with mocked API responses. The source commit’s backend tests separately check that failed or blocked runs create no pending action and that valid runs can still be held once.

Intended source, managed `regression-held-subject` worktree. From `frontend/`:

- `npm test -- src/screens/VariantEditor.test.tsx` — exit 0, 29 passed, including the new task-403 test.
- `npm test` — exit 0, 458 passed in 60 files.
- `npm run build` — exit 0, TypeScript and Vite succeeded. Vite printed JSON import and bundle size warnings.
- `./node_modules/.bin/eslint src/screens/VariantEditor.test.tsx` — exit 0.

Countercheck in managed `regression-slot-strategy` at the source parent `84ec7e4fae768e35cb4a3e0b123b4028614d0506`. With the earlier held result simulated in the POST fixture, `npm test -- src/screens/VariantEditor.test.tsx -t 'replaces a prior approval link'` exited 1 as expected because the editor rendered the link to `/approvals/10`. The transient fixture change was restored.

Backend on the intended source, from `backend/`, with its disposable PostgreSQL database:

- `SYSTEM_MAIL_PROVIDER=mock /Users/diedeslembrouck/projects/newsletter-reference-implementation/backend/venv/bin/python -B -m pytest -p no:cacheprovider -q tests/test_ai_approval_mode.py` — exit 0, 20 passed.
- `SYSTEM_MAIL_PROVIDER=mock /Users/diedeslembrouck/projects/newsletter-reference-implementation/backend/venv/bin/python -B -m pytest -p no:cacheprovider -q` — exit 1, 2238 passed, 10 skipped, 1 failed. The sole failure was the pre-existing ADR-140 trailer naming check `tests/test_mode_names.py::test_living_files_name_the_modes_by_function`.

No newly added strict test fails on the intended source. No task-315–323 mapping and no blocking infrastructure failure. The persistent test branch is based on older production history where the editor does not yet have subject suggestions. Validation used the exact source. Integration pending: carry the test diff into the current file so newer tests are preserved.

Publication: the explicit fast-forward push to `refs/heads/codex/regression-tests` succeeded. Direct GitHub verification after the push returned `aa16248c61f28d7b71a8d7d7571f9adc192f4296`.
