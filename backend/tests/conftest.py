"""Point the suite at a database of its own — and refuse to run without one.

**This file exists for one reason that nothing else could solve: import order.**
`app/database.py` builds its engine at module import, from a `DATABASE_URL`
whose default is the shared dev database. Every test module imports `app.*`
near the top, before `main`, so by the time any other code could redirect the
connection it is already bound. A `.env` entry cannot do it either — `main.py`
loads `.env` *after* the first `app.database` import a test has already
triggered. `conftest.py` is imported by pytest before any test module, which
makes it the only place the redirect can happen at all.

**Why a second Postgres database and not SQLite.** It was considered and it is
not viable, for a reason worth writing down so nobody re-proposes it as a
speed-up: `ux_content_overrides_one_active_per_module` is a PARTIAL unique
index (`WHERE active`). SQLite silently drops the `postgresql_where` clause and
builds a full unique index, so resetting an override would start raising
`IntegrityError` — behaviour changing quietly rather than loudly, which is the
worst failure a test harness can have. `with_for_update()` is likewise ignored
there, so four concurrency guards would pass vacuously, and `func.now()`
renders a naive second-resolution string against columns declared
`DateTime(timezone=True)`, which the signal-decay maths reads directly.

**Why not a truncate-and-reseed of the dev database**, which is the obvious
cheap answer and was rejected on 2026-07-31: the dev database holds real work —
imported content, live campaigns, accumulated engagement signals — so a suite
that truncates it is worse than the problem it solves.
"""

import atexit
import os
import shutil
import tempfile
from urllib.parse import urlsplit, urlunsplit

import pytest

from tests.checkout_database import DEV_DEFAULT, database_name as _database_name, recorded_checkout


def _test_database_url() -> str:
    """Where the suite runs. `TEST_DATABASE_URL` wins; otherwise a database of
    this checkout's own beside the dev one (task-259, `checkout_database`).

    Derived from the dev URL rather than hardcoded so that a developer who
    moved their Postgres — a different port, a different password — gets a test
    database beside it without configuring anything twice. Per checkout, so two
    worktrees running the suite at once cannot rebuild each other's schema.
    """
    from tests.checkout_database import test_database_url

    return test_database_url()


def _refuse_the_dev_database(url: str) -> None:
    """A suite that can truncate real work is worse than the problem it fixes.

    Checked on the name rather than the whole URL, because the two differ only
    there and a host or password typo must not be what saves us.
    """
    name = _database_name(url)
    if not name:
        raise RuntimeError(f"no database named in {url!r}")
    if name == _database_name(DEV_DEFAULT) or name == _database_name(
        os.environ.get("DATABASE_URL") or ""
    ):
        raise RuntimeError(
            f"refusing to run the test suite against {name!r}, which is the "
            "development database. The suite truncates and reseeds; set "
            "TEST_DATABASE_URL to something disposable."
        )


def _ensure_database_exists(url: str) -> None:
    """Create it on first use, so a fresh checkout needs no setup step.

    Connects to the `postgres` maintenance database, because you cannot create
    a database from inside itself.
    """
    import psycopg2
    from psycopg2.extensions import ISOLATION_LEVEL_AUTOCOMMIT

    parts = urlsplit(url)
    name = _database_name(url)
    admin = urlunsplit(parts._replace(path="/postgres"))
    connection = psycopg2.connect(admin)
    try:
        connection.set_isolation_level(ISOLATION_LEVEL_AUTOCOMMIT)
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1 FROM pg_database WHERE datname = %s", (name,))
            if cursor.fetchone() is None:
                # Identifier interpolation, because a database name cannot be a
                # bound parameter. The value comes from this process's own
                # environment, not from a request.
                cursor.execute(f'CREATE DATABASE "{name}"')
                print(f"\n[conftest] created the test database {name!r}")
            # Which checkout this database belongs to, recorded on every run so
            # one created before task-259 gets it too. The cleanup script reads
            # it: a database whose checkout is gone is a leftover.
            cursor.execute(f'COMMENT ON DATABASE "{name}" IS %s', (recorded_checkout(),))
    finally:
        connection.close()


