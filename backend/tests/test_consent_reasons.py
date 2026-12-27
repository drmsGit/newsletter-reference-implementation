"""A consent event carries a reason code and never free text (task-246, ADR-163
addendum 2026-12-25, ADR-208 point 3)."""
import uuid
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import inspect, text

from app.auth.permissions import RECIPIENTS_CONSENT
from app.auth.service import ensure_default_brand
from app.database import SessionLocal, engine
from app.recipients.consent import record_consent
from app.recipients.db_models import ConsentEventDB, ConsentSyncLogDB, RecipientDB
from app.recipients.reasons import OPT_OUT_REASONS
from app.recipients.service import suppress_recipient
from main import app
from tests.machine import machine

client = TestClient(app)
MIGRATION = Path(__file__).parents[1] / "scripts" / "migrate_0058_consent_reason.sql"
#: What must never be kept or repeated.
TEXT = "customer phoned, is ill, asked to stop"


@pytest.fixture
def db():
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture
def person(db):
    row = RecipientDB(external_id=f"reason-{uuid.uuid4().hex[:10]}", status="active")
    db.add(row)
    db.commit()
    yield row
    db.rollback()
    for model in (ConsentEventDB, ConsentSyncLogDB):
        db.query(model).filter(model.recipient_id == row.id).delete()
    db.delete(row)
    db.commit()


def _sync(db, person, **body):
    brand_id = ensure_default_brand(db).id
    with machine([RECIPIENTS_CONSENT]) as headers:
        response = client.post(f"/recipients/{person.external_id}/consent", headers=headers, json={
            "consent_status": "opted_out", "brand_id": brand_id, "purpose": "marketing", **body})
    db.expire_all()
    return response, db.query(ConsentEventDB).filter_by(recipient_id=person.id).all()


def test_the_list_is_the_recorded_one():
    assert OPT_OUT_REASONS == ("unsubscribed", "bounced", "complained", "source_block", "fatigue", "cycle",
                               "paused_by_person", "manual", "other")


@pytest.mark.parametrize("sent, kept, ignored", [
    ("complained", "complained", []),
    (" Complained ", "complained", []),
    (TEXT, "other", ["reason"]),
    (["a", "list"], "other", ["reason"]),
    (7, "other", ["reason"]),
    ("", None, []),
    (None, None, []),
])
def test_an_opt_out_is_saved_whatever_its_reason(db, person, sent, kept, ignored):
    response, events = _sync(db, person, reason=sent)
    assert response.status_code == 200, response.text
    assert [(e.status, e.reason) for e in events] == [("opted_out", kept)]
    assert response.json()["ignored_fields"] == ignored
    assert TEXT not in response.text


def test_an_opt_in_has_no_reason_and_the_answer_says_so(db, person):
    response, events = _sync(db, person, consent_status="opted_in", reason="manual")
    assert response.status_code == 200, response.text
    assert [(e.status, e.reason) for e in events] == [("opted_in", None)]
    assert response.json()["ignored_fields"] == ["reason"]


def test_the_old_note_is_kept_nowhere(db, person):
    response, events = _sync(db, person, note=TEXT)
    assert response.status_code == 200, response.text
    assert [e.status for e in events] == ["opted_out"], "the opt-out counts"
    assert response.json()["ignored_fields"] == ["note"]
    for table in ("consent_events", "consent_sync_logs"):
        assert "note" not in {c["name"] for c in inspect(engine).get_columns(table)}
        rows = db.execute(text(f"SELECT t::text FROM {table} t WHERE recipient_id = :id"), {"id": person.id}).all()
        assert rows and TEXT not in str(rows)


@pytest.mark.parametrize("event_type, reason", [
    ("bounce", "bounced"), ("complaint", "complained"), ("something new", "other")])
def test_what_a_provider_reports_becomes_a_code_and_never_stops_the_opt_out(db, person, event_type, reason):
    assert suppress_recipient(db, person.id, ensure_default_brand(db).id, event_type, purpose="marketing")
    [event] = db.query(ConsentEventDB).filter_by(recipient_id=person.id).all()
    assert (event.status, event.source, event.reason) == ("opted_out", "provider", reason)


