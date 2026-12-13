---
id: doc-40
title: Regression test for demo image isolation (task-423)
type: other
created_date: '2026-12-12T16:36:47Z'
updated_date: '2026-12-12T16:37:07Z'
---
# Regression test for demo image isolation (task-423)

Source: `36807673b678931ee9e14ef7a8ffaa9494f18d68`.
Test batch: `db694e81783bef78b6032865395d2251b99297d1`.
Added test file: `backend/tests/test_demo_reset_assets.py`.

The test exercises the cleanup used by the demo reset. It gives the reset database one asset row and simulates a second database's image with a file under the same brand key. The reset removes its own asset row and image, but the assertion that the other image survives fails because the cleanup deletes the entire brand folder. The test uses a temporary image store and a transaction on the disposable PostgreSQL database for the source worktree. This covers task-423 and ADR-197's demo reset addendum.

Commands from `backend/` in the managed `regression-demo-assets` source worktree:

- `env -u DATABASE_URL -u TEST_DATABASE_URL PGOPTIONS='-c lock_timeout=15000 -c statement_timeout=60000' PYTHONDONTWRITEBYTECODE=1 /Users/diedeslembrouck/projects/newsletter-reference-implementation/backend/venv/bin/python -m pytest -q -p no:cacheprovider tests/test_demo_reset_assets.py tests/test_demo_reset.py` — exit 1. All 17 existing demo tests passed. The added test failed at preservation of the other database's image, as expected for task-423. This run preceded moving the app imports inside the new test function.
- `env -u DATABASE_URL -u TEST_DATABASE_URL PGOPTIONS='-c lock_timeout=15000 -c statement_timeout=60000' PYTHONDONTWRITEBYTECODE=1 /Users/diedeslembrouck/projects/newsletter-reference-implementation/backend/venv/bin/python -m pytest -q -p no:cacheprovider` — final committed test content on the exact source. Exit 1, 2238 passed, 10 skipped, 2 failed. Failures were the strict task-423 test and the pre-existing ADR-140 trailer naming check `tests/test_mode_names.py::test_living_files_name_the_modes_by_function`.

An earlier test draft invoked the entire reset inside a transaction and stalled. That run was terminated (exit 143), and the completed runs above validate the narrower cleanup test. No remaining infrastructure blocker and no applicable task-315–323 mapping.

Publication: the explicit fast-forward push to `refs/heads/codex/regression-tests` succeeded and GitHub returned `db694e81783bef78b6032865395d2251b99297d1` on direct verification. The older production base of the persistent test branch predates the demo reset. Runtime validation used the exact source commit above. Integration is pending with the task-423 fix.
