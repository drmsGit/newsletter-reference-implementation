---
id: TASK-403
title: >-
  A held AI subject run that was blocked or failed still raises an approval
  request with nothing in it to approve
status: Done
assignee:
  - '@claude'
created_date: '2026-10-17T17:34:00Z'
updated_date: '2026-12-03T17:58:25Z'
labels:
  - backend
milestone: m-0
dependencies: []
type: bug
ordinal: 100200
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Surfaced 2026-10-17 by the trailer pre-production checks (a side session's results file, docs/design/trailer/PREPRODUCTION-CHECKS.md section 3.2, with section 9 item 2), run on a scratch database; the user asked for the defects to be queued, not fixed there. Re-checked on main (cf3fab0) by reading the code.

**What happens.** `suggest_subject_for_variant` (backend/app/ai/orchestration.py:53) calls `subject_task.suggest`, which returns `(options, run)` where `run` is a `TaskRun` (backend/app/ai/tasks/subject_preheader.py:183-221). `run.ok` is False whenever `run_task` did not produce a result: no published prompt (backend/app/ai/service.py:254-260, "No published prompt for this task — publish one in Settings."), a cost that could not be verified up front (service.py:276-284), a worst case over the spend cap (service.py:298-308), or a provider that answered with a failure (service.py:333-335, status error). The orchestration never reads `run.ok`. It checks `run is None` (orchestration.py:100-103), returns `inline` when the task's approval mode is not `REQUIRE_APPROVAL` (105-106), and for every other run, ok or not, raises the approval request (108-117) and returns `held` with the new request's id (126-128).

**What the person sees.** In held mode, a "Suggest with AI" press on a task with no published prompt (which is the state of a fresh install: nothing is published until someone does it in Settings) raises a request in Approvals for a run that produced nothing. The editor shows the failed run's own message and, above it, "The suggestion is waiting for approval." with a link "Open it in Approvals" to the new request (frontend/src/screens/SubjectSuggestions.tsx:45-52, 63-64). The request's detail can only say "No usable options could be read from the reply, so there is nothing to apply" and carries a `blocked_reason` (backend/app/approvals/actions/ai_subject_apply.py:115-122), so it cannot be approved. It waits until it expires or someone rejects it, and each further press raises another, because the one-open-request-per-subject index is keyed on the run id (`subject_id=run.run_id`, orchestration.py:116), which is new each time. The checks created one before publishing the prompt and it stayed waiting in the scratch database. The same happens for a cap-refused run, where the approver is asked to decide about nothing and the requester is not told the real reason.

**Inline mode is the contrast.** The default mode already lets the caller read the failed run's own message, so the manager sees "No published prompt for this task — publish one in Settings." The sibling route for topic proposals already treats a failed run as its own outcome: `{"outcome": "inline" if run.ok else "refused", ...}` (backend/app/campaigns/router.py:535). The held path is the one that skips the check.

**Where the fix could land, not decided.** The smallest: in held mode, return the run's message instead of raising the request when `run.ok` is False, keeping the `inline` outcome so both callers render it as they do today. Wider: a new outcome (the `Outcome` literal at orchestration.py:37 and both callers' mappings, backend/app/campaigns/router.py:486-499 and backend/app/frontend/router.py:1456-1466), which would change what the JSON caller and the Jinja redirect return for a blocked run in inline mode too. The approval-mode rule itself is [[ADR-141 — In-App Assistive AI Actions]] (see the module docstring, orchestration.py:14-20); the spend rules are [[ADR-144 — AI Data and Model Governance]]; neither needs an addendum for this.

Requests already raised for failed runs stay as they are and lapse; nothing needs migrating. Not a duplicate: task-387 added the in-flight refusal on the same function and left this path alone; task-125 is about decision-slot content, not this.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 In held mode, a run that did not succeed (no published prompt, cost not verifiable, over the spend cap, provider failure) raises no approval request, and the editor shows that run's own message and no link to Approvals
- [x] #2 A successful run in held mode still raises exactly one request, and a second ask while it waits still answers duplicate
- [x] #3 Inline mode answers a blocked run as it does today, or the change to it is stated in the task notes
- [x] #4 A backend test with a held task and no published prompt finds no pending action, and fails when the unconditional request is restored
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
1. Tests first in backend/tests/test_ai_approval_mode.py: held mode + no published prompt through the real run_task finds no pending action and outcome inline with the run's message (AC 1, AC 4); the other failure kinds (cost not verifiable, over the cap, provider error) via a stubbed failed TaskRun; a successful held run raises one request and a second ask with the same run answers duplicate (AC 2); inline mode unchanged (AC 3).
2. Fix in backend/app/ai/orchestration.py: after the mode check, a run with ok False returns outcome inline with its run id and message, raising no request. No new Outcome; callers unchanged (the smallest option the task names).
3. Mutation-check by restoring the unconditional request; run the full backend suite.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-03. The smallest option the task names, as recommended and agreed in the session plan.

- `backend/app/ai/orchestration.py`: after the approval-mode check, a run with `ok` False returns `inline` with its run id and its own message, and raises no request. No new `Outcome`; neither caller changed. Inline mode is untouched (the check sits after its early return), so AC 3 holds as "as today".
- Editor (AC 1, by reading `frontend/src/screens/SubjectSuggestions.tsx`): the status line with "Open it in Approvals" renders only for an outcome other than `inline`; the failed run renders through `Run` as its `run.message` alert. So held mode now looks like inline mode for a blocked run. The Jinja route redirects an `inline` outcome to `?ai_run=`, as for inline mode.
- Tests in `backend/tests/test_ai_approval_mode.py`, class `TestAHeldRunThatProducedNothingIsNotHeld`: held + no published prompt through the real `run_task` finds no pending action and gets the run's message, run status blocked (AC 1, AC 4); cost not verifiable, over the cap, provider failure via a stubbed failed `TaskRun` (AC 1); a successful held run raises exactly one request and a second ask with the same run answers `duplicate` (AC 2); inline mode with a failed run unchanged (AC 3).
- Red first: the four failure-path tests failed on the unfixed code. Mutation (the check replaced by `if False`): 4 failed. The red run left four requests in the disposable test database; removed, and the tests now read the requests before asserting so a red run cleans up.
- Full backend suite: 2248 passed, 1 failed, the known `tests/test_mode_names.py` failure (trailer files, ADR-140 naming), unrelated.
- Not verified live in the browser: held mode was not switched on in the running app.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
In held mode, an AI subject run that was blocked or failed no longer raises an approval request with nothing to approve. It answers as inline mode does: the run and its own message (for example "No published prompt for this task — publish one in Settings."), no link to Approvals. A successful run is still held once, and a second ask is still a duplicate. Five new backend tests, red before the fix and killed by restoring the unconditional request; full suite 2248 passed with only the known mode-names failure.
<!-- SECTION:FINAL_SUMMARY:END -->