def test_our_own_code_cannot_write_a_text_as_a_reason(db, person):
    brand_id = ensure_default_brand(db).id
    with pytest.raises(ValueError):
        record_consent(db, person.id, "opted_out", brand_id, source="manual", purpose="marketing", reason=TEXT)
    with pytest.raises(ValueError):
        record_consent(db, person.id, "opted_in", brand_id, source="manual", purpose="marketing", reason="manual")


def test_the_migration_keeps_the_push_proof_and_drops_every_other_text():
    """The file itself, on tables as they were, in a schema of its own."""
    at = "2026-12-26T09:30:00.123456+00:00"
    rows = [
        ("web_push", "opted_in", "web push subscription; soft ask accepted: 2026-12-v1", (None, "2026-12-v1", None)),
        ("web_push", "opted_in", f"web push subscription; soft ask accepted at {at}: v2: hello", (None, "v2: hello", at)),
        ("provider", "opted_out", "bounce", ("bounced", None, None)),
        ("provider", "opted_out", "complaint", ("complained", None, None)),
        ("provider", "opted_out", TEXT, ("other", None, None)),
        ("unsubscribe", "opted_out", None, ("unsubscribed", None, None)),
        ("crm", "opted_out", TEXT, (None, None, None)),
        ("crm", "opted_out", "bounce", (None, None, None)),
        ("import", "opted_in", None, (None, None, None)),
    ]
    script = MIGRATION.read_text().replace("BEGIN;", "", 1).replace("COMMIT;", "", 1)
    with engine.connect() as connection:
        work = connection.begin()
        try:
            connection.execute(text("CREATE SCHEMA migration_0058"))
            connection.execute(text("SET LOCAL search_path TO migration_0058"))
            connection.execute(text("CREATE TABLE consent_events (id SERIAL, source TEXT, status TEXT, note VARCHAR)"))
            connection.execute(text("CREATE TABLE consent_sync_logs (id SERIAL, note VARCHAR)"))
            for source, status, note, _ in rows:
                connection.execute(text("INSERT INTO consent_events (source, status, note) VALUES (:a, :b, :c)"),
                                   {"a": source, "b": status, "c": note})
            for _ in range(2):  # safe to run again
                connection.exec_driver_sql(script.replace("%", "%%"))
            got = connection.execute(text(
                "SELECT reason, wording, wording_accepted_at FROM consent_events ORDER BY id")).all()
            assert [(r, w, t.isoformat() if t else None) for r, w, t in got] == [
                (r, w, t) for *_, (r, w, t) in rows]
            for table in ("consent_events", "consent_sync_logs"):
                names = connection.execute(text(
                    "SELECT column_name FROM information_schema.columns "
                    "WHERE table_schema = 'migration_0058' AND table_name = :t"), {"t": table}).scalars().all()
                assert "note" not in names
        finally:
            work.rollback()


@pytest.mark.parametrize("sent, kept, ignored", [
    ("crm", "crm", []),
    (" Form ", "form", []),
    ("import", "import", []),
    ("manual", "manual", []),
    ("provider", "crm", ["source"]),
    ("unsubscribe", "crm", ["source"]),
    ("web_push", "crm", ["source"]),
    (TEXT, "crm", ["source"]),
    ("x" * 500, "crm", ["source"]),
    (["a", "list"], "crm", ["source"]),
    ("", "crm", []),
    (None, "crm", []),
])
def test_a_crm_names_only_a_source_it_can_speak_for(db, person, sent, kept, ignored):
    """`provider` would stop order mails too, and nobody could lift it (ADR-195
    point 2; task-454). The opt-out itself always counts."""
    response, events = _sync(db, person, source=sent)
    assert response.status_code == 200, response.text
    assert [(e.status, e.source) for e in events] == [("opted_out", kept)]
    assert [log.source for log in db.query(ConsentSyncLogDB).filter_by(recipient_id=person.id)] == [kept]
    assert response.json()["ignored_fields"] == ignored


def test_left_out_the_source_is_the_crm_and_both_mistakes_are_named(db, person):
    response, events = _sync(db, person)
    assert [e.source for e in events] == ["crm"]
    response, _ = _sync(db, person, source="provider", reason=TEXT)
    assert sorted(response.json()["ignored_fields"]) == ["reason", "source"]
