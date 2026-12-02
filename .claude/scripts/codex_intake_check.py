#!/usr/bin/env python3
"""Has the Codex watcher left anything new? Read-only, except --mark-seen.

The Codex watcher writes regression tests against our commits, pushes them to
`origin/codex/regression-tests` and leaves a handoff note in `docs/queue/docs/`
(see CLAUDE.md, "Before starting queue work, check for ChatGPT's handoff").
This script is the cheap gate in front of the hourly `/codex-intake` run, so
an hour with nothing new costs one fetch and no reading.

What counts as new:
- commits on the Codex branch after the local ref `refs/codex-intake/seen`
  (per machine, never pushed; moved only by --mark-seen after a run);
- handoff notes in `docs/queue/docs/` that git does not yet track, or that
  Codex changed after they were committed.

Exit 0: nothing new. Exit 10: work to do. Exit 2: setup problem.

Usage:
  python3 .claude/scripts/codex_intake_check.py [--repo PATH] [--json] [--no-fetch]
  python3 .claude/scripts/codex_intake_check.py --mark-seen SHA
"""

import argparse
import json
import subprocess
import sys
from pathlib import Path

BRANCH = "codex/regression-tests"
REMOTE_REF = f"origin/{BRANCH}"
SEEN_REF = "refs/codex-intake/seen"
NOTES_DIR = "docs/queue/docs"


def git(repo: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["git", "-C", str(repo), *args], capture_output=True, text=True, check=check
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--repo", default=Path(__file__).resolve().parents[2], type=Path)
    parser.add_argument("--json", action="store_true", help="machine-readable output")
    parser.add_argument("--no-fetch", action="store_true", help="skip git fetch")
    parser.add_argument("--mark-seen", metavar="SHA", help="record SHA as processed")
    args = parser.parse_args()
    repo = args.repo

    if args.mark_seen:
        sha = git(repo, "rev-parse", "--verify", f"{args.mark_seen}^{{commit}}").stdout.strip()
        git(repo, "update-ref", SEEN_REF, sha)
        print(f"{SEEN_REF} -> {sha[:12]}")
        return 0

    if not args.no_fetch:
        fetched = git(repo, "fetch", "--quiet", "origin", f"{BRANCH}:refs/remotes/{REMOTE_REF}", check=False)
        if fetched.returncode != 0:
            print(f"fetch failed: {fetched.stderr.strip()}", file=sys.stderr)
            return 2

    if git(repo, "rev-parse", "--verify", "--quiet", SEEN_REF, check=False).returncode != 0:
        print(
            f"{SEEN_REF} is missing. Seed it with the last Codex commit already on main:\n"
            f"  python3 .claude/scripts/codex_intake_check.py --mark-seen <sha>",
            file=sys.stderr,
        )
        return 2

    log = git(repo, "log", "--reverse", "--format=%H%x09%s", f"{SEEN_REF}..{REMOTE_REF}").stdout
    commits = [dict(zip(("sha", "subject"), line.split("\t", 1))) for line in log.splitlines() if line]

    status = git(repo, "status", "--porcelain", "--untracked-files=all", "--", NOTES_DIR).stdout
    notes = [{"state": line[:2].strip(), "path": line[3:]} for line in status.splitlines() if line]

    if args.json:
        print(json.dumps({"commits": commits, "notes": notes}, indent=2))
    elif not commits and not notes:
        print("Codex intake: nothing new.")
    else:
        print(f"Codex intake: {len(commits)} new commit(s), {len(notes)} new or changed note(s).")
        for c in commits:
            print(f"  commit {c['sha'][:12]}  {c['subject']}")
        for n in notes:
            print(f"  note   [{n['state']}] {n['path']}")

    return 10 if commits or notes else 0


if __name__ == "__main__":
    sys.exit(main())
