"""CI keeps its own two promises (task-332, ADR-190).

The workflow's header says third-party code is pinned so a moved tag cannot
change what runs, and that the weekly run exists so a new vulnerability is
noticed when nobody pushes. The secret scanner was still pulled by tag, and a
push to main cancelled a running weekly scan — both found in the 2026-10-09
interview review (CI Q1, Q4). Read as text: the file is small and stable, and a
YAML parser would be one more dependency for two assertions.
"""
import re
from pathlib import Path

WORKFLOW = Path(__file__).resolve().parents[2] / ".github" / "workflows" / "ci.yml"


def _text() -> str:
    return WORKFLOW.read_text()


def test_every_action_is_pinned_to_a_commit():
    uses = re.findall(r"uses:\s*(\S+)", _text())
    assert uses, "no actions found — has the file moved?"
    unpinned = [u for u in uses if not re.fullmatch(r"[\w.-]+/[\w.-]+@[0-9a-f]{40}", u)]
    assert unpinned == [], unpinned


def test_every_container_image_is_pinned_to_a_digest():
    images = re.findall(r"docker run [^\n]*?(\S+/\S+(?::\S+|@sha256:[0-9a-f]{64}))", _text())
    assert images, "no container images found"
    unpinned = [i for i in images if not re.search(r"@sha256:[0-9a-f]{64}$", i)]
    assert unpinned == [], unpinned


def test_a_push_never_cancels_the_scheduled_scan():
    """Runs that cancel each other must share a group; the weekly run must not
    share one with pushes, which all land on main."""
    group = re.search(r"concurrency:\s*\n\s*group:\s*(.+)", _text()).group(1)
    assert "github.event_name" in group, group


# --- the app image (task-347.4) ------------------------------------------------

def _job(name: str) -> str:
    text = _text()
    start = text.index(f"\n  {name}:\n")
    following = re.search(r"\n  [\w-]+:\n", text[start + 1:])
    return text[start: start + 1 + following.start()] if following else text[start:]


def test_only_the_image_job_may_write_packages():
    text = _text()
    assert text.count("packages: write") == 1
    assert "packages: write" in _job("image")
    top = text[: text.index("\njobs:")]
    assert "permissions:\n  contents: read\n" in top and "write" not in top


def test_the_image_is_published_only_from_a_push_to_main():
    job = _job("image")
    publish = job[job.index("- name: Publish to GHCR"):]
    assert "if: github.event_name == 'push' && github.ref == 'refs/heads/main'" in publish
    assert job.count("docker push") == 2 and job.index("docker push") > job.index("- name: Publish to GHCR")


def test_the_image_must_answer_health_before_anything_is_published():
    job = _job("image")
    assert "needs: [backend, frontend]" in job
    start = job[job.index("- name: Start it once"): job.index("- name: Publish to GHCR")]
    assert "if curl -sf http://localhost:8000/health; then" in start
    assert start.rstrip().endswith("exit 1"), "no answer from /health must fail the job"
    assert "-f docker/app/Dockerfile" in job


def test_the_registry_token_reaches_docker_only_through_stdin():
    job = _job("image")
    assert "--password-stdin" in job
    assert "-p " not in job and "--password " not in job
