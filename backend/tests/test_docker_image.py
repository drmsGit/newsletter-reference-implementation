"""The app image's guards (task-347.3).

The image is published publicly (task-347.4), so what goes into it and what
its start script prints are checked here, where a change to either fails like
any other test. The image itself is built and started in CI (task-347.4) and
was started by hand once on 2026-12-13 against a scratch database.
"""
import os
import re
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
DOCKERIGNORE = ROOT / ".dockerignore"
DOCKERFILE = ROOT / "docker" / "app" / "Dockerfile"
ENTRYPOINT = ROOT / "docker" / "app" / "entrypoint.sh"


def _ignore_lines() -> list[str]:
    return [
        line.strip() for line in DOCKERIGNORE.read_text().splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    ]


# --- what goes into the image ----------------------------------------------------

def test_the_build_context_is_an_allow_list():
    lines = _ignore_lines()
    assert lines[0] == "*", "everything is excluded first"
    allowed = {line[1:] for line in lines if line.startswith("!") and "*" not in line}
    assert allowed == {"backend", "frontend", "storage", "product.json", "docker/app/entrypoint.sh"}


@pytest.mark.parametrize("excluded", [
    "**/.env", "**/.env.*", "backend/venv", "frontend/node_modules",
    "storage/assets", "backend/tests",
])
def test_secrets_local_environments_and_data_stay_out(excluded):
    assert excluded in _ignore_lines()


def test_no_rule_lets_an_env_file_back_in():
    reincluded = [line for line in _ignore_lines() if line.startswith("!") and ".env" in line]
    assert reincluded == ["!**/.env.example"]


# --- how the image runs ------------------------------------------------------------

def test_base_images_are_pinned_by_digest():
    bases = re.findall(r"^FROM\s+(\S+)", DOCKERFILE.read_text(), re.M)
    assert bases and all("@sha256:" in base for base in bases)


def test_dependencies_are_installed_from_the_hashed_lock():
    assert "pip install --require-hashes -r" in DOCKERFILE.read_text()


def test_it_runs_as_a_non_root_user_from_backend():
    text = DOCKERFILE.read_text()
    users = re.findall(r"^USER\s+(\S+)", text, re.M)
    assert users and users[-1] not in {"root", "0"}
    assert re.findall(r"^WORKDIR\s+(\S+)", text, re.M)[-1] == "/app/backend"


def test_one_process_and_images_on_a_volume_path():
    text = DOCKERFILE.read_text()
    assert "--workers" not in text
    assert "ASSETS_DIR=/data/assets" in text


# --- the start script ----------------------------------------------------------

def _start(tmp_path, secrets: dict[str, str], env: dict[str, str] | None = None):
    secrets_dir = tmp_path / "secrets"
    secrets_dir.mkdir()
    for name, value in secrets.items():
        (secrets_dir / name).write_text(value)
    run_env = {"PATH": os.environ["PATH"], "SECRETS_DIR": str(secrets_dir), **(env or {})}
    result = subprocess.run(
        ["sh", str(ENTRYPOINT), "env"], env=run_env, capture_output=True, text=True, check=True,
    )
    exported = dict(line.split("=", 1) for line in result.stdout.splitlines() if "=" in line)
    return exported, result.stderr


def test_a_secret_file_becomes_a_variable_and_only_its_name_is_logged(tmp_path):
    exported, log = _start(tmp_path, {"RESEND_API_KEY": "re_secret_value\n", "DATABASE_URL": "postgresql://u:pw@db/app"})

    assert exported["RESEND_API_KEY"] == "re_secret_value"
    assert exported["DATABASE_URL"] == "postgresql://u:pw@db/app"
    assert "secrets: loaded RESEND_API_KEY" in log
    assert "re_secret_value" not in log and "pw@db" not in log


def test_a_value_already_set_is_not_overwritten(tmp_path):
    exported, log = _start(tmp_path, {"API_DOCS": "public"}, env={"API_DOCS": "off"})

    assert exported["API_DOCS"] == "off"
    assert "API_DOCS not applied" in log and "public" not in log


def test_an_empty_preset_takes_the_secret(tmp_path):
    exported, _ = _start(tmp_path, {"ANTHROPIC_API_KEY": "sk-value"}, env={"ANTHROPIC_API_KEY": ""})

    assert exported["ANTHROPIC_API_KEY"] == "sk-value"


def test_invalid_names_and_empty_files_are_ignored_by_name(tmp_path):
    exported, log = _start(tmp_path, {"not-a-name": "x1", "1STARTS_WITH_DIGIT": "x2", "EMPTY": ""})

    assert "not-a-name" not in exported and "1STARTS_WITH_DIGIT" not in exported and "EMPTY" not in exported
    assert "ignored not-a-name" in log and "ignored 1STARTS_WITH_DIGIT" in log and "ignored EMPTY" in log
    assert "x1" not in log and "x2" not in log


def test_no_secrets_folder_starts_the_app_unchanged(tmp_path):
    result = subprocess.run(
        ["sh", str(ENTRYPOINT), "echo", "started"],
        env={"PATH": os.environ["PATH"], "SECRETS_DIR": str(tmp_path / "missing")},
        capture_output=True, text=True, check=True,
    )
    assert result.stdout.strip() == "started" and result.stderr == ""


@pytest.mark.skipif(os.geteuid() == 0, reason="root reads every file")
def test_a_secret_it_may_not_read_stops_the_start_and_says_what_to_do(tmp_path):
    (tmp_path / "DATABASE_URL").write_text("postgresql://u:pw@db/app")
    (tmp_path / "DATABASE_URL").chmod(0o000)
    result = subprocess.run(
        ["sh", str(ENTRYPOINT), "echo", "started"],
        env={"PATH": os.environ["PATH"], "SECRETS_DIR": str(tmp_path)}, capture_output=True, text=True,
    )
    assert result.returncode == 1 and "started" not in result.stdout
    assert "DATABASE_URL cannot be read" in result.stderr and "new-secrets.sh" in result.stderr
