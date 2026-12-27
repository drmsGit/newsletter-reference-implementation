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
    for name in ("app", "worker", "postgres", "scheduler"):
        assert "ports:" not in _service(platform, name), name
    assert "ports:" in _service(platform, "caddy")
    assert "ports:" not in TWENTY.read_text()


def test_a_real_install_starts_without_the_demo_records():
    assert 'SEED_DEMO_CONTENT: "off"' in _service(PLATFORM.read_text(), "app")


def test_the_send_workers_run_beside_the_app_from_the_same_image():
    platform = PLATFORM.read_text()
    app, worker = _service(platform, "app"), _service(platform, "worker")
    image = re.search(r"image: (\S+)", app).group(1)
    assert f"image: {image}" in worker, "another version would send with other code"
    assert '["python", "-m", "app.send_worker"]' in worker
    # The unsubscribe link and the sender come from these; missing, a mail would
    # carry the development address.
    for name in ("PUBLIC_BASE_URL", "RESEND_FROM", "SEND_WORKERS"):
        assert f"{name}:" in worker, name
    for secret in ("DATABASE_URL", "RESEND_API_KEY"):
        assert f"- {secret}\n" in worker and f"{secret}:" not in worker, secret
    for not_needed in ("RESEND_WEBHOOK_SECRET", "ANTHROPIC_API_KEY"):
        assert not_needed not in worker, not_needed
    # The image's health check asks a port the worker does not open.
    assert "disable: true" in worker
    assert re.search(r"^SEND_WORKERS=\d+$", (ROOT / "env.example").read_text(), re.M)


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
    assert len(args) == 3
    assert "X-Brand: 1" in args[0] and "X-Brand: 2" in args[1]
    assert all("http://app:8000/delivery/process-due" in a for a in args[:2])
    # Once for all brands: expired approvals are closed platform-wide.
    assert "http://app:8000/approvals/process-expired" in args[2]
    assert all("-H @-" in a for a in args)
    assert "s3cret" not in "\n".join(args) and "s3cret" not in output
    assert calls.count("STDIN Authorization: Bearer kid.s3cret") == 3


def test_the_scheduler_waits_without_a_key(tmp_path):
    calls, output = _run_scheduler(tmp_path, "", "1")
    assert calls == ""
    assert "waiting for SCHEDULER_API_KEY" in output


#: Read inside a container by an account that is not the administrator: the
#: app's own (uid 10001) and curl's in the scheduler.
READ_BY_ANOTHER_ACCOUNT = {
    "DATABASE_URL", "RESEND_API_KEY", "RESEND_WEBHOOK_SECRET", "ANTHROPIC_API_KEY", "SCHEDULER_API_KEY",
}


def test_every_secret_of_a_container_without_root_is_on_that_list():
    platform = PLATFORM.read_text()
    mounted = set()
    for name in ("app", "worker", "scheduler"):
        listed = re.search(r"\n    secrets:\n((?:      - \w+\n)+)", _service(platform, name)).group(1)
        mounted |= set(re.findall(r"- (\w+)", listed))
    assert mounted == READ_BY_ANOTHER_ACCOUNT


def test_a_second_run_repairs_a_file_the_app_could_not_read(tmp_path):
    folder, script = tmp_path / "secrets", ROOT / "new-secrets.sh"
    subprocess.run(["sh", str(script), str(folder)], check=True, capture_output=True)
    folder.chmod(0o755)
    (folder / "DATABASE_URL").chmod(0o600)
    before = (folder / "DATABASE_URL").read_text()
    subprocess.run(["sh", str(script), str(folder)], check=True, capture_output=True)
    assert stat.S_IMODE((folder / "DATABASE_URL").stat().st_mode) == 0o644
    assert stat.S_IMODE(folder.stat().st_mode) == 0o700, "the folder is what keeps others out"
    assert (folder / "DATABASE_URL").read_text() == before


def test_new_secrets_makes_private_files_and_never_overwrites(tmp_path):
    folder = tmp_path / "secrets"
    script = ROOT / "new-secrets.sh"
    subprocess.run(["sh", str(script), str(folder)], check=True, capture_output=True)
    assert stat.S_IMODE(folder.stat().st_mode) == 0o700
    for file in folder.iterdir():
        if file.name != "BACKUP_SSH_KEY.pub":  # the half that goes on the storage
            mode = 0o644 if file.name in READ_BY_ANOTHER_ACCOUNT else 0o600
            assert stat.S_IMODE(file.stat().st_mode) == mode, file.name
    password = (folder / "POSTGRES_PASSWORD").read_text()
    assert len(password) == 48
    assert (folder / "DATABASE_URL").read_text() == f"postgresql://app:{password}@postgres:5432/app"
    assert (folder / "SCHEDULER_API_KEY").read_text() == ""
    assert len((folder / "RESTIC_PASSWORD").read_text()) == 64
    assert len((folder / "TWENTY_PG_PASSWORD").read_text()) == 48
    assert (folder / "TWENTY_PG_PASSWORD").read_text() != password
    assert (folder / "BACKUP_SSH_KEY").read_text().startswith("-----BEGIN OPENSSH PRIVATE KEY-----")

    (folder / "SCHEDULER_API_KEY").write_text("kept")
    again = subprocess.run(["sh", str(script), str(folder)], check=True, capture_output=True, text=True)
    assert (folder / "POSTGRES_PASSWORD").read_text() == password
    assert (folder / "SCHEDULER_API_KEY").read_text() == "kept"
    assert password not in again.stdout
    assert os.listdir(folder)


