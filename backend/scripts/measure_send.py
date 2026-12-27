"""Measure how fast this machine sends (task-127.7).

    docker compose -f docker/measure/compose.yml run --build --rm measure --people 10000

Builds the demo newsletter in a database of its own, invents people, and lets the
real workers (`app.send_worker`) send to them. The provider is a stand-in that
answers a call of 100 mails after `--answer` seconds, so nobody is mailed.

EMPTIES ITS DATABASE FIRST, so it refuses every database not named for measuring.
What the figures mean: docs/how-to-choose-your-send-engine.md.
"""
import argparse
import json
import os
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

LEDGER, ANSWER = "MEASURE_LEDGER", "MEASURE_ANSWER_SECONDS"
#: What one personalised block chooses from.
CATEGORIES = ("Familienwandern", "Familie & Kinder", "Tierbeobachtung", "Naturerlebnis")


def stand_in_provider() -> None:
    """In each worker: what a real provider costs, without one. The mails are
    written as the call's JSON, and the answer takes its time."""
    import uuid

    from app.delivery.providers.base import BatchAnswer, SendResult
    from app.delivery.providers.mock import MockProvider

    def send_batch(self, mails, key):
        call = json.dumps([{"to": [m.address["email"]], "html": m.artifact.body, **(m.artifact.envelope or {})}
                           for m in mails])
        with open(Path(os.environ[LEDGER]) / f"{os.getpid()}", "a") as ledger:
            ledger.write("".join(f"{m.address['email']} {len(call) // len(mails)}\n" for m in mails))
        time.sleep(float(os.environ[ANSWER]))
        return BatchAnswer(results=[SendResult(success=True, provider_message_id=f"m-{uuid.uuid4()}", message="accepted")
                                    for _ in mails])

    MockProvider.send_batch = send_batch


def for_measuring(name: str | None) -> bool:
    return bool(name) and (name == "measure" or name.startswith("measure_"))


def people(db, count: int, brand_id: int) -> int:
    """Invented people who said yes, each with three interests, in one group."""
    from sqlalchemy import text

    group = db.execute(text("INSERT INTO audience_groups (brand_id, name) VALUES (:b, 'Measured') RETURNING id"),
                       {"b": brand_id}).scalar()
    first = db.execute(text("SELECT coalesce(max(id), 0) FROM recipients")).scalar()
    values = {"n": count, "b": brand_id, "g": group, "first": first}
    for statement in (
        "INSERT INTO recipients (external_id, language, first_name, last_name, gender, status) "
        "SELECT 'measured-' || i, 'de', 'Vorname' || i % 500, 'Nachname' || i % 5000, "
        "       CASE WHEN i % 2 = 0 THEN 'female' ELSE 'male' END, 'active' FROM generate_series(1, :n) i",
        "INSERT INTO recipient_addresses (recipient_id, channel, value, status, is_primary) "
        "SELECT id, 'email', json_build_object('email', external_id || '@example.invalid'), 'active', true "
        "FROM recipients WHERE id > :first",
        "INSERT INTO consent_events (recipient_id, brand_id, channel, purpose, status, source, created_at) "
        "SELECT id, :b, 'email', 'marketing', 'opted_in', 'measure', now() - interval '1 day' "
        "FROM recipients WHERE id > :first",
        "INSERT INTO audience_group_members (group_id, recipient_id) SELECT :g, id FROM recipients WHERE id > :first",
        "INSERT INTO signal_contributions (recipient_id, category_id, contribution_type, base_weight, occurred_at, source) "
        "SELECT r.id, c.ids[1 + floor(random() * array_length(c.ids, 1))::int], 'manual', 30 + random() * 60, "
        "       now() - random() * interval '300 days', 'measure' "
        "FROM recipients r, generate_series(1, 3), (SELECT array_agg(id) ids FROM categories) c WHERE r.id > :first",
    ):
        db.execute(text(statement), {k: v for k, v in values.items() if f":{k}" in statement})
    db.commit()
    return group


