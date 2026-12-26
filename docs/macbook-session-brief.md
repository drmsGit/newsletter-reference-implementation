# MacBook session brief

**Paste the block below into a fresh session on the MacBook.** Written
2026-12-26 on the Mac mini, after the round of open decisions. This brief, the
ADRs and the queue are the handover; the session's conversation is not.

---

> We continue on the MacBook. The last session, on the Mac mini, went through
> the open decision tasks and recorded the answers. Nothing decided there is
> built yet.
>
> **Before anything else:**
> 1. Run `git status` and look for unpushed commits and other branches. A tool
>    of mine that lists a subscriber's next sends, and lets them skip or move
>    one, exists only on this machine. Find out with me where it lives, and
>    commit it on a branch of its own if it is in this repository. The
>    repository is public, so check it for secrets, personal data and
>    confidential names before pushing.
> 2. `git pull --ff-only` on `main`. If it refuses, stop and show me why.
> 3. Only if this checkout was last updated before 2026-12-15: in `backend/` run
>    `venv/bin/pip install --require-hashes -r requirements.txt -r requirements-dev.txt`,
>    in `frontend/` run `npm ci`.
> 4. In `backend/` run `venv/bin/python scripts/migrate.py`. It only reports.
>    Ask me before `--apply`.
> 5. `python3 .claude/scripts/queue_check.py` should report 0 errors.
>
> **What was decided:** `docs/playbook-strategy.md` §5, the entries of
> 2026-12-25 and 2026-12-26. New are ADR-208 (pauses with a reason code),
> ADR-209 (archive and clean-up), ADR-210 (retiring the Jinja UI) and ADR-211
> (preview link). ADR-201 is accepted.
>
> **Build tasks that came out of it:** task-437 to task-442, plus task-246,
> task-311 and task-314. Each needs a final-design pass with me first.
>
> **Changed way of working:** the `backlog` CLI dropped `task complete`. Set
> the status with the CLI, then run
> `python3 .claude/scripts/task_complete.py task-N`. `task archive` is for
> dropped tasks only.
>
> **Next, in this order unless I say otherwise:**
> 1. **task-119** (what n8n and the CRM must be able to do): read the
>    skip-and-move tool, then finish the list with me.
> 2. **task-294 with task-120** (CRM, sales and product data). task-420 and
>    task-422 wait for it. The question list is in
>    `docs/architecture/interview-prep/Related Data Access - design interview.md`.
>    Check its facts against the code again, then start at Cluster A,
>    question 1, one question at a time.
> 3. **Three questions from Codex's reviews, not yet put to me.** Each note is
>    in `docs/queue/docs/`:
>    - doc-47, before task-437: a website that retries a push subscription can
>      undo "stop everything". What proves a fresh opt-in?
>    - doc-48, before task-438: an old send cannot be deleted while a recent
>      click still points at it. Empty the send and keep a shell, or let the
>      click go with it?
>    - doc-49, before task-441: what is the AI told about a slot that is open
>      to every category?
>
> **For legal review before real people's data is used:** the reason codes and
> the consent note, the 24 months, how long unsubscribe records are kept, and
> open tracking.
>
> Follow CLAUDE.md. The own website's name is not cleared, so do not write it
> into a tracked file.

---

## What a pull does not bring

These are gitignored and stay on the Mac mini:

- `docs/business/decisions/`: the confidential drafts. Copy them by hand if
  they are needed; never commit them.
- `.claude/codex-intake/`: the proposals file and run log. The hourly intake
  runs on the Mac mini only. The open points are listed above.
- `backend/.env`, the local database and `storage/assets/`: each machine has
  its own.
- Claude's memory for this project is kept per machine.

The local branch `codex-intake/pending-2026-12-02` was not pushed. An adjusted
version of its one test is already on `main`.

**Switching back:** push from the MacBook before working on the Mac mini again.
The hourly intake there can commit to its local `main`, so run `git fetch` and
compare before pulling.
