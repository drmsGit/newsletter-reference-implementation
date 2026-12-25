---
id: doc-44
title: Regression test for unsuccessful Web Push address outcomes (task-427)
type: other
created_date: '2026-12-15T13:36:17Z'
updated_date: '2026-12-15T13:39:41Z'
---
Source tested: `2fed52fe027d5c8ee58eab33066d8bf0417780c1`. Behavior introduced by `9f1420eeaac5685886a0dc171dc8054843017e37` (task-427, ADR-205 point 4).
Test batch: `1159aa7253aa41769d0f7d8649ca554803b7ee58`.
Added test file: `backend/tests/test_webpush_delivery_record.py`.

The fake provider reports one expired subscription. The other subscription fails definitively in one case and returns an uncertain outcome in the other. The execution status is correct in both cases. The database delivery record omits both address outcomes whenever no subscription accepted the send. ADR-205 requires recording each result. The uncertain path also follows task-318 and task-327, whose aggregate status behavior still works.

Run from `backend/` in detached worktree `regression-webpush`, using its PostgreSQL test database `app_test_newsletter_reference_implementation_7259ed` and the hash-verified production requirements installed under the temporary PYTHONPATH.

```sh
export PYTHONPATH=/tmp/watcher-webpush-suite.QF0idnwf/deps PYTHONDONTWRITEBYTECODE=1 PGOPTIONS='-c lock_timeout=15000 -c statement_timeout=60000'
unset DATABASE_URL TEST_DATABASE_URL
runtime=/Users/diedeslembrouck/projects/newsletter-reference-implementation/backend/venv/bin/python
"$runtime" -m pip --disable-pip-version-check install --require-hashes --target "$PYTHONPATH" -r requirements.txt
"$runtime" -m pytest -q -p no:cacheprovider tests/test_webpush.py tests/test_webpush_send.py tests/test_push_intake.py tests/test_permission_split.py tests/test_webpush_delivery_record.py
"$runtime" -m pytest -q -p no:cacheprovider
```

- Targeted suite, exit 1. 53 existing tests passed. Both cases of `test_preserves_each_address_result_when_no_push_was_accepted` failed at the empty address results.
- Full backend suite, exit 1. 2,344 passed, 10 skipped, and the same two strict cases failed. One existing Starlette deprecation warning.
- Ruff and the CI-pinned Gitleaks scanner passed for the new file. The OpenAPI check ran `"$runtime" scripts/export_openapi.py /tmp/watcher-webpush-contract.UrfUFk4D/openapi.json` against the same disposable database after pytest completed, then `openapi-typescript /tmp/watcher-webpush-contract.UrfUFk4D/openapi.json -o /tmp/watcher-webpush-contract.UrfUFk4D/schema.d.ts` with the locked frontend CLI. `cmp /tmp/watcher-webpush-contract.UrfUFk4D/schema.d.ts ../frontend/src/api/schema.d.ts` passed.
- No infrastructure failure in verification. No live push was sent.

Publication: explicit fast-forward push updated only `refs/heads/codex/regression-tests`. Direct `git ls-remote` verified the batch SHA. The branch predates Web Push and its `tests/test_webpush_send.py` fixtures, so verification used the exact detached source and the published test file. Integration into main is pending with the fix.
