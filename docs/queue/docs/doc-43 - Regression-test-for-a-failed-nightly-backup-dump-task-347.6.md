---
id: doc-43
title: Regression test for a failed nightly backup dump (task-347.6)
type: other
created_date: '2026-12-13T16:55:23Z'
updated_date: '2026-12-13T16:56:22Z'
---
Source commit tested: `6ad0694ba55e0e31606458178d906d98bc62b258`. The nightly backup script was introduced by `a61e98da3cf2201333ccc2cb8d273aae02db42f0` and is identical at the tested commit.
Test batch: `94d62e72fc7c5c8a29a556f0622d06962b38b9d8`.
Added test file: `backend/tests/test_own_install_backup.py`.

The test runs one scheduled round of `backup.sh nightly` with local stand-ins for the clock, sleep, pg_dump, restic and the uptime ping. The first pg_dump exits 42. The script still attempts the second dump, restic backup and prune, and the success ping. The nightly loop calls `backup_once` as the left operand of `||`, so implicit shell `set -e` does not stop that function on a failed dump. This affects task-347.6. Tasks 315–323 do not apply. The test uses synthetic secrets in temporary files, in keeping with ADR-152, and makes no live backup or monitoring calls.

Commands from `backend/` in the detached `regression-deployment-backup` worktree. PostgreSQL test database: `app_test_newsletter_reference_implementation_9f9aa5`.

```sh
export PYTHONPATH=/tmp/regression-dec13-python.ZvhmGnIX/deps PYTHONDONTWRITEBYTECODE=1 PGOPTIONS='-c lock_timeout=15000 -c statement_timeout=60000'
unset DATABASE_URL TEST_DATABASE_URL
runtime=/Users/diedeslembrouck/projects/newsletter-reference-implementation/backend/venv/bin/python
"$runtime" -c 'import certifi; assert certifi.__version__ == "2026.11.20"'
"$runtime" -m pytest -q -p no:cacheprovider tests/test_own_install.py tests/test_own_install_secrets.py tests/test_own_install_backup.py
"$runtime" -m pytest -q -p no:cacheprovider
```

- Targeted suite, exit 1. All 16 existing tests passed, including both interrupted-secret cases for task-347.5. `tests/test_own_install_backup.py::test_nightly_does_not_upload_or_ping_after_a_failed_dump` failed at the recorded commands after the failed dump.
- Full backend suite, exit 1. 2,302 passed, 10 skipped, and the same strict backup test failed. One existing Starlette deprecation warning.
- Ruff and the CI-pinned Gitleaks scanner passed for the added test file. `sh -n docker/own-install/backup/backup.sh` and `sh -n docker/own-install/new-secrets.sh` passed. The backup Compose file passed `env RESTIC_REPOSITORY=sftp:fixture@storage.example:/repo docker compose --env-file env.example -f backup/compose.yml config --quiet` from `docker/own-install/`.
- Infrastructure and scope: no infrastructure failures in pytest. This run did not use a real HiDrive repository or perform a full restore.

Publication: an explicit fast-forward push updated only `refs/heads/codex/regression-tests`. Direct `git ls-remote` verified the batch SHA above. The persistent test branch predates `docker/own-install/backup/backup.sh`. Both pytest runs used the exact detached source commit with the published test file. Integration is pending with the backup fix.
