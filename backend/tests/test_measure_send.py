"""The measuring command empties its database, so it may touch no other (task-127.7)."""
import os
import subprocess
import sys
from pathlib import Path

import pytest

from app.database import engine

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "measure_send.py"


@pytest.mark.parametrize("name", ["app", "app_test_1", "unmeasured", "my_measure", "measured", ""])
def test_a_database_not_named_for_measuring_is_refused(name):
    """Asked for real, at a server that is not there: refused before any connection."""
    ran = subprocess.run(
        [sys.executable, str(SCRIPT), "--people", "1"], capture_output=True, text=True, timeout=60,
        env=os.environ | {"DATABASE_URL": f"postgresql://nobody:x@127.0.0.1:1/{name}"})
    assert ran.returncode == 3 and "Refused" in ran.stdout, ran.stderr[-500:]


def test_the_suite_itself_runs_in_a_database_it_would_refuse():
    assert not (engine.url.database or "").startswith("measure")