def test_new_secrets_refuses_a_database_url_without_its_password(tmp_path):
    """The password is never guessed back out of a lone DATABASE_URL.

    The opposite case, a password without its URL, is completed from the
    password (Codex's test_own_install_secrets.py). This one stops, so a
    second, disagreeing password is never generated beside an existing URL.
    """
    folder = tmp_path / "secrets"
    folder.mkdir(mode=0o700)
    (folder / "DATABASE_URL").write_text("postgresql://app:kept@postgres:5432/app")
    result = subprocess.run(["sh", str(ROOT / "new-secrets.sh"), str(folder)], capture_output=True, text=True)
    assert result.returncode != 0
    assert "DATABASE_URL exists without POSTGRES_PASSWORD" in result.stderr
    assert not (folder / "POSTGRES_PASSWORD").exists()
    assert (folder / "DATABASE_URL").read_text() == "postgresql://app:kept@postgres:5432/app"


# --- the backup (task-347.6) ---------------------------------------------------

BACKUP = ROOT / "backup"


def test_no_development_switch_is_set_anywhere_in_the_install():
    # The final design pass's guard: cookies over plain HTTP and codes on screen
    # are for a laptop, never for this stack.
    for path in ROOT.rglob("*"):
        if path.is_file():
            text = path.read_text()
            assert "AUTH_COOKIE_INSECURE" not in text and "AUTH_DEV_SHOW_CODE" not in text, path


def test_only_the_databases_and_the_backup_share_the_backup_network():
    platform, twenty = PLATFORM.read_text(), TWENTY.read_text()
    assert "aliases: [platform-db]" in _service(platform, "postgres")
    for name in ("app", "caddy", "scheduler"):
        assert "backup" not in _service(platform, name), name
    assert "aliases: [twenty-db]" in _service(twenty, "db")
    for name in ("server", "worker", "redis"):
        assert "backup:" not in _service(twenty, name), name


def test_the_backup_reads_the_file_volumes_and_only_a_restore_writes_them():
    compose = (BACKUP / "compose.yml").read_text()
    backup, restore = _service(compose, "backup"), _service(compose, "restore")
    assert "- assets:/data/assets:ro" in backup and "- twenty-storage:/data/twenty-storage:ro" in backup
    assert "profiles: [restore]" in restore and ":ro" not in restore
    assert "@sha256:" in (BACKUP / "Dockerfile").read_text()


def _run_backup(tmp_path: Path, *, missing: str = "") -> tuple[list[str], str, int]:
    bin_dir, secrets, scratch = tmp_path / "bin", tmp_path / "secrets", tmp_path / "tmp"
    for folder in (bin_dir, secrets, scratch):
        folder.mkdir()
    log = tmp_path / "calls.log"
    for tool in ("restic", "pg_dump", "wget"):
        (bin_dir / tool).write_text(f'#!/bin/sh\necho "{tool} $*" >> {log}\n')
        (bin_dir / tool).chmod(0o755)
    values = {
        "RESTIC_PASSWORD": "restic-pw-1", "BACKUP_SSH_KEY": "key-material-1",
        "BACKUP_KNOWN_HOSTS": "host ssh-ed25519 AAAA", "POSTGRES_PASSWORD": "platform-pw-1",
        "TWENTY_PG_PASSWORD": "twenty-pw-1",
    }
    for name, value in values.items():
        if name != missing:
            (secrets / name).write_text(value)
    env = {
        "PATH": f"{bin_dir}:/usr/bin:/bin", "SECRETS_DIR": str(secrets), "BACKUP_TMP": str(scratch),
        "RESTIC_REPOSITORY": "sftp:u@storage:/repo", "UPTIME_PING_BACKUP": "https://ping.example/b",
    }
    result = subprocess.run(["sh", str(BACKUP / "backup.sh"), "backup"], env=env,
                            capture_output=True, text=True, timeout=10)
    calls = log.read_text().splitlines() if log.exists() else []
    output = result.stdout + result.stderr
    for value in values.values():
        assert value not in "\n".join(calls) + output, "a secret reached a command line or the log"
    return calls, output, result.returncode


def test_a_backup_dumps_both_databases_uploads_thins_out_and_reports(tmp_path):
    calls, _, code = _run_backup(tmp_path)
    assert code == 0
    tools = [c.split()[0] + (" " + c.split()[-1] if c.startswith("restic") else "") for c in calls]
    dumps = [c for c in calls if c.startswith("pg_dump")]
    assert any("-h platform-db -U app -d app" in d for d in dumps)
    assert any("-h twenty-db -U postgres -d default" in d for d in dumps)
    backup = next(c for c in calls if " backup " in c)
    assert "/data/assets" in backup and "/data/twenty-storage" in backup
    forget = next(c for c in calls if " forget " in c)
    assert "--keep-daily 7 --keep-weekly 4 --keep-monthly 6 --prune" in forget
    order = [i for i, c in enumerate(calls) if c.startswith("pg_dump") or " backup " in c
             or " forget " in c or c.startswith("wget")]
    assert order == sorted(order) and calls[order[-1]].startswith("wget"), tools
    assert all("StrictHostKeyChecking=yes" in c for c in calls if c.startswith("restic"))


def test_a_backup_with_a_secret_missing_does_nothing_and_sends_no_ping(tmp_path):
    calls, output, code = _run_backup(tmp_path, missing="RESTIC_PASSWORD")
    assert code != 0 and calls == []
    assert "RESTIC_PASSWORD is missing or empty" in output
