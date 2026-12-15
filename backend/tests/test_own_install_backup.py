"""A failed nightly dump must never produce a backup success signal."""

import subprocess
from pathlib import Path


SCRIPT = Path(__file__).resolve().parents[2] / "docker" / "own-install" / "backup" / "backup.sh"


def test_nightly_does_not_upload_or_ping_after_a_failed_dump(tmp_path):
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
  +%s|+%u) echo 1 ;;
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
        "restic": 'echo "restic $3" >> "$CALLS"\n',
        "pg_dump": 'echo "pg_dump $2" >> "$CALLS"\nexit 42\n',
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
            "RESTIC_REPOSITORY": "sftp:fixture@storage.example:/repo",
            "UPTIME_PING_BACKUP": "https://monitor.example/backup",
        },
        capture_output=True,
        text=True,
        timeout=10,
    )

    assert calls.read_text().splitlines() == ["restic cat", "pg_dump platform-db"]
    assert "FAILED; no uptime ping sent" in result.stderr
    assert "backup: finished" not in result.stderr
