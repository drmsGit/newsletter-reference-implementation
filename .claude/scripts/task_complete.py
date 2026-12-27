#!/usr/bin/env python3
"""Move Done tasks from docs/queue/tasks/ to docs/queue/completed/.

Replaces `backlog task complete`, which the Backlog.md CLI removed (gone in
1.57.4). Its successor, `backlog task archive`, puts finished work in the
same folder as dropped work; this keeps the two apart.

It only moves the file: status, notes and final summary are set beforehand
through the `backlog` CLI. Everything is checked first, so one task that
cannot be moved means nothing is moved.

Usage: python3 .claude/scripts/task_complete.py task-N [task-N ...]
       python3 .claude/scripts/task_complete.py --all-done
       (add --dry-run to only list what would move)
"""

import argparse
import sys
from pathlib import Path

from queue_check import load


def plan(repo, wanted, all_done):
    """Return (tasks to move, problems)."""
    completed = repo / "docs" / "queue" / "completed"
    tasks = load(repo)
    by_id = {}
    for t in tasks:
        by_id.setdefault(t["id"], []).append(t)

    if all_done:
        wanted = [t["id"] for t in tasks if t["folder"] == "tasks"
                  and (t["fm"] or {}).get("status") == "Done"]

    moves, problems = [], []
    for task_id in dict.fromkeys(wanted):
        found = by_id.get(task_id, [])
        if not found:
            problems.append(f"{task_id}: no such task")
        elif len(found) > 1:
            problems.append(f"{task_id}: exists {len(found)} times, in "
                            + ", ".join(t["folder"] for t in found))
        elif found[0]["folder"] != "tasks":
            problems.append(f"{task_id}: already in {found[0]['folder']}/")
        elif found[0]["fm"].get("status") != "Done":
            problems.append(f"{task_id}: status is '{found[0]['fm'].get('status')}', not Done")
        elif (completed / found[0]["path"].name).exists():
            problems.append(f"{task_id}: completed/ already has a file named {found[0]['path'].name}")
        else:
            moves.append(found[0])
    return moves, problems


def normalise(value):
    value = value.lower()
    return value if value.startswith("task-") else f"task-{value}"


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("ids", nargs="*", type=normalise, metavar="task-N")
    parser.add_argument("--all-done", action="store_true",
                        help="every Done task still in tasks/")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--repo", type=Path,
                        default=Path(__file__).resolve().parents[2])
    args = parser.parse_args()
    if bool(args.ids) == args.all_done:
        parser.error("give either task ids or --all-done")

    moves, problems = plan(args.repo, args.ids, args.all_done)
    if problems:
        for problem in problems:
            print(f"ERROR  {problem}", file=sys.stderr)
        print("Nothing moved.", file=sys.stderr)
        return 1

    completed = args.repo / "docs" / "queue" / "completed"
    completed.mkdir(exist_ok=True)
    for t in moves:
        if not args.dry_run:
            t["path"].rename(completed / t["path"].name)
        print(f"{'Would move' if args.dry_run else 'Moved'} {t['id']} to completed/")
    if not moves:
        print("No Done tasks in tasks/.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