def _start_from_an_empty_schema(url: str) -> None:
    """Empty the test database before anything imports `main`.

    **It has to happen before `main` is first imported.**
    Test modules import `main` at collection time, and `main`'s import path
    does real work against the database: `create_all` (which skips a table that
    already exists, so a new column never reaches it) and then
    `create_demo_content_if_empty`, which selects `content_records` with every
    model column. On 2026-10-03 migration 0029 added
    `content_records.updated_at`, and the next run died at collection with
    `UndefinedColumn` against the stale test database — before the fixture
    that would have rebuilt it ever ran.

    An empty schema is the one state `main` already knows how to handle:
    ADR-181's startup check sees no application tables, builds every one from
    the models, and records the ledger as `built`. So the schema `main` meets
    is current whatever the last run left behind, and the ledger needs no help
    at this point. (An earlier version of this step only stamped the ledger,
    which fixed the startup refusal but not the stale columns.)

    The whole schema rather than `drop_all`: at this point no model module has
    been imported, so `Base.metadata` knows no tables to drop. The guard is
    asked again here, on purpose — this is the one line in the suite that would
    destroy real work if the URL were wrong — which is also why it is called
    before `DATABASE_URL` is pointed at the test database below: after that,
    the guard would be comparing the URL with itself.
    """
    _refuse_the_dev_database(url)
    import psycopg2

    connection = psycopg2.connect(url)
    try:
        connection.autocommit = True
        with connection.cursor() as cursor:
            cursor.execute("DROP SCHEMA public CASCADE")
            cursor.execute("CREATE SCHEMA public")
    finally:
        connection.close()


# --- and this must happen before anything imports app.database --------------
#: The dev database URL as it was before the redirect below. Afterwards
#: `DATABASE_URL` names the test database, so anything deriving "the test
#: database beside dev" at test time must start from this (task-259).
DEV_DATABASE_URL = os.environ.get("DATABASE_URL") or DEV_DEFAULT
TEST_DATABASE_URL = _test_database_url()
_refuse_the_dev_database(TEST_DATABASE_URL)
_ensure_database_exists(TEST_DATABASE_URL)
_start_from_an_empty_schema(TEST_DATABASE_URL)
os.environ["DATABASE_URL"] = TEST_DATABASE_URL

# --- and image files to a folder of the suite's own --------------------------
#: Found 2026-10-17: without this the suite wrote to and deleted from the dev
#: installation's `storage/assets/` (the asset store reads `ASSETS_DIR` at each
#: call and falls back to that folder). The demo reset test's clean-up removes
#: each brand's image folder, and the test database's brand keys are the dev
#: ones, so a run of the suite deleted the dev demo's images. Always a fresh
#: temporary folder, whatever `ASSETS_DIR` says: a shell export or a `.env`
#: entry could name the real one, and `load_dotenv` does not override this.
TEST_ASSETS_DIR = tempfile.mkdtemp(prefix="newsletter-test-assets-")
os.environ["ASSETS_DIR"] = TEST_ASSETS_DIR
atexit.register(shutil.rmtree, TEST_ASSETS_DIR, ignore_errors=True)


def _record_as_built_from_the_models() -> None:
    """Tell ADR-181's startup check that this database is at head.

    True by construction: called right after `_build_known_state` below drops and
    rebuilds the schema from the models, which takes the ledger with it.
    `built` rather than `baseline`: nobody checked anything; the schema is the
    models' because the fixture makes it so. What this does NOT prove is that
    the migrations build the same schema — that is task-12.
    """
    from app.database import engine, SessionLocal
    from app import schema_migrations

    schema_migrations.SchemaMigrationDB.__table__.create(bind=engine, checkfirst=True)
    with SessionLocal() as session:
        schema_migrations.record(
            session, schema_migrations.migration_files(), schema_migrations.BUILT,
        )