def newsletter(db, picks: int):
    """The demo's family edition: a hero, a text, two image blocks, and the
    block chosen for each person with `picks` items (0: without it)."""
    from app.brand_profiles.db_models import BrandProfileDB
    from app.campaigns.db_models import DecisionSlotDB, ModuleInstanceDB
    from app.content.db_models import CategoryDB
    from app.demo import editions
    from app.demo.reset import DEMO_DIR, brands, run
    from app.snapshots.service import create_snapshot_for_variant

    run(db)
    brand_id = brands(db)["outdoor"]
    ids = dict(db.query(CategoryDB.name, CategoryDB.id))
    edition = next(e for e in editions.EDITIONS if e.key == "familienherbst")
    profile = db.query(BrandProfileDB).filter(BrandProfileDB.brand_id == brand_id).order_by(BrandProfileDB.id).first()
    _campaign, variant = editions.build_edition(
        db, edition, editions.read_words(DEMO_DIR / "content" / "editions.csv", []), brand_id=brand_id,
        category_ids=ids, profile_id=profile.id)
    slot = db.query(DecisionSlotDB).filter(DecisionSlotDB.variant_id == variant.id).one()
    if picks:
        slot.max_results = picks
    else:
        db.query(ModuleInstanceDB).filter(ModuleInstanceDB.decision_slot_id == slot.id).delete()
        db.delete(slot)
    db.commit()
    return brand_id, create_snapshot_for_variant(db, variant.id, brand_id=brand_id)


def highest_memory(parent: int) -> float:
    """MB the largest worker process had at its peak, where Linux tells."""
    highest = 0
    for status in Path("/proc").glob("[0-9]*/status"):
        try:
            facts = dict(line.split(":", 1) for line in status.read_text().splitlines() if ":" in line)
        except OSError:
            continue
        if int(facts["PPid"]) == parent:
            highest = max(highest, int(facts.get("VmHWM", "0 kB").split()[0]) / 1024)
    return highest


