---
id: doc-42
title: Regression test for interrupted database secret setup (task-347.5)
type: other
created_date: '2026-12-13T13:58:18Z'
updated_date: '2026-12-13T13:58:41Z'
---
Source commit: `ec5297823b322e65d6a93caa8ca16da5a581f78a` (task-347.5, ADR-152).
Test batch: `2b1e7b179bf1b21d38f253a726fe89b24786cb8d`.
Added test file: `backend/tests/test_own_install_secrets.py`.

The test resumes `new-secrets.sh` after the setup wrote only `POSTGRES_PASSWORD`. It expects a matching private `DATABASE_URL`, the existing password preserved, and no password in the output. The current script returns exit 0 without creating `DATABASE_URL`. This is a task-347.5 defect using a synthetic password in a temporary directory. Tasks 315–323 do not apply.

Run from `backend/` in the detached `regression-deployment-compose` worktree. The PostgreSQL database for this checkout was `app_test_newsletter_reference_implementation_8da437`. The app uses mock providers under pytest.

```sh
export PYTHONPATH=/tmp/regression-dec13-python.ZvhmGnIX/deps PYTHONDONTWRITEBYTECODE=1 PGOPTIONS='-c lock_timeout=15000 -c statement_timeout=60000'
unset DATABASE_URL TEST_DATABASE_URL
runtime=/Users/diedeslembrouck/projects/newsletter-reference-implementation/backend/venv/bin/python
"$runtime" -c 'import certifi; assert certifi.__version__ == "2026.11.20"'
"$runtime" -m pytest -q -p no:cacheprovider tests/test_demo_seed_setting.py tests/test_docker_image.py tests/test_ci_workflow.py tests/test_own_install.py tests/test_own_install_secrets.py
"$runtime" -m pytest -q -p no:cacheprovider
```

- Targeted suite, exit 1. The 47 existing tests in the four named deployment suites passed. `tests/test_own_install_secrets.py::test_resuming_after_the_password_write_completes_the_database_pair` failed at the missing file.
- Full backend suite, exit 1. 2,295 passed, 10 skipped, and the same strict regression test failed. One existing Starlette deprecation warning.
- Ruff passed for the added test. `docker compose --env-file env.example config --quiet` and `env ENCRYPTION_KEY=fixture-only PG_DATABASE_PASSWORD=fixture-only docker compose --env-file twenty/env.example -f twenty/compose.yml config --quiet` passed from `docker/own-install/`. Shell syntax checks passed for `new-secrets.sh`, `scheduler/run.sh` and `../app/entrypoint.sh`. The GHCR manifest for `f2ba3797be01d6d19d5414733d5e18e0e1cb1516` resolved with a fresh Docker config.
- Separate Linux permissions check, task-347.5. In the published amd64 image, in network-disabled containers and a disposable volume, the default app user could not read a root-owned mode-0600 dummy `DATABASE_URL`. Changing the dummy file's owner to UID 10001, while keeping mode 0600, let the same entrypoint load it. The complete Compose stacks and a native deployment host were not exercised in this watcher run. No infrastructure failure affected either pytest run.

Publication: an explicit fast-forward push updated only `refs/heads/codex/regression-tests`. A direct `git ls-remote` verified the batch SHA above. The persistent branch's production base predates `docker/own-install/new-secrets.sh`. Both pytest runs used the exact detached source commit with the published test file. Integration is pending with the task-347.5 fix.
