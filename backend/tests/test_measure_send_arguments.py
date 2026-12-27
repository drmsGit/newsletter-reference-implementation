"""A malformed benchmark invocation is refused before database setup (ADR-213)."""
import os
import subprocess
import sys

import pytest

from tests.test_measure_send import SCRIPT


@pytest.mark.parametrize(("flag", "value"), [
    ("--people", "0"),
    ("--workers", "0"),
    ("--picks", "-1"),
    ("--answer", "-1"),
    ("--answer", "nan"),
])
def test_bad_benchmark_options_are_reported_before_connecting(flag, value):
    ran = subprocess.run(
        [sys.executable, str(SCRIPT), flag, value],
        capture_output=True, text=True, timeout=15,
        env=os.environ | {
            "DATABASE_URL": "postgresql://nobody:x@127.0.0.1:1/measure_invalid_options",
            "PYTHON_DOTENV_DISABLED": "1",
            "SYSTEM_MAIL_PROVIDER": "mock",
        },
    )

    assert ran.returncode == 2, (ran.stdout + ran.stderr)[-1000:]
    assert flag in ran.stderr and "error:" in ran.stderr