def main(argv: list[str]) -> int:
    ask = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ask.add_argument("--people", type=int, default=10_000)
    ask.add_argument("--workers", type=int, default=2, help="SEND_WORKERS")
    ask.add_argument("--picks", type=int, default=1, help="items in the personalised block; 0: the same mail for everyone")
    ask.add_argument("--answer", type=float, default=0.2, help="seconds the provider takes for a call of 100 mails")
    want = ask.parse_args(argv)
    # Before the database is touched, so a slip costs nothing.
    for name, value, least in (("people", want.people, 1), ("workers", want.workers, 1),
                               ("picks", want.picks, 0), ("answer", want.answer, 0)):
        if not least <= value < float("inf"):
            ask.error(f"argument --{name}: at least {least}, not {value}")

    os.environ.setdefault("SYSTEM_MAIL_PROVIDER", "mock")
    os.environ.setdefault("INITIAL_ADMIN_EMAIL", "measure@example.invalid")
    os.environ.setdefault("PUBLIC_BASE_URL", "https://measure.example.invalid")
    os.environ["ASSETS_DIR"] = tempfile.mkdtemp(prefix="measure-assets-")
    from sqlalchemy import text

    from app.database import SessionLocal, engine

    if not for_measuring(engine.url.database):
        print(f"Refused: {engine.url.database!r} would be emptied. Name a database `measure` or `measure_…`.")
        return 3
    with engine.begin() as connection:
        connection.execute(text("DROP SCHEMA public CASCADE"))
        connection.execute(text("CREATE SCHEMA public"))
    import logging

    import main as _app  # noqa: F401 — builds the tables, as the app does

    logging.disable(logging.WARNING)
    from app.delivery import service
    from app.settings.service import save_max_send_recipients

    def size(db) -> float:
        return db.execute(text("SELECT pg_database_size(current_database())")).scalar() / 1024 ** 2

    db = SessionLocal()
    began = time.monotonic()

    def say(what: str) -> None:
        print(f"{time.monotonic() - began:7.0f} s  {what}", flush=True)

    brand_id, snapshot = newsletter(db, want.picks)
    save_max_send_recipients(db, want.people)
    group = people(db, want.people, brand_id)
    with engine.connect().execution_options(isolation_level="AUTOCOMMIT") as connection:
        connection.execute(text("VACUUM ANALYZE"))
    before = size(db)
    say(f"{want.people:,} people, {before:,.0f} MB")

    clock = time.monotonic()
    send = service.prepare_send_from_audience(db, snapshot.id, "Measured", group, "mock", brand_id=brand_id)
    send_id, planning = send.id, time.monotonic() - clock
    say(f"planned in {planning:.0f} s")

    ledger = tempfile.mkdtemp(prefix="measure-calls-")
    log = tempfile.TemporaryFile()
    workers = subprocess.Popen(
        [sys.executable, __file__, "--as-workers"], stdout=log, stderr=log,
        env=os.environ | {"SEND_WORKERS": str(want.workers), LEDGER: ledger, ANSWER: str(want.answer)})
    page, memory, state, failed = [], 0.0, "queued", None
    try:
        db.rollback()       # the clock of a transaction stands still
        time.sleep(8)       # started and idle, as on a server
        clock = time.monotonic()
        service.accept_send(db, send_id, brand_id=brand_id)
        said = clock
        while state in ("queued", "sending"):
            time.sleep(1)
            memory = max(memory, highest_memory(workers.pid))
            db.rollback()
            looked = time.monotonic()
            shown = service.send_instance_detail(db, send_id, brand_id=brand_id)
            page.append(time.monotonic() - looked)
            state = shown.status
            if time.monotonic() - said > 30:
                said = time.monotonic()
                say(f"{shown.sent_count:,} sent")
            if workers.poll() is not None:
                failed = "the workers ended"
                break
        whole = time.monotonic() - clock
    finally:
        workers.send_signal(signal.SIGTERM)
        workers.wait()
    calls = [line.split() for file in Path(ledger).iterdir() for line in file.read_text().splitlines()]
    starting, sending = db.execute(text(
        "SELECT extract(epoch FROM min(e.sent_at) - s.queued_at), extract(epoch FROM max(e.sent_at) - min(e.sent_at)) "
        "FROM delivery_executions e JOIN send_instances s ON s.id = e.send_instance_id WHERE s.id = :s GROUP BY s.queued_at"),
        {"s": send_id}).one()
    after = size(db)
    if failed or state != "sent" or len(calls) != want.people or len({to for to, _ in calls}) != want.people:
        log.seek(0)
        print(log.read()[-3000:].decode(errors="replace"))
        print(f"NOT COMPLETE: {failed or state}, {len(calls):,} handed over, {len({to for to, _ in calls}):,} different people")
        return 1
    page.sort()
    result = {
        "people": want.people, "workers": want.workers, "picks": want.picks, "cores": len(os.sched_getaffinity(0))
        if hasattr(os, "sched_getaffinity") else os.cpu_count(),
        "planning_seconds": round(planning), "seconds_to_first_mail": round(float(starting), 1),
        "seconds_in_all": round(whole), "mails_a_second": round(want.people / whole),
        "mails_a_second_once_running": round(want.people / max(float(sending), 0.1)),
        "kb_a_mail": round(sum(int(b) for _, b in calls) / len(calls) / 1024, 1),
        "worker_mb": round(memory), "database_mb_before": round(before), "database_mb_added": round(after - before),
        "log_mb": round(log.seek(0, 2) / 1024 ** 2), "page_ms_middle": round(page[len(page) // 2] * 1000),
        "page_ms_worst": round(page[-1] * 1000),
    }
    say(f"everyone mailed exactly once, {result['mails_a_second']} mails a second")
    print(json.dumps(result), flush=True)
    return 0


if __name__ == "__mp_main__":       # a worker process of `--as-workers`
    stand_in_provider()
elif __name__ == "__main__":
    if sys.argv[1:] == ["--as-workers"]:
        from app.send_worker import main as send_worker

        sys.argv = sys.argv[:1]
        sys.exit(send_worker())
    sys.exit(main(sys.argv[1:]))
