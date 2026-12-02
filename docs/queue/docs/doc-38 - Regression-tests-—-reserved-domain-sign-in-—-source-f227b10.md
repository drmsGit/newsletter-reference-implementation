---
id: doc-38
title: Regression tests — reserved-domain sign-in — source f227b10
type: other
created_date: '2026-12-01T15:25:36Z'
updated_date: '2026-12-01T15:28:22Z'
---
# Regression-test handoff — reserved-domain sign-in

Source tested: `f227b1005e8dda3531c60aab70dd0ad5d1eac1a5`. Test batch: `47d50c7ace52f176cf33394ddce90c3271cfcbfd`. Changed test file: `backend/tests/test_auth.py`.

ADR-151 addendum 2026-11-26: `TestDevCodePath.test_reserved_account_can_sign_in_with_its_logged_code` verifies that the request returns HTTP 202 without the code, that the server logs the code without reaching a provider, and that verification with the logged code returns HTTP 200. The test substitutes a provider which fails immediately if selected. All commands below ran from `backend/` with the repository's existing Python runtime and separate checkout-derived PostgreSQL databases. No provider traffic was sent.

- Intended source, managed `regression-auth` worktree, test modification applied: `SYSTEM_MAIL_PROVIDER=mock /Users/diedeslembrouck/projects/newsletter-reference-implementation/backend/venv/bin/python -B -m pytest -p no:cacheprovider -q tests/test_auth.py` — exit 0, 107 passed, including the new test.
- Intended source, same worktree: `SYSTEM_MAIL_PROVIDER=mock /Users/diedeslembrouck/projects/newsletter-reference-implementation/backend/venv/bin/python -B -m pytest -p no:cacheprovider -q` — exit 1, 2233 passed, 10 skipped, 1 failed. The sole failure was `tests/test_mode_names.py::test_living_files_name_the_modes_by_function` on two pre-existing trailer files containing “Mode C” (ADR-140). This also failed at the exact parent. The affected files and guard were unchanged since the initial watcher boundary.
- Parent `8a45bbd2e2211a8982804a5294d6363658a63e71`, managed `regression-results` worktree, same test modification applied temporarily: `SYSTEM_MAIL_PROVIDER=mock /Users/diedeslembrouck/projects/newsletter-reference-implementation/backend/venv/bin/python -B -m pytest -p no:cacheprovider -q tests/test_auth.py::TestDevCodePath::test_reserved_account_can_sign_in_with_its_logged_code` — exit 1 as expected, the pre-fix code tries to obtain a provider for the reserved account.
- Parent baseline: `SYSTEM_MAIL_PROVIDER=mock /Users/diedeslembrouck/projects/newsletter-reference-implementation/backend/venv/bin/python -B -m pytest -p no:cacheprovider -q tests/test_mode_names.py::test_living_files_name_the_modes_by_function` — exit 1, the same naming failure.

The new strict test passes on its intended source. There are no new open-bug failures on that source, no task-315–323 mapping and no infrastructure failures. The full suite remains red at the pre-existing documentation check.

Publication: the explicit fast-forward push to `refs/heads/codex/regression-tests` succeeded. GitHub returned `47d50c7ace52f176cf33394ddce90c3271cfcbfd` via `git ls-remote`. The persistent test branch retains older production history; it predates the reserved-domain change. Validation was on the intended source and its parent. Integration pending.