def _build_known_state() -> None:
    """Build the schema and put a known dataset in it, once per run.

    **Called at conftest load, not from a session fixture — and it used to be
    one.** Test modules read the seed at collection time (`test_overrides.py`
    resolves `DECISION_MODULE` at module level), and collection happens before
    any fixture runs. As the autouse fixture `_known_state`, this rebuilt the
    database only *after* those reads, so they saw whatever the previous run
    had left behind — which happened to be the same seed, until a run started
    from an empty schema (`_start_from_an_empty_schema`, 2026-10-03) and
    collection found nothing. Built here, collection reads this run's data.

    **Known state is the point, not merely isolation.** The 2026-07-31 entry
    that asked for this database diagnosed the real damage precisely: tests had
    been rewritten to tolerate drift — resolving fixtures by shape, asserting
    on deltas rather than absolutes — because the data underneath them moved.
    That treated the symptom. With a database the suite owns, roughly forty
    tests can reach for a variant or a sent send instance again and find one,
    and assertions can go back to being absolute.

    `create_all` rather than the migrations: those are historical deltas that
    assume a populated database (0012 literally encodes a row count measured on
    the dev database), and the models are the schema of record.
    """
    from app.database import Base, engine
    from app.auth import service as auth
    from app.database import SessionLocal

    assert engine.url.database == _database_name(TEST_DATABASE_URL), (
        f"the engine bound to {engine.url!r}, which is not the test database — "
        "something imported app.database before this conftest ran"
    )

    # Every model module, imported for its side effect of registering tables on
    # `Base.metadata`. `create_all` builds only what it has been told about, so
    # a model nobody imported is a table that silently does not exist.
    import main  # noqa: F401  — imports every router, and therefore every model

    # **Dropped and rebuilt, not created-if-missing.** `create_all` skips a
    # table that already exists, INCLUDING its indexes — so a constraint added
    # to a model later never reaches a test database built before it, and the
    # harness quietly enforces a different schema from production. That
    # happened within an hour of this file existing: `pending_actions` lost its
    # partial unique index and two tests started passing against a database
    # that could not have refused them.
    #
    # Disposable has to mean disposable. The models are the schema of record,
    # and this is the only way to be sure the suite is running against them.
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    # drop_all took the ledger with it; the rebuilt schema is the models', so
    # say so again for anything in this run that reads the ledger.
    _record_as_built_from_the_models()

    session = SessionLocal()
    try:
        auth.bootstrap(session)
    finally:
        session.close()

    from scripts import seed_demo_data

    seed_demo_data.seed()
    _ensure_send_instances_in_both_states()


def _ensure_send_instances_in_both_states() -> None:
    """The two rows the demo seed does not leave behind.

    Tests need a `sent` send instance (to assert that sending it again is
    refused) and a `draft` one (to assert that sending works at all). The seed
    fires its single send through the mock provider, which lands it in whatever
    state the audience produced — `no_recipients` for an empty one — so neither
    state is guaranteed.

    Marked here rather than in the seed, because the seed describes a plausible
    company and this describes what the harness needs. A seed that claimed to
    have sent something it did not send would be a lie in the demo data, and
    the demo data is also what a person looks at.
    """
    from app.database import SessionLocal
    from app.delivery.db_models import SendInstanceDB

    session = SessionLocal()
    try:
        rows = session.query(SendInstanceDB).order_by(SendInstanceDB.id).all()
        if not rows:
            return
        states = {row.status for row in rows}

        if "sent" not in states:
            rows[0].status = "sent"

        if "draft" not in states:
            # Through the ORM, not raw SQL: `sent_count` and friends carry
            # PYTHON-side defaults, which an INSERT statement never sees. The
            # first version of this used `text()` and hit a not-null violation
            # on a column the model fills for free.
            source = rows[0]
            session.add(SendInstanceDB(
                snapshot_id=source.snapshot_id,
                brand_id=source.brand_id,
                name=f"{source.name} (draft, for the test suite)",
                status="draft",
                provider=source.provider,
            ))
        session.commit()
    finally:
        session.close()


_build_known_state()


# --- the brand boundary (ADR-172) -------------------------------------------
#
# These four fixtures moved here from `test_brand_scoping.py` on 2026-09-19,
# before any of ADR-172 was built, and that order is deliberate: the fixtures
# must not be part of the change they are used to validate.
#
# **The rule they exist to make easy.** ADR-172's boundary is enforced by a
# filter, and *every* fallback in this codebase returns the default brand — so
# a cross-brand assertion written against the default brand cannot fail when
# the filter is deleted. `test_api_guard.py` already records this happening:
# "A fallback that equals the expected value is not a test." Reach for
# `foreign_brand` and `foreign_api`, not `default_brand`, whenever the point of
# the test is that a boundary holds.

