"""The own install keeps its promises (task-347.5).

docker/own-install/ is the compose stack the reference deployment page
describes: Caddy the only way in, secrets as files and never in a settings
file, the demo records off, Twenty allowed to reach the app and nothing else
internal, and the scheduler's key kept off every command line. Read as text,
like test_ci_workflow.py, plus two scripts run for real.
"""
import os
import re
import stat
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "docker" / "own-install"
PLATFORM = ROOT / "compose.yml"
TWENTY = ROOT / "twenty" / "compose.yml"


def _service(text: str, name: str) -> str:
    start = text.index(f"\n  {name}:\n")
    following = re.search(r"\n  [\w-]+:\n|\n\S", text[start + 1:])
    return text[start: start + 1 + following.start()] if following else text[start:]


def test_caddy_is_the_only_way_in():
    platform = PLATFORM.read_text()
    for name in ("app", "postgres", "scheduler"):
        assert "ports:" not in _service(platform, name), name
    assert "ports:" in _service(platform, "caddy")
    assert "ports:" not in TWENTY.read_text()


def test_a_real_install_starts_without_the_demo_records():
    assert 'SEED_DEMO_CONTENT: "off"' in _service(PLATFORM.read_text(), "app")


def test_the_platforms_secrets_are_files_never_settings():
    platform = PLATFORM.read_text()
    app = _service(platform, "app")
    for name in ("DATABASE_URL", "RESEND_API_KEY", "RESEND_WEBHOOK_SECRET", "ANTHROPIC_API_KEY"):
        assert f"- {name}" in app, name
        assert f"{name}:" not in app.split("secrets:")[0], f"{name} is set as a setting"
    settings = (ROOT / "env.example").read_text()
    names = set(re.findall(r"^(\w+)=", settings, re.M))
    assert "SECRETS_DIR" in names, "has the file moved?"
    assert not {n for n in names - {"SECRETS_DIR"} if re.search(r"PASSWORD|SECRET|API_KEY|DATABASE_URL", n)}


def test_local_settings_and_secrets_stay_out_of_git():
    ignored = (ROOT / ".gitignore").read_text().split()
    assert {".env", "secrets/", "twenty/.env"} <= set(ignored)


def test_the_proxy_header_the_app_trusts_is_overwritten():
    assert 'TRUST_PROXY_HEADERS: "true"' in _service(PLATFORM.read_text(), "app")
    assert "header_up X-Forwarded-For {remote_host}" in (ROOT / "Caddyfile").read_text()


def test_twenty_may_reach_the_app_and_nothing_else_internal():
    twenty = TWENTY.read_text()
    assert "OUTBOUND_HTTP_ALLOWED_INTERNAL_HOSTS: app\n" in twenty
    assert "OUTBOUND_HTTP_SAFE_MODE_ENABLED" not in twenty
    assert re.findall(r"image: twentycrm/twenty:(\S+)", twenty) == ["v2.70.0", "v2.70.0"]


def _run_scheduler(tmp_path: Path, key: str, brands: str) -> tuple[str, str]:
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    log = tmp_path / "curl.log"
    (bin_dir / "curl").write_text(
        f'#!/bin/sh\necho "ARGS $*" >> {log}\necho "STDIN $(cat)" >> {log}\n'
    )
    # One pass only: the first sleep ends the loop.
    (bin_dir / "sleep").write_text("#!/bin/sh\nkill -TERM $PPID\n")
    for tool in ("curl", "sleep"):
        (bin_dir / tool).chmod(0o755)
    key_file = tmp_path / "key"
    key_file.write_text(key)
    env = {
        "PATH": f"{bin_dir}:/usr/bin:/bin",
        "SCHEDULER_KEY_FILE": str(key_file),
        "SCHEDULER_BRANDS": brands,
    }
    result = subprocess.run(
        ["sh", str(ROOT / "scheduler" / "run.sh")], env=env, capture_output=True, text=True, timeout=10
    )
    return (log.read_text() if log.exists() else ""), result.stdout + result.stderr


def test_the_scheduler_calls_process_due_once_per_brand_with_the_key_on_stdin(tmp_path):
    calls, output = _run_scheduler(tmp_path, "kid.s3cret", "1 2")
    args = [line for line in calls.splitlines() if line.startswith("ARGS ")]
    assert len(args) == 2
    assert "X-Brand: 1" in args[0] and "X-Brand: 2" in args[1]
    assert all("http://app:8000/delivery/process-due" in a and "-H @-" in a for a in args)
    assert "s3cret" not in "\n".join(args) and "s3cret" not in output
    assert calls.count("STDIN Authorization: Bearer kid.s3cret") == 2


def test_the_scheduler_waits_without_a_key(tmp_path):
    calls, output = _run_scheduler(tmp_path, "", "1")
    assert calls == ""
    assert "waiting for SCHEDULER_API_KEY" in output


def test_new_secrets_makes_private_files_and_never_overwrites(tmp_path):
    folder = tmp_path / "secrets"
    script = ROOT / "new-secrets.sh"
    subprocess.run(["sh", str(script), str(folder)], check=True, capture_output=True)
    assert stat.S_IMODE(folder.stat().st_mode) == 0o700
    for file in folder.iterdir():
        assert stat.S_IMODE(file.stat().st_mode) == 0o600, file.name
    password = (folder / "POSTGRES_PASSWORD").read_text()
    assert len(password) == 48
    assert (folder / "DATABASE_URL").read_text() == f"postgresql://app:{password}@postgres:5432/app"
    assert (folder / "SCHEDULER_API_KEY").read_text() == ""

    (folder / "SCHEDULER_API_KEY").write_text("kept")
    again = subprocess.run(["sh", str(script), str(folder)], check=True, capture_output=True, text=True)
    assert (folder / "POSTGRES_PASSWORD").read_text() == password
    assert (folder / "SCHEDULER_API_KEY").read_text() == "kept"
    assert password not in again.stdout
    assert os.listdir(folder)
