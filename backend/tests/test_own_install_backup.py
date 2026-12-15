"""A failed nightly dump must never produce a backup success signal."""

import subprocess
from pathlib import Path

import pytest


SCRIPT = Path(__file__).resolve().parents[2] / "docker" / "own-install" / "backup" / "backup.sh"


def _run_nightly(tmp_path, *, pg_dump_exit=0, restic_fails_on="", weekday=1):
    """One scheduled `backup.sh nightly` attempt against stand-in tools.

    Every stand-in appends its call to a file, so the test reads which steps
    ran. The loop is stopped by the stand-in `sleep` before the next attempt.
    """
    bin_dir, secrets, scratch = (tmp_path / name for name in ("bin", "secrets", "scratch"))
    for folder in (bin_dir, secrets, scratch):
        folder.mkdir()
    for name in (
        "RESTIC_PASSWORD", "BACKUP_SSH_KEY", "BACKUP_KNOWN_HOSTS",
        "POSTGRES_PASSWORD", "TWENTY_PG_PASSWORD",
    ):
        (secrets / name).write_text("fixture-only\n")

    commands = {
        "date": """case "$2" in
  +%s) echo 1 ;;
  +%u) echo "$WEEKDAY" ;;
  +%Y-%m-%d) echo 2026-01-01 ;;
  -d) echo 2 ;;
  *) exit 2 ;;
esac
""",
        # Let the first scheduled attempt run, then stop before the next one.
        "sleep": """if [ -e "$BACKUP_TMP/first-wait" ]; then
  kill -TERM "$PPID"
else
  touch "$BACKUP_TMP/first-wait"
fi
""",
        # $3 is the restic subcommand after `-o sftp.args=...`.
        "restic": f'echo "restic $3" >> "$CALLS"\n[ "$3" = "{restic_fails_on}" ] && exit 1\nexit 0\n',
        "pg_dump": f'echo "pg_dump $2" >> "$CALLS"\nexit {pg_dump_exit}\n',
        "wget": 'echo wget >> "$CALLS"\n',
    }
    for name, body in commands.items():
        tool = bin_dir / name
        tool.write_text("#!/bin/sh\n" + body)
        tool.chmod(0o755)

    calls = tmp_path / "calls"
    result = subprocess.run(
        ["sh", str(SCRIPT), "nightly"],
        env={
            "PATH": f"{bin_dir}:/usr/bin:/bin",
            "SECRETS_DIR": str(secrets),
            "BACKUP_TMP": str(scratch),
            "CALLS": str(calls),
            "WEEKDAY": str(weekday),  # 7 is Sunday, when restic also checks
            "RESTIC_REPOSITORY": "sftp:fixture@storage.example:/repo",
            "UPTIME_PING_BACKUP": "https://monitor.example/backup",
        },
        capture_output=True,
        text=True,
        timeout=10,
    )
    return calls.read_text().splitlines(), result.stderr


def test_nightly_does_not_upload_or_ping_after_a_failed_dump(tmp_path):
    calls, stderr = _run_nightly(tmp_path, pg_dump_exit=42)

    assert calls == ["restic cat", "pg_dump platform-db"]
    assert "FAILED; no uptime ping sent" in stderr
    assert "backup: finished" not in stderr


@pytest.mark.parametrize(("failing", "weekday"), [("backup", 1), ("forget", 1), ("check", 7)])
def test_nightly_does_not_ping_after_a_failed_restic_step(tmp_path, failing, weekday):
    calls, stderr = _run_nightly(tmp_path, restic_fails_on=failing, weekday=weekday)

    assert f"restic {failing}" in calls
    assert calls[-1] == f"restic {failing}"
    assert "wget" not in calls
    assert "FAILED; no uptime ping sent" in stderr
    assert "backup: finished" not in stderr


def test_nightly_pings_after_a_backup_that_finished(tmp_path):
    # The guard above must not silence the good night: everything runs, then
    # the ping. Without this, a script that never pings would pass.
    calls, stderr = _run_nightly(tmp_path)

    assert calls == [
        "restic cat", "pg_dump platform-db", "pg_dump twenty-db",
        "restic backup", "restic forget", "wget",
    ]
    assert "backup: finished" in stderr
    assert "FAILED" not in stderr