import uuid
from contextlib import contextmanager


@pytest.fixture
def db():
    """A session with the built-in roles present.

    Files that already declare their own `db` keep it — pytest resolves the
    closest definition — so this serves the files that had none.
    """
    from app.auth import service as auth
    from app.database import SessionLocal

    session = SessionLocal()
    auth.bootstrap(session)
    try:
        yield session
    finally:
        session.close()


@pytest.fixture
def default_brand(db):
    from app.auth import service as auth

    return auth.ensure_default_brand(db)


#: Example legal details a test brand's default profile carries (task-357).
COMPLETE_PROFILE = {
    "legal_company_name": "Test Brand GmbH",
    "legal_address": "Example Street 1\n10115 Example City",
    "imprint_url": "https://example.test/imprint",
    "privacy_url": "https://example.test/privacy",
    "unsubscribe_text": "Unsubscribe",
}


@pytest.fixture
def temp_brand(db):
    """A second brand, so "multi-brand" is an actual state and not a theory."""
    from app.audience.db_models import AudienceGroupDB
    from app.auth.db_models import BrandDB, RoleAssignmentDB, SessionDB
    from app.brand_profiles.db_models import BrandProfileDB
    from app.campaigns.db_models import CampaignDB, VariantDB
    from app.content.db_models import ContentRecordDB
    from app.delivery.db_models import SendInstanceDB
    from app.recipients.db_models import ConsentEventDB

    created: list[int] = []

    def make(label: str = "second") -> "BrandDB":
        brand = BrandDB(key=f"{label}-{uuid.uuid4().hex[:8]}", name=f"Test {label}")
        db.add(brand)
        db.commit()
        db.refresh(brand)
        created.append(brand.id)
        # A complete default profile, as the seed gives the default brand:
        # every email carries legal details, and a send from an incomplete
        # profile is refused (task-357). A test about that refusal empties it.
        from app.brand_profiles.service import ensure_default_profile
        profile = ensure_default_profile(db, brand.id)
        profile.field_values = dict(COMPLETE_PROFILE)
        db.commit()
        return brand

    yield make

    # Every table that carries a brand FK, or the delete fails and the brand
    # survives the run. That is not hypothetical: a MUTATION run left two
    # brands behind, because disabling the guard under test let a POST that
    # should have been refused create a campaign — and campaigns were missing
    # from this list. Mutation testing deliberately breaks the code that
    # refuses things, so cleanup here has to assume the test did the opposite
    # of what it asserts.
    #
    # **`consent_events` was missing until 2026-09-19.** `ConsentEventDB`
    # gained a NOT NULL `brand_id` (ADR-163's addendum) after this list was
    # written, and nothing pointed the list at the change — the same shape of
    # rot as `delete_brand`'s hand-kept `holders` dict, logged separately.
    #
    # ADR-172 point 5 adds no brand columns to any nested table, so this list
    # is stable across the whole build: the roots it names are the roots.
    for brand_id in created:
        campaign_ids = [
            c.id for c in db.query(CampaignDB).filter(CampaignDB.brand_id == brand_id).all()
        ]
        if campaign_ids:
            db.query(VariantDB).filter(VariantDB.campaign_id.in_(campaign_ids)).delete(
                synchronize_session=False
            )
            db.query(CampaignDB).filter(CampaignDB.id.in_(campaign_ids)).delete(
                synchronize_session=False
            )
        db.query(SendInstanceDB).filter(SendInstanceDB.brand_id == brand_id).delete()
        db.query(ContentRecordDB).filter(ContentRecordDB.brand_id == brand_id).delete()
        db.query(AudienceGroupDB).filter(AudienceGroupDB.brand_id == brand_id).delete()
        db.query(ConsentEventDB).filter(ConsentEventDB.brand_id == brand_id).delete()
        db.query(RoleAssignmentDB).filter(RoleAssignmentDB.brand_id == brand_id).delete()
        db.query(SessionDB).filter(SessionDB.brand_id == brand_id).update({"brand_id": None})
        db.query(BrandProfileDB).filter(BrandProfileDB.brand_id == brand_id).delete()
        # A brand's expression dictionary (task-365), started on first use.
        from app.expressions.db_models import ExpressionEntryDB
        db.query(ExpressionEntryDB).filter(ExpressionEntryDB.brand_id == brand_id).delete()
        db.query(BrandDB).filter(BrandDB.id == brand_id).delete()
    db.commit()


