"""Regression coverage for moving completed Backlog tasks."""

import subprocess
import sys
from pathlib import Path


SCRIPT = Path(__file__).resolve().parents[2] / ".claude" / "scripts" / "task_complete.py"


def test_destination_conflict_preserves_all_tasks(tmp_path):
    queue = tmp_path / "docs" / "queue"
    tasks = queue / "tasks"
    completed = queue / "completed"
    tasks.mkdir(parents=True)
    completed.mkdir()

    first = tasks / "task-1 - First.md"
    second = tasks / "task-2 - Second.md"
    occupied = completed / second.name
    first.write_text("---\nid: TASK-1\nstatus: Done\n---\n", encoding="utf-8")
    second.write_text("---\nid: TASK-2\nstatus: Done\n---\n", encoding="utf-8")
    occupied_contents = "---\nid: TASK-3\nstatus: Done\n---\nExisting completed work.\n"
    occupied.write_text(occupied_contents, encoding="utf-8")

    result = subprocess.run(
        [sys.executable, str(SCRIPT), "--repo", str(tmp_path), "task-1", "task-2"],
        capture_output=True,
        text=True,
        timeout=10,
        check=False,
    )

    assert occupied.read_text(encoding="utf-8") == occupied_contents
    assert {path.name for path in tasks.iterdir()} == {first.name, second.name}
    assert list(completed.iterdir()) == [occupied]
    assert result.returncode == 1, (result.stdout, result.stderr)
