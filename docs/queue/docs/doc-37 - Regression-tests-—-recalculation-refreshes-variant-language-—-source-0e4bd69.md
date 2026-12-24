---
id: doc-37
title: Regression tests — recalculation refreshes variant language — source 0e4bd69
type: other
created_date: '2026-10-18 09:53'
updated_date: '2026-10-18 09:56'
---
Source commit: 0e4bd6965462d613b7a724cbfa630a38240af5b5. ADR-188 addendum 2026-10-18: Recalculate follows the source variant, its topics and its language. No accepted task is named by the source; task-315 through task-323 do not apply.
Tests-branch batch: 10c3c12cdf2df817662821ae5b5aeb6cfd93d326, parent c4caca9a9741fe248300c8cc7b7b5ec3cb3518cf. Added backend/tests/test_audience_variant_recalculation.py only, 50 lines, one strict test. Byte-identical to the exact-source validation copy. Branch identity, prior-tip diff, explicit staged path and exact staged diff verified before normal commit. No hook bypass, skip/xfail, production/config/ADR/task edit, main commit/push/merge or PR.

Open defect: a surviving system-suggested rule retains language [en] after its source variant's profile language changes to de and Recalculate is called. Existing tests remove all original blocks before recalculating, so they miss it. This test preserves the original rule, changes language through update_profile and expects the unchanged category/threshold with language [de]. It uses existing db/default_brand fixtures, stubs ranking to hold the topic fixed, and cleans all rows it makes. Manual language edits are outside scope. Strict failure is preserved; production unchanged. Awaits integration together with the fix.

Validation worktree: /Users/diedeslembrouck/.codex/worktrees/regression-send-outcome/newsletter-reference-implementation, detached at exact source. Branch worktree: /Users/diedeslembrouck/.codex/worktrees/regression-315/newsletter-reference-implementation. TEST_DATABASE_URL verified unset; derived DB app_test_newsletter_reference_implementation_32f1fd. PYTHON_DOTENV_DISABLED=1 for every backend run, harness-owned temporary assets, mock providers and real-vendor refusal guard. Backend suites serialized. No .env read, development DB or real email used.

Exact test commands (backend cwd; <python> is /Users/diedeslembrouck/Projects/newsletter-reference-implementation/backend/venv/bin/python):
- PYTHON_DOTENV_DISABLED=1 <python> -m pytest tests/test_audience_variant_recalculation.py tests/test_audience_variant_suggestion.py -q: 8 passed, 1 strict stale-language failure, exit 1.
- PYTHON_DOTENV_DISABLED=1 <python> -m pytest tests/test_audience_variant_suggestion.py tests/test_audience_categories.py tests/test_audience_api.py -q: 44 passed, exit 0.
- PYTHON_DOTENV_DISABLED=1 <python> -m pytest -q: 2215 passed, 10 existing skips, 2 failures, exit 1, 141.04 seconds. Failures: test_recalculate_refreshes_language_on_a_surviving_topic (new open defect) and tests/test_mode_names.py::test_living_files_name_the_modes_by_function (previously reported docs/design/trailer/render/build-data.py:66 and data/timeline.json:611). Documentation naming failure is not infrastructure.
- /Users/diedeslembrouck/Projects/newsletter-reference-implementation/backend/venv/bin/ruff check --no-cache backend/tests/test_audience_variant_recalculation.py: exit 0. git diff --check: exit 0.
Frontend cwd at source:
- node node_modules/vitest/vitest.mjs run: 454 passed, exit 0.
- node node_modules/typescript/bin/tsc -b: exit 0.
- After backend suites finished, app.openapi() exported with DATABASE_URL verified as checkout disposable DB, PYTHON_DOTENV_DISABLED=1 and a temporary ASSETS_DIR to /private/tmp/regression-0e4bd69-openapi.json. node node_modules/openapi-typescript/bin/cli.js /private/tmp/regression-0e4bd69-openapi.json -o /private/tmp/regression-0e4bd69-schema.d.ts: exit 0. diff -u src/api/schema.d.ts /private/tmp/regression-0e4bd69-schema.d.ts: exit 0, identical contract. Repository generated files untouched.
Earlier source a30f5b52c6afcf3bc2a1365355c23388423a30ca: node node_modules/vitest/vitest.mjs run src/screens/CampaignDetail.test.tsx src/screens/Preview.test.tsx src/screens/AudienceEditor.test.tsx: 52 passed, exit 0. ec8fc48ac3149fd04926e9ab822331309850dc2b ADR addendum reviewed separately; no code.

Older-base compatibility: persistent tests branch remains based on 28aa4e88f4846768a18fd81b66949f959cd3b38a, which lacks create_suggested_group_for_variant/source_variant_id. Cannot validate this new feature there without forbidden production copying. Results above belong to the exact intended source, not the older branch base. Earlier batches preserved; no production merge/reset/force push. Parent-source proof is not applicable because this feature did not exist before source. No remaining infrastructure-blocked checks at intended source. Coverage cannot be called sufficient or the backend green while the strict bug remains open.

Publication: succeeded, exit 0, git push origin refs/heads/codex/regression-tests:refs/heads/codex/regression-tests. git ls-remote --heads origin refs/heads/codex/regression-tests independently confirmed 10c3c12cdf2df817662821ae5b5aeb6cfd93d326. Note was created, updated and read before staging, then finalized with commit, test and push evidence. Note remains separate from tests-branch commits and is not committed by Codex.
