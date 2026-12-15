---
id: TASK-347.7
title: >-
  Own install: a failed database dump still uploads a backup and sends the
  uptime ping
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-15 13:53'
labels:
  - backend
dependencies: []
parent_task_id: TASK-347
type: bug
ordinal: 100100
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Found 2026-12-15 by Codex's regression test 94d62e7 (codex-intake, by hand). task-347.6 (Done) built the nightly restic backup so that the uptime monitor tells the owner when a night's backup did not happen. It does not, when a database dump fails.

**What happens.** `docker/own-install/backup/backup.sh` runs under `set -eu` (line 22), and the nightly loop calls `backup_once || log "FAILED; no uptime ping sent"` (line 107). The shell switches `set -e` off inside a function called on the left of `||`, so a failing `pg_dump` (lines 61-62) does not stop `backup_once`: the other dump runs, `restic backup` uploads a snapshot without that database, `restic forget` prunes, "finished" is logged and the uptime ping goes out (lines 63-70). The function returns the status of its last command, so the FAILED line never shows. The one-shot `backup` command (line 111) is not affected, because there `set -e` still applies.

**Why it matters.** A broken dump looks like a good night: green monitor, a fresh snapshot, and the missing database is found only at restore. Under `forget --prune` the older good snapshots also age out of the 7/4/6 window behind it.

**Evidence.** Codex's test `backend/tests/test_own_install_backup.py` (stand-in date, sleep, restic, pg_dump, wget on PATH; the first pg_dump exits 42) fails on main 2fed52f: the calls are restic cat, both pg_dumps, restic backup, restic forget, wget; expected only restic cat and the first pg_dump, and FAILED in the log. Proposal: .claude/codex-intake/PROPOSALS.md, 2026-12-15, Codex 94d62e7.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A nightly run whose platform or Twenty dump fails uploads nothing, prunes nothing and sends no uptime ping, and logs FAILED
- [ ] #2 A failing restic backup, forget or check likewise sends no ping
- [ ] #3 Codex's test test_own_install_backup.py passes and fails again when the fix is removed; the full backend suite passes
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
1. Land Codex's test unchanged as its own commit, failing until the fix (the 2a3ff56 / 6ad0694 pattern).
2. backup.sh backup_once: every step that must succeed ends in || return 1 (both pg_dumps, r backup, r forget, the Sunday r check, the rm of the work folder); log finished and the ping only after them. Leave backup, restore, snapshots and the nightly loop as they are.
3. Mutation-check: drop the return on the first pg_dump and on r backup, confirm the test catches each.
4. Run test_own_install.py and the new file, then the full backend suite, gated on the exit code; shellcheck if installed.
<!-- SECTION:PLAN:END -->
