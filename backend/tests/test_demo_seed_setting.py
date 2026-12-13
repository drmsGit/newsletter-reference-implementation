"""`SEED_DEMO_CONTENT` switches the first-start demo records off (task-347.2).

Unset keeps today's behaviour; the own install's compose file sets it off so a
real installation does not start with two demo records in its library.
"""
import logging
from pathlib import Path

import pytest

from app.content import service

MAIN = Path(__file__).resolve().parents[1] / "main.py"


@pytest.fixture
def seeded(monkeypatch):
    calls = []
    monkeypatch.setattr(service, "create_demo_content_if_empty", lambda db: calls.append(db))
    return calls


def test_unset_seeds_as_before(monkeypatch, seeded):
    monkeypatch.delenv("SEED_DEMO_CONTENT", raising=False)
    service.seed_demo_content_on_start("db")
    assert seeded == ["db"]


@pytest.mark.parametrize("value", ["0", "false", "no", "off", " OFF ", "False"])
def test_off_does_not_seed_and_says_so(monkeypatch, seeded, caplog, value):
    monkeypatch.setenv("SEED_DEMO_CONTENT", value)
    with caplog.at_level(logging.INFO, logger="app.content.service"):
        service.seed_demo_content_on_start("db")
    assert seeded == []
    assert "SEED_DEMO_CONTENT is off" in caplog.text


@pytest.mark.parametrize("value", ["1", "true", "yes", "on", ""])
def test_on_seeds_quietly(monkeypatch, seeded, caplog, value):
    monkeypatch.setenv("SEED_DEMO_CONTENT", value)
    with caplog.at_level(logging.INFO, logger="app.content.service"):
        service.seed_demo_content_on_start("db")
    assert seeded == ["db"]
    assert "SEED_DEMO_CONTENT" not in caplog.text


def test_a_typo_keeps_the_records_and_warns(monkeypatch, seeded, caplog):
    monkeypatch.setenv("SEED_DEMO_CONTENT", "of")
    with caplog.at_level(logging.INFO, logger="app.content.service"):
        service.seed_demo_content_on_start("db")
    assert seeded == ["db"]
    assert any(r.levelno == logging.WARNING and "SEED_DEMO_CONTENT" in r.getMessage() for r in caplog.records)


def test_startup_goes_through_the_setting():
    """main.py must call the gated function, never the seed directly."""
    source = MAIN.read_text(encoding="utf-8")
    assert "seed_demo_content_on_start(db)" in source
    assert "create_demo_content_if_empty(db)" not in source
