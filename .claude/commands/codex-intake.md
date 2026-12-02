Bring in what the Codex watcher left since the last intake: its regression tests on `origin/codex/regression-tests` and its handoff notes in `docs/queue/docs/`. Runs hourly as the scheduled task `codex-intake` on the Mac mini, and by hand as `/codex-intake`. Nobody is watching a scheduled run: when in doubt, do less and report.

Decided with the user (2026-12-02):
- A Codex test that **passes** on main → commit it to **main, locally**.
- A test that **fails because it exposes an open bug whose task already states the fix** → failing test, then fix, on a **review branch** `codex-intake/<short-sha>`. Never main.
- Anything that needs **new roadmap work or a decision** → a proposal in `.claude/codex-intake/PROPOSALS.md`. Not a Backlog draft: `docs/queue/drafts/` is ChatGPT's pre-stage and Claude never writes there.

## Hard rules
- **Never push.** Not main, not a review branch, not anything.
- Never merge or rebase onto `codex/regression-tests`: it carries old production history. Take **test files only**, by path.
- Never work in the user's checkout beyond the final fast-forward of main. All edits and test runs happen in a worktree under `.claude/worktrees/`.
- Never edit a Backlog task file by hand, never create, complete or reorder a task, never change an ordinal or a priority.
- Never write into `docs/queue/drafts/`, `docs/queue/decisions/` or `docs/queue/docs/`. Codex's notes are committed exactly as Codex wrote them.
- Never start, stop or restart a server (the Mac mini hosts the demo on port 8000). Never read `.env`.
- Stage by path, never `git add -A`. Commit messages end with the Co-Authored-By line this session is given.

Paths: `REPO=/Users/diedeslembrouck/projects/newsletter-reference-implementation`, `STATE=$REPO/.claude/codex-intake` (gitignored: `lock`, `runs.log`, `PROPOSALS.md`).

## Step 1 — lock and gate
1. `mkdir -p $STATE`. If `$STATE/lock` exists and is younger than 2 hours, append `<timestamp> skipped: previous run still holds the lock` to `runs.log` and stop. Otherwise write the lock (timestamp + pid).
2. `python3 .claude/scripts/codex_intake_check.py`.
   - exit 0 → append `<timestamp> nothing new` to `runs.log`, remove the lock, stop. Say nothing else.
   - exit 2 → append the error to `runs.log`, notify the user (Step 7), remove the lock, stop.
   - exit 10 → continue with the commits and notes it listed.

## Step 2 — read what Codex says
For each new commit, oldest first: `git show --stat <sha>` and the test diff. Find its handoff note (`grep -l <short-sha> docs/queue/docs/*`; it may already be committed, or be among the new notes). The note states the source commit tested, which tests are strict, what failed where, and which task or ADR it maps to. Read that task (`backlog task view task-N --plain`; check `docs/queue/completed/` too) and, only if cited, that one ADR. Never sweep all ADRs.

A new note without a new commit (Codex reports, updates an earlier note, or reviews): read it; it may need only Step 5's note commit, or a proposal.

## Step 3 — worktree and baseline
```
git -C $REPO worktree add --detach $REPO/.claude/worktrees/codex-intake-<short-sha> main
ln -s $REPO/frontend/node_modules <worktree>/frontend/node_modules   # only if frontend tests are involved
```
Backend tests run from `<worktree>/backend` with `SYSTEM_MAIL_PROVIDER=mock $REPO/backend/venv/bin/python -m pytest -q`. The suite derives its own database per checkout (`backend/tests/checkout_database.py`), so a worktree never touches the dev or demo database; never set `DATABASE_URL` or `TEST_DATABASE_URL` yourself. Frontend: `npx vitest run <files>` from `<worktree>/frontend`.

Run the **baseline first**, on the untouched worktree: the backend suite and, if frontend tests are involved, the frontend suite. Record the failures. Known pre-existing failures (Codex's notes name them, e.g. `tests/test_mode_names.py` on ADR-140 naming) are not caused by a new test.

## Step 4 — bring the tests in and classify
`git -C <worktree> checkout <sha> -- <test paths>` (only paths under `backend/tests/` or `frontend/**/*.test.*`; if the commit touches anything else, stop for that commit and make it a proposal). Run those test files, then the full suite, and compare with the baseline.

Classify each new or changed test:
- **Passes, no new suite failures** → *pass*.
- **Fails, and it exposes a bug that an open task (or the note) already describes with its fix** → *bug with a settled fix*.
- **Fails, and the fix is not settled** (no task, or the task is `needs-adr`, Parked, or the fix is a design choice) → *proposal*.
- **Fails for setup reasons** (database, missing dependency, import error unrelated to the bug) → *infra*. Change nothing; report.
- A test that is wrong (asserts something the ADR or task does not say) → *proposal*, naming why.

## Step 5 — act
**pass** — in the worktree, one commit per Codex commit:
`test: <what it guards> (Codex <short-sha>, task-N)` or `(…, ADR-NNN)`, body: what it pins down and the suite result vs baseline. If the Codex note is new (untracked) in `$REPO`, copy it into the worktree unchanged and commit `docs(queue): keep Codex's note doc-N`.

**bug with a settled fix** — on a branch: `git -C <worktree> switch -c codex-intake/<short-sha>`. First commit the failing test alone (`test: … — fails until task-N is fixed`). Before touching code, write in the fix commit's body the four points of CLAUDE.md "Before any code change" (files, what changes, governing ADR or none, what could break). Make the smallest fix the task describes; full suite must match the baseline plus the now-passing test. Do not complete the task; the user does that after merging the branch. If the fix turns out larger or less settled than the task says, delete the branch and write a proposal instead.

**proposal** — append to `$STATE/PROPOSALS.md`, under a heading `## <date> — Codex <short-sha> — <title>`: what failed and where (`file:line`), what the note says, which task or ADR it touches, the suspected cause, and which queue range it would belong to (bug 1xxxxx / feature 2xxxxx / needs-adr). Write it as an essay with the reasoning, the way queue entries are written; the user will turn it into a task. No ordinal.

**infra** — record in `runs.log` with the exact command and error.

## Step 6 — land and clean up
1. Passing-test commits: if `$REPO` is on `main` with a clean working tree (apart from the new Codex notes being committed), `git -C $REPO merge --ff-only <worktree HEAD>`. If not, or if main moved so it is not a fast-forward, keep the commits on a branch `codex-intake/pending-<date>` and say so in the report. Before the fast-forward, if a note copied in Step 5 was untracked in `$REPO`, remove that untracked copy so the merge can write it.
   Bug branches are never merged.
2. `git -C $REPO worktree remove <worktree>` (keep any branch it made).
3. `python3 .claude/scripts/codex_intake_check.py --mark-seen <newest processed sha>` — only up to the last commit fully handled. A commit left as *infra* is not marked seen, so the next run retries it; after the third failed retry (count in `runs.log`) mark it seen and make it a proposal.
4. Append to `runs.log`: `<timestamp> <sha> → pass|branch codex-intake/…|proposal|infra`, one line per commit.
5. Remove the lock.

## Step 7 — tell the user only when it matters
If anything needs the user — a review branch, a new proposal, an infra failure, a setup error, or passing tests that could not be fast-forwarded — send one `PushNotification`: e.g. "Codex intake: 2 tests on main, branch codex-intake/47d50c7 to review (task-58), 1 proposal." If everything simply landed on main, no notification.

The run's final message: the same summary, with the branch names, proposal headings, and commits added to main. Never claim a test passed or a suite is green without the command output in this run.
