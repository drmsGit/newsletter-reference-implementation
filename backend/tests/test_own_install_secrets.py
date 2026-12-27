"""Resuming the reference installation must leave its database credentials usable."""

import subprocess
from pathlib import Path


SCRIPT = Path(__file__).resolve().parents[2] / "docker" / "own-install" / "new-secrets.sh"


def test_resuming_after_the_password_write_completes_the_database_pair(tmp_path):
    secrets = tmp_path / "secrets"
    secrets.mkdir(mode=0o700)
    password_file = secrets / "POSTGRES_PASSWORD"
    password = "test-password-" * 3
    password_file.touch(mode=0o600)
    password_file.write_text(password)

    result = subprocess.run(
        ["sh", str(SCRIPT), str(secrets)],
        check=True,
        capture_output=True,
        text=True,
        timeout=10,
    )

    assert password_file.read_text() == password
    database_url_file = secrets / "DATABASE_URL"
    assert database_url_file.is_file(), "secret setup succeeded without creating DATABASE_URL"
    assert database_url_file.read_text() == f"postgresql://app:{password}@postgres:5432/app"
    # The app reads it as an account of its own; the closed folder keeps others out.
    assert database_url_file.stat().st_mode & 0o777 == 0o644
    assert secrets.stat().st_mode & 0o777 == 0o700
    assert password not in result.stdout + result.stderr
