"""The consent entry written last is the one in force (task-457, ADR-163
addendum 2026-12-27).

An entry used to get the time its transaction began. An unsubscribe that began
just before a CRM sync, and was written after it, then counted as older, and the
person kept getting mail.
"""
import threading
from datetime import datetime, timezone
from pathlib import Path

import pytest
from sqlalchemy import text

from app.auth.service import ensure_default_brand
from app.database import SessionLocal, engine
from app.recipients import push
from app.recipients.consent import MARKETING, latest_consent_status, one_at_a_time, record_consent
from app.recipients.service import create_recipient
from app.subscriptions.service import unsubscribe
from tests import test_push_intake as push_fixtures
from tests import test_unsubscribe as fixtures

db, world, sent = fixtures.db, fixtures.world, fixtures.sent
push_db = push_fixtures.db
MIGRATION = Path(__file__).parents[1] / "scripts" / "migrate_0059_consent_written_time.sql"


def test_an_unsubscribe_that_began_before_a_crm_sync_still_counts(db, sent, world):
    execution, person = sent
    token, person_id, brand_id = execution.unsubscribe_token, person.id, world["brand"].id
    with SessionLocal() as clicking, SessionLocal() as crm:
        clicking.execute(text("SELECT CURRENT_TIMESTAMP"))  # its request is already running
        record_consent(crm, person_id, "opted_in", brand_id, source="crm", channel="email", purpose=MARKETING)
        assert unsubscribe(clicking, token) is not None
    assert fixtures._status(db, person_id, brand_id) == "opted_out"


def test_an_unsubscribe_is_not_skipped_while_a_yes_is_being_saved(db, sent, world):
    """The click writes nothing when the person is already opted out. With a
    CRM yes written but not saved yet, it must wait and see that yes."""
    execution, person = sent
    token, person_id, brand_id = execution.unsubscribe_token, person.id, world["brand"].id
    record_consent(db, person_id, "opted_out", brand_id, source="crm", channel="email", purpose=MARKETING)

    def click():
        with SessionLocal() as clicking:
            unsubscribe(clicking, token)

    clicking = threading.Thread(target=click)
    with SessionLocal() as crm:
        record_consent(crm, person_id, "opted_in", brand_id, source="crm", channel="email", purpose=MARKETING,
                       commit=False)
        clicking.start()
        clicking.join(0.5)
        crm.commit()
    clicking.join(5)
    assert not clicking.is_alive()
    assert fixtures._status(db, person_id, brand_id) == "opted_out"


def test_a_refusal_during_a_push_sign_up_wins(push_db, monkeypatch):
    """The sign-up looks for an earlier refusal, then writes its yes. One that
    arrives in between is later than the yes, so it must be the last word."""
    db = push_db
    person = push_fixtures._person(db)
    person_id, external_id, brand_id = person.id, person.external_id, ensure_default_brand(db).id
    db.commit()

    def refuse():
        with SessionLocal() as other:
            record_consent(other, person_id, "opted_out", brand_id, source="unsubscribe",
                           channel="push", purpose=MARKETING)

    refusing, check = threading.Thread(target=refuse), push._is_fresh_opt_in

    def check_then_refuse(*args):
        fresh = check(*args)
        refusing.start()
        refusing.join(0.5)  # saved by now, unless it has to wait for the sign-up
        return fresh

    monkeypatch.setattr(push, "_is_fresh_opt_in", check_then_refuse)
    keys = push_fixtures._subscription()
    with SessionLocal() as signing_up:
        push.subscribe(signing_up, brand_id, external_id=external_id, email=None, endpoint=keys["endpoint"],
                       **keys["keys"], consent_wording="v1", accepted_at=datetime.now(timezone.utc),
                       actor=None)
    refusing.join(5)
    assert not refusing.is_alive()
    db.expire_all()
    assert latest_consent_status(db, person_id, brand_id, channel="push", purpose=MARKETING) == "opted_out"


@pytest.mark.parametrize("times", [1, 2])
def test_an_existing_database_gets_it_by_migration(times):
    script = MIGRATION.read_text().replace("BEGIN;", "", 1).replace("COMMIT;", "", 1)
    with engine.connect() as connection:
        work = connection.begin()
        try:
            connection.execute(text("CREATE SCHEMA migration_0059"))
            connection.execute(text("SET LOCAL search_path TO migration_0059"))
            connection.execute(text(
                "CREATE TABLE consent_events (id SERIAL, created_at TIMESTAMPTZ NOT NULL DEFAULT now())"))
            connection.execute(text("INSERT INTO consent_events DEFAULT VALUES"))
            for _ in range(times):
                connection.exec_driver_sql(script)
            connection.execute(text("INSERT INTO consent_events DEFAULT VALUES"))
            old, new = connection.execute(text(
                "SELECT created_at = now(), created_at > now() FROM consent_events ORDER BY id")).all()
            assert old == (True, False), "an entry already there keeps its time"
            assert new == (False, True)
        finally:
            work.rollback()


def test_a_send_does_not_wait_for_it(db, sent):
    """A delivery row refers to the person; writing one must not wait while
    their consent is held."""
    _execution, person = sent
    person_id = person.id
    with SessionLocal() as held, SessionLocal() as sending:
        one_at_a_time(held, person_id)
        sending.execute(text("SET LOCAL lock_timeout = '500ms'"))
        sending.execute(text("SELECT id FROM recipients WHERE id = :r FOR KEY SHARE"), {"r": person_id})


def test_a_contact_sync_is_not_skipped_while_a_yes_is_being_saved(db, sent, world):
    """`POST /recipients` writes consent only when it changes something. With a
    yes written but not saved yet, its opt-out must wait and see that yes."""
    _execution, person = sent
    record_consent(db, person.id, "opted_out", world["brand"].id, source="crm", channel="email", purpose=MARKETING)
    db.refresh(person)
    person_id, brand_id = person.id, world["brand"].id
    # Nothing about the person changes, so only their consent can make it wait.
    same = {"external_id": person.external_id, "language": person.language, "attributes": person.attributes,
            "status": person.status}
    db.commit()

    def sync():
        with SessionLocal() as syncing:
            create_recipient(syncing, brand_id, consent_status="opted_out", **same)

    syncing = threading.Thread(target=sync)
    with SessionLocal() as other:
        record_consent(other, person_id, "opted_in", brand_id, source="crm", channel="email", purpose=MARKETING,
                       commit=False)
        syncing.start()
        syncing.join(0.5)
        other.commit()
    syncing.join(5)
    assert not syncing.is_alive()
    assert fixtures._status(db, person_id, brand_id) == "opted_out"