@pytest.fixture
def foreign_brand(temp_brand):
    """A brand that is **not** the default one.

    Named for what it is for rather than what it is: the brand a caller is not
    authorised on. A test that wants "some other brand" should reach for this,
    because the moment it reaches for the default one instead, the fallback it
    is trying to catch returns the value it is asserting.
    """
    return temp_brand("foreign")


@pytest.fixture
def one_editor():
    """One editing machine for the whole test (see `tests.machine.editor`)."""
    from tests.machine import editor_session

    with editor_session() as headers:
        yield headers


@pytest.fixture
def foreign_api(foreign_brand):
    """`machine()` headers for a credential granted on the non-default brand.

    Yields a factory taking the permission list, so a test says which powers
    the machine holds and never has to remember to pass `brand_id=` — the
    argument whose omission silently moves the test back onto the default
    brand, where it proves nothing.
    """
    from tests.machine import machine

    @contextmanager
    def make(permissions):
        with machine(permissions, brand_id=foreign_brand.id) as headers:
            yield headers

    return make


#: Hosts a test must never reach (task-346). `main.py` loads `.env` when a test
#: imports the app, so the real keys are in the environment for the rest of the
#: run; on 2026-10-10 a test planned a send with provider "resend" without
#: faking it and two real Resend calls went out.
REAL_VENDOR_HOSTS = (
    "api.resend.com", "api.anthropic.com",
    # The browsers' push services a Web Push endpoint points at (ADR-205).
    # Matched with their subdomains, so a Windows endpoint on any regional
    # `*.notify.windows.com` host is refused too.
    "fcm.googleapis.com", "updates.push.services.mozilla.com",
    "web.push.apple.com", "notify.windows.com",
)


def _is_real_vendor(url) -> bool:
    host = urlsplit(str(url)).hostname or ""
    return any(host == vendor or host.endswith("." + vendor) for vendor in REAL_VENDOR_HOSTS)


@pytest.fixture(autouse=True)
def _system_mail_is_mock(monkeypatch):
    """Sign-in codes take the dev path in tests, whatever `.env` says.

    A demo machine's `.env` sets `SYSTEM_MAIL_PROVIDER=resend` (2026-11-26).
    The vendor guard below stops the mail, but then delivery counts as failed
    and every test that signs in through `request_login_code` gets no code. A
    test that needs a real provider sets it itself, after this runs."""
    monkeypatch.setenv("SYSTEM_MAIL_PROVIDER", "mock")
    monkeypatch.delenv("AUTH_DEV_SHOW_CODE", raising=False)
    # Same for the public address: the demo's tunnel host would otherwise reach
    # every rendered link and image, and tests assume the development default.
    monkeypatch.delenv("PUBLIC_BASE_URL", raising=False)


@pytest.fixture(autouse=True)
def _no_real_vendor_calls(monkeypatch):
    """Refuse any `httpx.post` to a real vendor, whatever `.env` holds.

    Every real adapter calls the module-level `httpx.post`, so this is the one
    place they all pass through. A test that fakes `httpx.post` itself replaces
    this guard for its own duration, which is what the adapter tests do."""
    import httpx

    real_post = httpx.post

    def guarded(url, *args, **kwargs):
        if _is_real_vendor(url):
            raise RuntimeError(
                f"a test tried to reach a real vendor ({url}); fake httpx.post or "
                "use the mock provider — no real email, push or AI calls in tests"
            )
        return real_post(url, *args, **kwargs)

    monkeypatch.setattr(httpx, "post", guarded)


@pytest.fixture
def one_mail_per_call(monkeypatch):
    """For a test that acts between two people of a send: with batches the
    provider is called for many at once (task-127.3), so there is no between."""
    from app.delivery.providers.mock import MockProvider

    monkeypatch.setattr(MockProvider, "batch_size", 1)
