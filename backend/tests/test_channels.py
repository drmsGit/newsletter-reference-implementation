"""Channel is an attribute on the variant — ADR-160 point 4, built 2026-09-17.

Until this landed, the word "channel" appeared in one column in the whole
database: `delivery_executions.channel`, defaulting to `'email'`. That is a
**denormalised copy written at plan time**, not the model's home for it, so a
system that had designed six ADRs' worth of omni-channel could not say what
channel anything *was* until it was already being sent.

The two tests worth reading first are `test_the_column_refuses_a_variant_with
_no_channel` and `test_an_unregistered_channel_is_refused_even_by_a_hand_
crafted_post`. Both pin fail-closed decisions that are invisible when they work
and silent when they break: a default on the column would quietly make every
un-channelled variant an email, and a dropdown that hides a channel while the
route still accepts it is not a control.
"""
import uuid

import pytest
from sqlalchemy.exc import IntegrityError

from app.audit.db_models import AuditEventDB
from app.auth import service as auth
from app.auth.db_models import RoleAssignmentDB, RoleDB, SessionDB, UserDB
from app.auth.permissions import ADMIN
from app.campaigns import duplication
from app.campaigns.db_models import CampaignDB, ModuleInstanceDB, VariantDB
from app.campaigns.service import brand_of_variant, create_campaign
from app.campaigns.service import (
    create_module_for_variant, create_variant_for_campaign,
)
from app.channels.registry import get_channel, list_channels, max_modules_for
from app.modules.registry import get_manifest, list_manifests
from app.database import SessionLocal
from app.settings.service import (
    CHANNEL_AVAILABILITY_KEY, available_channels, channel_available,
    set_channel_available, set_config,
)

PREFIX = "chantest"


def _name(label: str) -> str:
    return f"{PREFIX}-{label}-{uuid.uuid4().hex[:8]}"


@pytest.fixture
def db():
    session = SessionLocal()
    auth.bootstrap(session)
    try:
        yield session
    finally:
        session.close()


@pytest.fixture(autouse=True)
def _restore_availability():
    """Availability is a shared config row, so a test that changes it must put
    it back — otherwise the next test runs against a deployment where somebody
    switched push off."""
    from app.settings.db_models import AppConfigDB

    session = SessionLocal()
    row = session.query(AppConfigDB).filter(
        AppConfigDB.key == CHANNEL_AVAILABILITY_KEY
    ).first()
    original = dict(row.value) if row and isinstance(row.value, dict) else None
    session.close()
    yield
    session = SessionLocal()
    if original is None:
        session.query(AppConfigDB).filter(
            AppConfigDB.key == CHANNEL_AVAILABILITY_KEY
        ).delete()
    else:
        set_config(session, CHANNEL_AVAILABILITY_KEY, original)
    session.commit()
    session.close()


@pytest.fixture(scope="module", autouse=True)
def _sweep():
    yield
    session = SessionLocal()
    # In foreign-key order, and covering everything these tests can create
    # even when they fail. An override row blocked the module delete once,
    # which is the same shape of leak the duplication fixtures hit: the sweep
    # has to know about every table the tests touch, because nothing cascades.
    from pathlib import Path

    from app.content.db_models import ContentRecordDB, ContentVersionDB
    from app.overrides.db_models import ContentOverrideDB
    from app.snapshots.db_models import SnapshotDB

    ids = [c.id for c in session.query(CampaignDB).filter(
        CampaignDB.name.like(f"{PREFIX}-%")).all()]
    vids = [v.id for v in session.query(VariantDB).filter(
        VariantDB.campaign_id.in_(ids or [-1])).all()]
    mids = [m.id for m in session.query(ModuleInstanceDB).filter(
        ModuleInstanceDB.variant_id.in_(vids or [-1])).all()]

    # Sends first: a send instance references a snapshot, which references a
    # variant. Deleting inwards-out is the only order that works, and every
    # table added to these tests has to be added here — nothing cascades.
    from app.audience.db_models import AudienceGroupDB, AudienceGroupMemberDB
    from app.delivery.db_models import DeliveryExecutionDB, SendInstanceDB
    from app.recipients.db_models import AddressabilityDB, ConsentEventDB, RecipientDB

    snap_ids = [r.id for r in session.query(SnapshotDB).filter(
        SnapshotDB.variant_id.in_(vids or [-1])).all()]
    send_ids = [r.id for r in session.query(SendInstanceDB).filter(
        SendInstanceDB.snapshot_id.in_(snap_ids or [-1])).all()]
    session.query(DeliveryExecutionDB).filter(
        DeliveryExecutionDB.send_instance_id.in_(send_ids or [-1])).delete(synchronize_session=False)
    session.query(SendInstanceDB).filter(
        SendInstanceDB.id.in_(send_ids or [-1])).delete(synchronize_session=False)

    group_ids = [r.id for r in session.query(AudienceGroupDB).filter(
        AudienceGroupDB.name.like(f"{PREFIX}-%")).all()]
    session.query(AudienceGroupMemberDB).filter(
        AudienceGroupMemberDB.group_id.in_(group_ids or [-1])).delete(synchronize_session=False)
    session.query(AudienceGroupDB).filter(
        AudienceGroupDB.id.in_(group_ids or [-1])).delete(synchronize_session=False)

    recipient_ids = [r.id for r in session.query(RecipientDB).filter(
        RecipientDB.external_id.like(f"{PREFIX}-%")).all()]
    session.query(ConsentEventDB).filter(
        ConsentEventDB.recipient_id.in_(recipient_ids or [-1])).delete(synchronize_session=False)
    session.query(AddressabilityDB).filter(
        AddressabilityDB.recipient_id.in_(recipient_ids or [-1])).delete(synchronize_session=False)
    session.query(DeliveryExecutionDB).filter(
        DeliveryExecutionDB.recipient_id.in_(recipient_ids or [-1])).delete(synchronize_session=False)
    session.query(RecipientDB).filter(
        RecipientDB.id.in_(recipient_ids or [-1])).delete(synchronize_session=False)

    session.query(ContentOverrideDB).filter(
        ContentOverrideDB.module_instance_id.in_(mids or [-1])).delete(synchronize_session=False)
    # No snapshot writes a file since ADR-183 point 5, so there is none to
    # remove (the columns that pointed at one were dropped by 0028).
    session.query(SnapshotDB).filter(
        SnapshotDB.variant_id.in_(vids or [-1])).delete(synchronize_session=False)
    session.query(ModuleInstanceDB).filter(
        ModuleInstanceDB.variant_id.in_(vids or [-1])).delete(synchronize_session=False)
    session.query(VariantDB).filter(
        VariantDB.id.in_(vids or [-1])).delete(synchronize_session=False)
    session.query(CampaignDB).filter(
        CampaignDB.id.in_(ids or [-1])).delete(synchronize_session=False)

    cids = [r.id for r in session.query(ContentRecordDB).filter(
        ContentRecordDB.title.like(f"{PREFIX}-%")).all()]
    session.query(ContentVersionDB).filter(
        ContentVersionDB.content_record_id.in_(cids or [-1])).delete(synchronize_session=False)
    session.query(ContentRecordDB).filter(
        ContentRecordDB.id.in_(cids or [-1])).delete(synchronize_session=False)
    session.commit()
    session.close()


@pytest.fixture
def campaign(db):
    brand = auth.ensure_default_brand(db)
    made = create_campaign(db, name=_name("campaign"), brand_id=brand.id, channel="email")
    return db.get(CampaignDB, made.id)


def _client():
    """A fresh API client. Declared here rather than at import time because the
    module-level one in this file follows redirects for the Jinja tests."""
    from fastapi.testclient import TestClient

    from main import app

    return TestClient(app, raise_server_exceptions=False)


class TestTheManifestIsTheChannel:
    """ADR-160 point 6 — two files, no config step, no registry table."""

    def test_push_declares_one_module_and_email_declares_none(self, db):
        assert max_modules_for("push") == 1, (
            "push must declare max one module. ADR-160 point 2 requires that to "
            "be 'a declared capability rather than the composition code "
            "special-casing push' — a number in a file is how that promise is kept"
        )
        assert max_modules_for("email") is None, "email is unbounded"

    def test_an_unknown_channel_answers_one_not_unbounded(self, db):
        """Fail-closed. The caller is about to refuse it anyway, and guessing
        'unlimited' for something nobody declared is the wrong way to be wrong."""
        assert max_modules_for(f"no-such-channel-{uuid.uuid4().hex[:6]}") == 1

    def test_registering_is_not_the_same_as_being_available(self, db):
        """ADR-160 point 8's whole distinction, in one assertion."""
        assert get_channel("push") is not None, "push is registered on disk"
        set_channel_available(db, "push", False)
        assert get_channel("push") is not None, (
            "disabling a channel must not unregister it — a company without a "
            "contract still has the files, and deleting them is not how anyone "
            "manages a contract they do not hold"
        )
        assert channel_available(db, "push") is False
        assert "push" not in [c.name for c in available_channels(db)]


class TestTheColumnIsFailClosed:

    def test_the_column_refuses_a_variant_with_no_channel(self, db, campaign):
        """**The most important test here.** A server default would make this
        pass silently and turn every un-channelled variant into an email —
        harmless exactly until a second channel exists, which is now."""
        db.add(VariantDB(campaign_id=campaign.id, name=_name("orphan"), status="draft"))
        with pytest.raises(IntegrityError):
            db.commit()
        db.rollback()

    def test_the_model_declares_no_server_default_either(self):
        """The migration uses a DEFAULT to backfill and then drops it; the model
        must not put one back.

        This is asserted separately from the IntegrityError above because the
        two cover different databases. `server_default` is DDL-generation only,
        so adding one to the model changes nothing about the table that already
        exists — it changes the table `create_all()` builds on a **fresh**
        database, where a caller that forgets the channel would then silently
        get an email variant. That divergence is invisible to every test that
        runs against the migrated database, which is all of them.
        """
        assert VariantDB.__table__.c.channel.server_default is None, (
            "the model grew a server default for channel. The migration "
            "deliberately drops it, so a fresh database built by create_all() "
            "would now disagree with a migrated one"
        )

    def test_every_variant_that_existed_before_today_is_email(self, db):
        """The migration's backfill claim, which is true by construction —
        email was the only thing the system could render or send."""
        assert db.query(VariantDB).filter(VariantDB.channel.is_(None)).count() == 0

    def test_a_variant_keeps_the_channel_it_was_created_with(self, db, campaign):
        variant = create_variant_for_campaign(
            db, campaign_id=campaign.id, name=_name("push"), channel="push", brand_id=campaign.brand_id)
        assert variant.channel == "push"
        assert db.get(VariantDB, variant.id).channel == "push"

    def test_a_push_variant_carries_no_subject_or_preheader(self, db, campaign):
        """Those are fields of an *email*, and since ADR-162 point 1 landed a
        push variant cannot hold one **structurally** — there is no column, and
        `set_envelope_fields` writes only into the module a channel declares
        for its envelope. Push declares none.

        So this no longer tests a guard; it tests that the guard is
        unnecessary. A subject posted at a push variant is discarded by the
        model rather than refused by a check, which is the stronger version."""
        from fastapi.testclient import TestClient

        from main import app

        user = UserDB(email=f"{PREFIX}-{uuid.uuid4().hex[:8]}@example.invalid", is_active=True)
        db.add(user); db.commit(); db.refresh(user)
        role = db.query(RoleDB).filter(RoleDB.key == ADMIN).first()
        db.add(RoleAssignmentDB(user_id=user.id, role_id=role.id,
                                brand_id=auth.ensure_default_brand(db).id))
        db.commit()
        token = auth.create_session(db, user)
        client = TestClient(app, follow_redirects=False, raise_server_exceptions=False)
        client.cookies.set(auth.SESSION_COOKIE, token)
        try:
            name = _name("pushvariant")
            response = client.post(
                f"/ui/campaigns/{campaign.id}/variants",
                data={"name": name, "channel": "push",
                      "subject": "This should not survive",
                      "preheader": "Nor this",
                      "csrf_token": auth.csrf_token_for(token)},
            )
            assert response.status_code == 303
            from app.rendering.service import envelope_fields_for_variant

            variant = db.query(VariantDB).filter(VariantDB.name == name).first()
            assert variant is not None and variant.channel == "push"
            assert db.query(ModuleInstanceDB).filter(
                ModuleInstanceDB.variant_id == variant.id).count() == 0, (
                "a subject posted to a push variant created a module — push "
                "declares no envelope field, so there is nowhere for it to go"
            )
            assert envelope_fields_for_variant(db, variant.id, "push") == {}
        finally:
            db.query(SessionDB).filter(SessionDB.user_id == user.id).delete()
            db.query(RoleAssignmentDB).filter(RoleAssignmentDB.user_id == user.id).delete()
            db.query(AuditEventDB).filter(AuditEventDB.actor_id == user.id).delete(
                synchronize_session=False)
            db.query(UserDB).filter(UserDB.id == user.id).delete()
            db.commit()


class TestTheRouteRefusesWhatTheDropdownHides:
    """ADR-160 point 8: a disabled channel "disappears from the variant-creation
    UI **and is refused server-side if requested directly**". Two halves, and
    only the second one is a control."""

    def _client(self, db):
        from fastapi.testclient import TestClient

        from main import app

        user = UserDB(email=f"{PREFIX}-{uuid.uuid4().hex[:8]}@example.invalid", is_active=True)
        db.add(user); db.commit(); db.refresh(user)
        role = db.query(RoleDB).filter(RoleDB.key == ADMIN).first()
        db.add(RoleAssignmentDB(user_id=user.id, role_id=role.id,
                                brand_id=auth.ensure_default_brand(db).id))
        db.commit()
        token = auth.create_session(db, user)
        client = TestClient(app, follow_redirects=False, raise_server_exceptions=False)
        client.cookies.set(auth.SESSION_COOKIE, token)
        return client, token, user

    def _cleanup(self, db, user):
        db.query(SessionDB).filter(SessionDB.user_id == user.id).delete()
        db.query(RoleAssignmentDB).filter(RoleAssignmentDB.user_id == user.id).delete()
        db.query(AuditEventDB).filter(AuditEventDB.actor_id == user.id).delete(
            synchronize_session=False)
        db.query(UserDB).filter(UserDB.id == user.id).delete()
        db.commit()

    def test_an_unregistered_channel_is_refused_even_by_a_hand_crafted_post(
        self, db, campaign, monkeypatch
    ):
        monkeypatch.setenv("SYSTEM_MAIL_PROVIDER", "mock")
        client, token, user = self._client(db)
        name = _name("smuggled")
        try:
            response = client.post(
                f"/ui/campaigns/{campaign.id}/variants",
                data={"name": name, "channel": "carrier-pigeon",
                      "csrf_token": auth.csrf_token_for(token)},
            )
            assert "error=" in response.headers.get("location", ""), (
                "a channel with no manifest on disk was accepted"
            )
            assert db.query(VariantDB).filter(VariantDB.name == name).count() == 0
        finally:
            self._cleanup(db, user)

    def test_a_registered_but_disabled_channel_is_refused_too(
        self, db, campaign, monkeypatch
    ):
        """Without this, the test above could pass by only checking the disk."""
        monkeypatch.setenv("SYSTEM_MAIL_PROVIDER", "mock")
        set_channel_available(db, "push", False)
        client, token, user = self._client(db)
        name = _name("disabled")
        try:
            response = client.post(
                f"/ui/campaigns/{campaign.id}/variants",
                data={"name": name, "channel": "push",
                      "csrf_token": auth.csrf_token_for(token)},
            )
            assert "error=" in response.headers.get("location", ""), (
                "push was accepted although this deployment has it switched off"
            )
            assert db.query(VariantDB).filter(VariantDB.name == name).count() == 0
        finally:
            self._cleanup(db, user)

    def test_the_same_request_succeeds_when_the_channel_is_on(
        self, db, campaign, monkeypatch
    ):
        """Without this, both tests above could pass by refusing everything."""
        monkeypatch.setenv("SYSTEM_MAIL_PROVIDER", "mock")
        client, token, user = self._client(db)
        name = _name("allowed")
        try:
            response = client.post(
                f"/ui/campaigns/{campaign.id}/variants",
                data={"name": name, "channel": "push",
                      "csrf_token": auth.csrf_token_for(token)},
            )
            assert "error=" not in response.headers.get("location", "")
            assert db.query(VariantDB).filter(VariantDB.name == name).count() == 1
        finally:
            self._cleanup(db, user)

    def test_a_disabled_channel_disappears_from_the_creation_ui(
        self, db, campaign, monkeypatch
    ):
        monkeypatch.setenv("SYSTEM_MAIL_PROVIDER", "mock")
        client, token, user = self._client(db)
        try:
            page = client.get(f"/ui/campaigns/{campaign.id}")
            assert 'value="push"' in page.text, "push should be offered while enabled"
            set_channel_available(db, "push", False)
            page = client.get(f"/ui/campaigns/{campaign.id}")
            assert 'value="push"' not in page.text, (
                "a channel this deployment switched off was still offered"
            )
        finally:
            self._cleanup(db, user)


class TestDuplicationCarriesTheChannel:

    def test_a_copied_push_variant_is_still_a_push_variant(self, db, campaign):
        """Channel is fixed at creation (ADR-160 point 5), so a copy cannot
        re-choose it — and a copy of a push variant whose modules are push
        modules is a push variant by construction."""
        create_variant_for_campaign(
            db, campaign_id=campaign.id, name=_name("original"), channel="push", brand_id=campaign.brand_id)
        report = duplication.duplicate_campaign(
            db,
            campaign_id=campaign.id,
            target_brand_id=campaign.brand_id,
            name=_name("copy"),
            content_mode=duplication.KEEP,
            principal=None, enforced=False,
        )
        copied = db.query(VariantDB).filter(
            VariantDB.campaign_id == report.campaign_id
        ).all()
        assert sorted(v.channel for v in copied) == ["email", "push"], (
            f"the copy's channels came out as {[v.channel for v in copied]} — a "
            "duplicated push variant that arrives as email would render with the "
            "wrong renderer and carry modules its channel does not accept"
        )


class TestAChannelOnlyOffersItsOwnModules:
    """ADR-161 point 7: a channel is "an attribute on the variant **plus which
    manifests it accepts**". ADR-162 point 5 makes that a directory plus a
    declaration plus an assertion.

    This is the leak that made the directory restructure part of the channel
    work rather than a later tidy-up: the registry was flat and global, and the
    add-module dropdown was built once per page, so the moment a second
    channel's manifest existed an email composer was offered it.
    """

    def test_an_email_composer_is_not_offered_push_modules(self):
        email = {m.name for m in list_manifests("email")}
        push = {m.name for m in list_manifests("push")}
        assert push, "no push modules are registered, so this proves nothing"
        assert email, "no email modules are registered, so this proves nothing"
        assert email.isdisjoint(push), (
            f"these modules are offered on both channels: {email & push}. A "
            "manager composing an email would be able to add a module whose "
            "renderer cannot take it"
        )
        assert "notification" not in email

    def test_the_same_name_on_two_channels_resolves_to_different_modules(self):
        """The reason the key is (channel, name) and not name."""
        assert get_manifest("email", "cta") is not None
        assert get_manifest("push", "cta") is None, (
            "an email module resolved on the push channel — the lookup is "
            "ignoring the channel, which is what namespacing exists to prevent"
        )

    def test_a_push_module_loads_without_a_template_file(self):
        """ADR-160 point 2: "a push renderer fills fields and has no layout
        job", because the receiving OS does the rendering. The registry skips a
        manifest with no `.html` counterpart, so push would silently vanish
        without this — declared per module, which keeps ADR-161 point 7's split
        intact (module manifest = fields and limits; channel = cardinality)."""
        manifest = get_manifest("push", "notification")
        assert manifest is not None, "the push module was skipped for having no template"
        assert manifest.has_template is False
        from app.modules.registry import get_template_html
        assert get_template_html("push", "notification") is None

    def test_a_misfiled_manifest_fails_loudly_rather_than_being_offered(self):
        """ADR-162 point 5: "**the assertion matters more than either**" — a
        misfiled manifest would otherwise surface as a manager being offered a
        module that cannot render.

        Deliberately raises rather than logging-and-skipping, which is how a
        merely malformed manifest is treated. The difference: a typo costs that
        one module; a manifest in the wrong directory offers it on a channel
        whose renderer will not take it.
        """
        import json

        from app.modules import registry
        from app.modules.registry import MisfiledManifestError

        misfiled = registry.MODULES_DIR / "push" / f"{PREFIX}_misfiled.json"
        misfiled.write_text(json.dumps({
            "label": "Misfiled", "channel": "email", "cms": False,
            "has_template": False, "variables": [],
        }))
        try:
            registry._registry_mtime = None  # force rediscovery
            with pytest.raises(MisfiledManifestError, match="declares channel"):
                registry.list_manifests("push")
        finally:
            misfiled.unlink(missing_ok=True)
            registry._registry_mtime = None
        # And the registry recovers once the file is gone.
        assert get_manifest("push", "notification") is not None

    def test_the_add_module_form_offers_only_the_variant_s_channel(
        self, db, campaign, monkeypatch
    ):
        """The page-level version of the same thing — the form is rendered per
        variant, so two variants on one page offer different modules."""
        monkeypatch.setenv("SYSTEM_MAIL_PROVIDER", "mock")
        from fastapi.testclient import TestClient

        from main import app

        create_variant_for_campaign(
            db, campaign_id=campaign.id, name=_name("push"), channel="push", brand_id=campaign.brand_id)
        user = UserDB(email=f"{PREFIX}-{uuid.uuid4().hex[:8]}@example.invalid", is_active=True)
        db.add(user); db.commit(); db.refresh(user)
        role = db.query(RoleDB).filter(RoleDB.key == ADMIN).first()
        db.add(RoleAssignmentDB(user_id=user.id, role_id=role.id,
                                brand_id=auth.ensure_default_brand(db).id))
        db.commit()
        token = auth.create_session(db, user)
        client = TestClient(app, follow_redirects=False, raise_server_exceptions=False)
        client.cookies.set(auth.SESSION_COOKIE, token)
        try:
            page = client.get(f"/ui/campaigns/{campaign.id}")
            assert page.status_code == 200
            assert 'value="notification"' in page.text, (
                "the push variant was not offered its own module"
            )
            assert 'value="img_left"' in page.text, (
                "the email variant was not offered its own module"
            )
            # Both appear on the page because both variants are on it. What
            # must not happen is one form offering the other's — counted rather
            # than asserted on the page as a whole.
            assert page.text.count('value="notification"') == 1, (
                "the push module appears more than once — an email variant's "
                "form is offering it"
            )
        finally:
            db.query(SessionDB).filter(SessionDB.user_id == user.id).delete()
            db.query(RoleAssignmentDB).filter(RoleAssignmentDB.user_id == user.id).delete()
            db.query(AuditEventDB).filter(AuditEventDB.actor_id == user.id).delete(
                synchronize_session=False)
            db.query(UserDB).filter(UserDB.id == user.id).delete()
            db.commit()


class TestCardinalityIsDeclaredNotCodedIn:
    """ADR-160 point 2: push is one message rather than a composition, and
    **"the channel declares max one module as a declared capability rather than
    the composition code special-casing push"**.

    That sentence is the test. Nothing in `create_module_for_variant` knows what
    push is — it reads a number out of a manifest. Which is also why a channel
    added later needs no change here.
    """

    def test_a_push_variant_refuses_a_second_module(self, db, campaign):
        variant = create_variant_for_campaign(
            db, campaign_id=campaign.id, name=_name("push"), channel="push", brand_id=campaign.brand_id)
        first = create_module_for_variant(
            # No module_data: a catalogue module's fields come from content
            # (ADR-179's 2026-10-04 addendum); this test is about how many.
            db, variant_id=variant.id, module_type="notification",
            brand_id=brand_of_variant(db, variant.id))
        assert first is not None

        with pytest.raises(ValueError, match="already does"):
            create_module_for_variant(
                db, variant_id=variant.id, module_type="notification",
                brand_id=brand_of_variant(db, variant.id))
        assert db.query(ModuleInstanceDB).filter(
            ModuleInstanceDB.variant_id == variant.id
        ).count() == 1

    def test_an_email_variant_is_not_limited(self, db, campaign):
        """Without this, the test above could pass by refusing every second
        module on every channel."""
        variant = create_variant_for_campaign(
            db, campaign_id=campaign.id, name=_name("email"), channel="email", brand_id=campaign.brand_id)
        for _ in range(3):
            create_module_for_variant(
                db, variant_id=variant.id, module_type="cta", module_data={}, brand_id=brand_of_variant(db, variant.id))
        assert db.query(ModuleInstanceDB).filter(
            ModuleInstanceDB.variant_id == variant.id
        ).count() == 3, "email declares no limit, so three modules must fit"

    def test_the_limit_comes_from_the_manifest_not_from_the_code(self, db, campaign):
        """Change the declared number and the behaviour changes with it —
        which is what "declared capability" has to mean to be worth the words."""
        import json

        from app.channels import registry as channel_registry

        path = channel_registry.CHANNELS_DIR / "email.json"
        original = path.read_text()
        variant = create_variant_for_campaign(
            db, campaign_id=campaign.id, name=_name("capped"), channel="email", brand_id=campaign.brand_id)
        try:
            data = json.loads(original)
            data["max_modules"] = 1
            path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")
            channel_registry._registry_mtime = None

            create_module_for_variant(
                db, variant_id=variant.id, module_type="cta", module_data={}, brand_id=brand_of_variant(db, variant.id))
            with pytest.raises(ValueError, match="already does"):
                create_module_for_variant(
                    db, variant_id=variant.id, module_type="cta", module_data={}, brand_id=brand_of_variant(db, variant.id))
        finally:
            path.write_text(original)
            channel_registry._registry_mtime = None


class TestAModuleMustBelongToItsVariantsChannel:

    def test_a_push_module_cannot_be_added_to_an_email_variant(self, db, campaign):
        """The composer's dropdown is scoped per channel — but a dropdown is
        not a control, and a hand-crafted POST never sees it. Same shape as the
        channel-availability hole one level up."""
        variant = create_variant_for_campaign(
            db, campaign_id=campaign.id, name=_name("email"), channel="email", brand_id=campaign.brand_id)
        with pytest.raises(ValueError, match="not a Email module"):
            create_module_for_variant(
                db, variant_id=variant.id, module_type="notification", module_data={}, brand_id=brand_of_variant(db, variant.id))

    def test_an_email_module_cannot_be_added_to_a_push_variant(self, db, campaign):
        variant = create_variant_for_campaign(
            db, campaign_id=campaign.id, name=_name("push"), channel="push", brand_id=campaign.brand_id)
        with pytest.raises(ValueError, match="not a Push notification module"):
            create_module_for_variant(
                db, variant_id=variant.id, module_type="img_left", module_data={}, brand_id=brand_of_variant(db, variant.id))

    def test_each_channel_still_accepts_its_own(self, db, campaign):
        """Without this, both tests above could pass by refusing everything."""
        email = create_variant_for_campaign(
            db, campaign_id=campaign.id, name=_name("email"), channel="email", brand_id=campaign.brand_id)
        push = create_variant_for_campaign(
            db, campaign_id=campaign.id, name=_name("push"), channel="push", brand_id=campaign.brand_id)
        assert create_module_for_variant(
            db, variant_id=email.id, module_type="img_left", module_data={}, brand_id=brand_of_variant(db, email.id)) is not None
        assert create_module_for_variant(
            db, variant_id=push.id, module_type="notification", module_data={}, brand_id=brand_of_variant(db, push.id)) is not None

    def test_a_full_variant_is_not_offered_the_add_module_form(
        self, db, campaign, monkeypatch
    ):
        monkeypatch.setenv("SYSTEM_MAIL_PROVIDER", "mock")
        from fastapi.testclient import TestClient

        from main import app

        variant = create_variant_for_campaign(
            db, campaign_id=campaign.id, name=_name("push"), channel="push", brand_id=campaign.brand_id)
        user = UserDB(email=f"{PREFIX}-{uuid.uuid4().hex[:8]}@example.invalid", is_active=True)
        db.add(user); db.commit(); db.refresh(user)
        role = db.query(RoleDB).filter(RoleDB.key == ADMIN).first()
        db.add(RoleAssignmentDB(user_id=user.id, role_id=role.id,
                                brand_id=auth.ensure_default_brand(db).id))
        db.commit()
        token = auth.create_session(db, user)
        client = TestClient(app, follow_redirects=False, raise_server_exceptions=False)
        client.cookies.set(auth.SESSION_COOKIE, token)
        try:
            page = client.get(f"/ui/campaigns/{campaign.id}")
            assert 'value="notification"' in page.text, "the empty push variant should offer its module"

            create_module_for_variant(
                db, variant_id=variant.id, module_type="notification",
                brand_id=brand_of_variant(db, variant.id))

            page = client.get(f"/ui/campaigns/{campaign.id}")
            assert "already does" in page.text, (
                "a full push variant still showed an add-module form with no "
                "explanation of why submitting it would fail"
            )
        finally:
            db.query(SessionDB).filter(SessionDB.user_id == user.id).delete()
            db.query(RoleAssignmentDB).filter(RoleAssignmentDB.user_id == user.id).delete()
            db.query(AuditEventDB).filter(AuditEventDB.actor_id == user.id).delete(
                synchronize_session=False)
            db.query(UserDB).filter(UserDB.id == user.id).delete()
            db.commit()


class TestEachChannelRendersItsOwnShape:
    """ADR-162 point 4 — one renderer per channel, keyed by channel and
    auto-registering. The artifact belongs to the channel; the provider merely
    transmits it, so a push artifact is the same whether FCM or OneSignal
    carries it."""

    def _push_variant_with_content(self, db, campaign, **content):
        from app.content.service import create_content

        record = create_content(
            db,
            title=_name("pushcontent"),
            brand_id=campaign.brand_id,
            content={"push_title": "Snow is here",
                     "push_body": "Two metres at 1800m.",
                     "push_link": "https://winter.example/snow", **content},
        )
        variant = create_variant_for_campaign(
            db, campaign_id=campaign.id, name=_name("push"), channel="push", brand_id=campaign.brand_id)
        create_module_for_variant(
            db, variant_id=variant.id, module_type="notification",
            content_record_id=record.id, brand_id=brand_of_variant(db, variant.id))
        return variant, record

    def test_a_push_variant_renders_fields_not_html(self, db, campaign):
        from app.rendering.renderers.base import ROLE_PAYLOAD
        from app.rendering.service import render_variant

        variant, _ = self._push_variant_with_content(db, campaign)
        artifact = render_variant(db, variant.id, mode="preview")

        assert artifact.role == ROLE_PAYLOAD
        assert artifact.body is None, (
            "the push renderer produced a document. ADR-160 point 2: the "
            "receiving OS does all rendering, so a push renderer fills fields "
            "and has no layout job"
        )
        assert artifact.fields["push_title"] == "Snow is here"
        assert artifact.fields["push_body"] == "Two metres at 1800m."

    def test_an_email_variant_still_renders_html(self, db, campaign):
        """Without this, the test above could pass by breaking email."""
        from app.rendering.renderers.base import ROLE_HTML
        from app.rendering.service import render_variant

        variant = create_variant_for_campaign(
            db, campaign_id=campaign.id, name=_name("email"), channel="email", brand_id=campaign.brand_id)
        create_module_for_variant(
            db, variant_id=variant.id, module_type="cta",
            module_data={"label": "Book", "url": "https://x.example"}, brand_id=brand_of_variant(db, variant.id))
        artifact = render_variant(db, variant.id, mode="preview")
        assert artifact.role == ROLE_HTML
        assert artifact.fields is None
        assert "<" in (artifact.body or ""), "email stopped producing markup"

    def test_a_channel_with_no_renderer_refuses_rather_than_falling_back(
        self, db, campaign
    ):
        """A fallback to email would render a push variant as an HTML email and
        deliver something nobody composed."""
        from app.rendering.service import render_variant

        variant = create_variant_for_campaign(
            db, campaign_id=campaign.id, name=_name("orphan"), channel="push", brand_id=campaign.brand_id)
        db.query(VariantDB).filter(VariantDB.id == variant.id).update(
            {"channel": "letterpress"})
        db.commit()
        with pytest.raises(ValueError, match="no renderer is registered"):
            render_variant(db, variant.id, mode="preview")

    def test_an_override_reaches_a_push_field(self, db, campaign):
        """ADR-162 point 1 claims moving fields into modules means "overrides
        work unchanged". That is only true if every channel resolves its fields
        through one path — so this is the test that keeps the second copy of
        that loop from being written."""
        from app.overrides.models import ContentOverrideCreate
        from app.overrides.service import create_content_override
        from app.rendering.service import render_variant

        variant, _ = self._push_variant_with_content(db, campaign)
        module = db.query(ModuleInstanceDB).filter(
            ModuleInstanceDB.variant_id == variant.id).first()
        create_content_override(db, ContentOverrideCreate(
            module_instance_id=module.id,
            field_overrides={"push_title": "Overridden title"},
        ),
            brand_id=brand_of_variant(db, variant.id), author="test")
        artifact = render_variant(db, variant.id, mode="preview")
        assert artifact.fields["push_title"] == "Overridden title", (
            "the override layer did not reach a push field — push is resolving "
            "its content through its own path instead of the shared one"
        )


class TestAPushSnapshotLivesInTheRowNotOnDisk:
    """Decided 2026-09-17 (user). Writing a push payload to a .json beside the
    .html files was the smaller diff and was rejected: it hardens the artifact
    the project has a recorded lean away from, and leaves columns named html_*
    holding a push payload.

    This does NOT decide the open snapshot-storage question. It makes push the
    first channel whose artifact lives in a table.
    """

    def test_a_push_snapshot_is_a_frame_with_its_payload(self, db, campaign):
        """Since ADR-183 no snapshot writes a file; this checks the push payload
        comes back from the frame rather than from a stored copy."""
        from app.snapshots.db_models import SnapshotDB
        from app.snapshots.service import create_snapshot_for_variant, get_snapshot_artifact
        from app.content.service import create_content, create_content_version

        record = create_content(
            db, title=_name("pushcontent"), brand_id=campaign.brand_id,
            content={"push_title": "Ready", "push_body": "Go."})
        create_content_version(
            db, content_record_id=record.id, created_by="test",
            brand_id=campaign.brand_id)
        variant = create_variant_for_campaign(
            db, campaign_id=campaign.id, name=_name("push"), channel="push", brand_id=campaign.brand_id)
        create_module_for_variant(
            db, variant_id=variant.id, module_type="notification",
            content_record_id=record.id, brand_id=brand_of_variant(db, variant.id))

        snapshot = create_snapshot_for_variant(
                db, variant_id=variant.id, brand_id=brand_of_variant(db, variant.id))
        try:
            row = db.get(SnapshotDB, snapshot.id)
            # The frame is in the row (ADR-183), and the payload renders from it.
            assert row.render_context["channel"] == "push"
            stored = get_snapshot_artifact(db, snapshot.id, brand_id=brand_of_variant(db, variant.id))
            assert stored["role"] == "payload"
            assert stored["fields"]["push_title"] == "Ready"
        finally:
            db.query(SnapshotDB).filter(SnapshotDB.id == snapshot.id).delete()
            db.commit()

    def test_a_push_snapshot_still_refuses_unpublished_content(self, db, campaign):
        """The same rule email has (ADR-128). Storage shape changed; the
        publication gate did not."""
        from app.rendering.service import UnpublishedContentError
        from app.snapshots.service import create_snapshot_for_variant
        from app.content.service import create_content

        record = create_content(
            db, title=_name("unpublished"), brand_id=campaign.brand_id,
            content={"push_title": "Draft", "push_body": "Not frozen."})
        variant = create_variant_for_campaign(
            db, campaign_id=campaign.id, name=_name("push"), channel="push", brand_id=campaign.brand_id)
        create_module_for_variant(
            db, variant_id=variant.id, module_type="notification",
            content_record_id=record.id, brand_id=brand_of_variant(db, variant.id))

        with pytest.raises(UnpublishedContentError):
            create_snapshot_for_variant(
                db, variant_id=variant.id, brand_id=brand_of_variant(db, variant.id))

    def test_the_artifact_reads_back_for_both_shapes(self, db, campaign):
        from app.snapshots.db_models import SnapshotDB
        from app.snapshots.service import create_snapshot_for_variant, get_snapshot_artifact
        from app.content.service import create_content, create_content_version

        record = create_content(
            db, title=_name("both"), brand_id=campaign.brand_id,
            content={"push_title": "Hi", "push_body": "There",
                     "headline_medium": "Hi", "body_medium": "There"})
        create_content_version(
            db, content_record_id=record.id, created_by="test",
            brand_id=campaign.brand_id)

        push = create_variant_for_campaign(
            db, campaign_id=campaign.id, name=_name("push"), channel="push", brand_id=campaign.brand_id)
        create_module_for_variant(db, variant_id=push.id,
                                  module_type="notification", content_record_id=record.id, brand_id=brand_of_variant(db, push.id))
        email = create_variant_for_campaign(
            db, campaign_id=campaign.id, name=_name("email"), channel="email", brand_id=campaign.brand_id)
        create_module_for_variant(db, variant_id=email.id,
                                  module_type="img_left", content_record_id=record.id, brand_id=brand_of_variant(db, email.id))

        push_snap = create_snapshot_for_variant(
                db, variant_id=push.id, brand_id=brand_of_variant(db, push.id))
        email_snap = create_snapshot_for_variant(
                db, variant_id=email.id, brand_id=brand_of_variant(db, email.id))
        try:
            assert get_snapshot_artifact(db, push_snap.id, brand_id=brand_of_variant(db, push_snap.variant_id))["role"] == "payload"
            assert get_snapshot_artifact(db, email_snap.id, brand_id=brand_of_variant(db, email_snap.variant_id))["role"] == "html", (
                "email's snapshot stopped reading back — the inline branch is "
                "catching a case it should not"
            )
        finally:
            db.query(SnapshotDB).filter(
                SnapshotDB.id.in_([push_snap.id, email_snap.id])).delete(
                    synchronize_session=False)
            db.commit()


class TestPushContentIsAuthoredNotDerived:
    """ADR-160 point 3: "channel fields are **separate and required — never
    derived from email fields**", because deriving a 40-character push title
    from a 60-character headline at render time is the rendering-time
    transformation point 1 rejects.

    Which means the content form needs a place to write them. Until this, push
    rendering worked and no manager could reach it — the record had to be
    created in Python.
    """

    def _admin(self, db):
        from fastapi.testclient import TestClient

        from main import app

        user = UserDB(email=f"{PREFIX}-{uuid.uuid4().hex[:8]}@example.invalid", is_active=True)
        db.add(user); db.commit(); db.refresh(user)
        role = db.query(RoleDB).filter(RoleDB.key == ADMIN).first()
        db.add(RoleAssignmentDB(user_id=user.id, role_id=role.id,
                                brand_id=auth.ensure_default_brand(db).id))
        db.commit()
        token = auth.create_session(db, user)
        client = TestClient(app, follow_redirects=False, raise_server_exceptions=False)
        client.cookies.set(auth.SESSION_COOKIE, token)
        return client, token, user

    def _cleanup(self, db, user):
        db.query(SessionDB).filter(SessionDB.user_id == user.id).delete()
        db.query(RoleAssignmentDB).filter(RoleAssignmentDB.user_id == user.id).delete()
        db.query(AuditEventDB).filter(AuditEventDB.actor_id == user.id).delete(
            synchronize_session=False)
        db.query(UserDB).filter(UserDB.id == user.id).delete()
        db.commit()

    def test_the_routes_accept_exactly_the_fields_the_manifest_declares(self):
        """FastAPI needs the form parameters spelled out, so the route holds a
        hand-written list beside a manifest — which is where drift lives. This
        is the assertion that makes adding a push field to the manifest and
        forgetting the route a failing test rather than a silent no-op."""
        from app.frontend.router import PUSH_CONTENT_FIELDS

        declared = tuple(v.name for v in get_manifest("push", "notification").variables)
        assert set(PUSH_CONTENT_FIELDS) == set(declared), (
            f"the content form accepts {sorted(PUSH_CONTENT_FIELDS)} but the push "
            f"manifest declares {sorted(declared)} — a field in one and not the "
            "other is either unauthorable or silently dropped"
        )

    def test_the_rendered_form_carries_its_own_section_marker(self, db, monkeypatch):
        """The marker is what makes "cleared" expressible, so the form has to
        actually emit it — a route reading a field no template sends is a
        guard that silently never fires."""
        monkeypatch.setenv("SYSTEM_MAIL_PROVIDER", "mock")
        client, token, user = self._admin(db)
        try:
            page = client.get("/ui/content")
            assert 'name="channel_sections_present"' in page.text
            assert 'value="push"' in page.text
        finally:
            self._cleanup(db, user)

    def test_a_manager_can_author_push_copy_through_the_form(self, db, monkeypatch):
        monkeypatch.setenv("SYSTEM_MAIL_PROVIDER", "mock")
        from app.content.db_models import ContentRecordDB

        client, token, user = self._admin(db)
        title = _name("authored")
        try:
            page = client.get("/ui/content")
            assert 'name="push_title"' in page.text, (
                "the create form has no push fields, so push copy cannot be written"
            )

            response = client.post("/ui/content", data={
                "title": title, "headline_medium": "Winter spa",
                "push_title": "Fresh snow", "push_body": "2m base.",
                "csrf_token": auth.csrf_token_for(token)})
            assert response.status_code == 303

            record = db.query(ContentRecordDB).filter(
                ContentRecordDB.title == title).first()
            assert record is not None
            assert record.content["push_title"] == "Fresh snow"
            assert record.content["headline_medium"] == "Winter spa", (
                "the email fields must survive alongside the push ones"
            )
        finally:
            db.query(ContentRecordDB).filter(ContentRecordDB.title == title).delete()
            db.commit()
            self._cleanup(db, user)

    def test_an_empty_push_title_is_absent_rather_than_blank(self, db, monkeypatch):
        """Absent means nothing was written for push; a stored "" would say
        push copy was written blank (`PRESENCE_SIGNIFICANT_GROUPS`)."""
        monkeypatch.setenv("SYSTEM_MAIL_PROVIDER", "mock")
        from app.content.db_models import ContentRecordDB

        client, token, user = self._admin(db)
        title = _name("emailonly")
        try:
            client.post("/ui/content", data={
                "title": title, "headline_medium": "Just an email",
                "push_title": "", "push_body": "",
                "csrf_token": auth.csrf_token_for(token)})
            record = db.query(ContentRecordDB).filter(
                ContentRecordDB.title == title).first()
            assert "push_title" not in record.content, (
                f"an empty push title was stored as {record.content.get('push_title')!r}, "
                "so this record now looks prepared for a channel nobody prepared it for"
            )
        finally:
            db.query(ContentRecordDB).filter(ContentRecordDB.title == title).delete()
            db.commit()
            self._cleanup(db, user)

    def test_editing_with_push_switched_off_does_not_erase_push_copy(
        self, db, monkeypatch
    ):
        """**The reason the form fields default to None rather than "".**

        The edit route used to rebuild `content` from scratch, so any key the
        form did not carry was dropped. Harmless while the form knew every
        field; a data-loss bug the moment a section is conditionally rendered.
        """
        monkeypatch.setenv("SYSTEM_MAIL_PROVIDER", "mock")
        from app.content.db_models import ContentRecordDB
        from app.content.service import create_content

        client, token, user = self._admin(db)
        record = create_content(
            db, title=_name("haspush"), brand_id=auth.ensure_default_brand(db).id,
            content={"headline_medium": "Spa", "push_title": "Booked out soon",
                     "push_body": "Only 3 rooms left."})
        set_channel_available(db, "push", False)
        try:
            page = client.get(f"/ui/content/{record.id}")
            assert 'name="push_title"' not in page.text, (
                "push is switched off but its fields are still rendered"
            )
            # The form the manager submits carries no push fields at all.
            client.post(f"/ui/content/{record.id}/edit", data={
                "title": record.title, "headline_medium": "Spa, revised",
                "csrf_token": auth.csrf_token_for(token)})

            stored = db.get(ContentRecordDB, record.id)
            db.refresh(stored)
            assert stored.content["headline_medium"] == "Spa, revised"
            assert stored.content.get("push_title") == "Booked out soon", (
                "editing a record while push was switched off erased its push "
                "copy — the form not asking about a field is not the author "
                "clearing it"
            )
        finally:
            db.query(ContentRecordDB).filter(ContentRecordDB.id == record.id).delete()
            db.commit()
            self._cleanup(db, user)

    def test_clearing_a_push_field_on_a_form_that_asks_does_remove_it(
        self, db, monkeypatch
    ):
        """Without this, the test above could pass by never removing anything."""
        monkeypatch.setenv("SYSTEM_MAIL_PROVIDER", "mock")
        from app.content.db_models import ContentRecordDB
        from app.content.service import create_content

        client, token, user = self._admin(db)
        record = create_content(
            db, title=_name("clearable"), brand_id=auth.ensure_default_brand(db).id,
            content={"headline_medium": "Spa", "push_title": "Remove me"})
        try:
            client.post(f"/ui/content/{record.id}/edit", data={
                "title": record.title, "headline_medium": "Spa",
                # The marker the rendered form carries. Its presence is what
                # says "this form asked about push", which is the only way an
                # empty value can mean "cleared" — FastAPI gives None for an
                # absent AND an empty `str | None`, so the parameter itself
                # cannot carry that distinction.
                "channel_sections_present": "push",
                "push_title": "", "push_body": "",
                "csrf_token": auth.csrf_token_for(token)})
            stored = db.get(ContentRecordDB, record.id)
            db.refresh(stored)
            assert "push_title" not in stored.content, (
                "an author cleared the push title and it survived"
            )
        finally:
            db.query(ContentRecordDB).filter(ContentRecordDB.id == record.id).delete()
            db.commit()
            self._cleanup(db, user)


class TestTheContentOverviewShowsEveryChannelsCopy:
    """Reported by the user 2026-09-17: push copy could be written and then
    became invisible — the read view listed only the email fields, so the only
    way to see what a record said on push was to open the editor.

    Tabs rather than one stacked list, deliberately. ADR-160 point 3 keeps the
    two sets **separately authored**, and stacking them invites reading the
    email text as a fallback for a missing push title — which is the derivation
    that ADR rejects, arriving through the UI instead of through the renderer.
    """

    def _admin(self, db):
        from fastapi.testclient import TestClient

        from main import app

        user = UserDB(email=f"{PREFIX}-{uuid.uuid4().hex[:8]}@example.invalid", is_active=True)
        db.add(user); db.commit(); db.refresh(user)
        role = db.query(RoleDB).filter(RoleDB.key == ADMIN).first()
        db.add(RoleAssignmentDB(user_id=user.id, role_id=role.id,
                                brand_id=auth.ensure_default_brand(db).id))
        db.commit()
        token = auth.create_session(db, user)
        client = TestClient(app, follow_redirects=False, raise_server_exceptions=False)
        client.cookies.set(auth.SESSION_COOKIE, token)
        return client, token, user

    def _cleanup(self, db, user, record_ids=()):
        from app.content.db_models import ContentRecordDB

        if record_ids:
            db.query(ContentRecordDB).filter(
                ContentRecordDB.id.in_(record_ids)).delete(synchronize_session=False)
        db.query(SessionDB).filter(SessionDB.user_id == user.id).delete()
        db.query(RoleAssignmentDB).filter(RoleAssignmentDB.user_id == user.id).delete()
        db.query(AuditEventDB).filter(AuditEventDB.actor_id == user.id).delete(
            synchronize_session=False)
        db.query(UserDB).filter(UserDB.id == user.id).delete()
        db.commit()

    def test_stored_push_copy_is_visible_without_opening_the_editor(
        self, db, monkeypatch
    ):
        monkeypatch.setenv("SYSTEM_MAIL_PROVIDER", "mock")
        from app.content.service import create_content

        client, token, user = self._admin(db)
        record = create_content(
            db, title=_name("readable"), brand_id=auth.ensure_default_brand(db).id,
            content={"headline_medium": "Praia da Marinha", "body_medium": "Go early.",
                     "push_title": "Beat the crowds", "push_body": "Arrive before 09:00."})
        try:
            page = client.get(f"/ui/content/{record.id}")
            assert page.status_code == 200

            # **Scoped to the read pane, and that is the whole test.** Asserting
            # the string appears anywhere on the page passes even with the read
            # tabs deleted, because the edit form carries the same value in an
            # `<input value="...">` — which is precisely the state the user
            # reported: stored, and visible only to someone who opens the
            # editor. A mutation proved the unscoped version useless.
            assert 'id="read-push"' in page.text, "the push read pane is missing"
            read_pane = page.text.split('id="read-push"')[1].split("</div>")[0]
            assert "Beat the crowds" in read_pane, (
                "the record's push copy is stored but does not appear in the "
                "overview — it can only be seen by opening the edit form"
            )
            assert 'data-bs-target="#read-push"' in page.text
        finally:
            self._cleanup(db, user, [record.id])

    def test_a_record_with_no_push_copy_says_so_rather_than_showing_the_email_text(
        self, db, monkeypatch
    ):
        """The failure mode worth preventing: a blank push tab that quietly
        borrows the headline would be the derivation ADR-160 point 3 forbids,
        implemented in a template."""
        monkeypatch.setenv("SYSTEM_MAIL_PROVIDER", "mock")
        from app.content.service import create_content

        client, token, user = self._admin(db)
        record = create_content(
            db, title=_name("emailonly"), brand_id=auth.ensure_default_brand(db).id,
            content={"headline_medium": "A headline for an inbox",
                     "body_medium": "Long-form body copy."})
        try:
            page = client.get(f"/ui/content/{record.id}")
            read_pane = page.text.split('id="read-push"')[1].split("</div>")[0]
            push_tab = read_pane
            assert "A headline for an inbox" not in push_tab, (
                "the push tab showed the email headline — a notification is not "
                "a shortened email, and presenting one as the other is exactly "
                "what ADR-160 point 3 refuses"
            )
            # A neutral statement of fact, NOT a readiness verdict. Readiness
            # is a person's mark, shown in its own block (ADR-174 point 1,
            # task-287); the channel's fields say what is written, never
            # whether the record is ready.
            assert "Nothing written for this channel yet" in page.text
            assert "ready" not in read_pane.lower(), (
                "the push fields pane spoke of readiness — readiness is a "
                "person's mark, not which fields are full"
            )
        finally:
            self._cleanup(db, user, [record.id])

    def test_a_single_channel_deployment_sees_no_tabs_at_all(self, db, monkeypatch):
        """Same promise ADR-150 point 4 makes about the brand switcher: a
        company using one channel never has to think about the switcher."""
        monkeypatch.setenv("SYSTEM_MAIL_PROVIDER", "mock")
        from app.content.service import create_content

        client, token, user = self._admin(db)
        record = create_content(
            db, title=_name("single"), brand_id=auth.ensure_default_brand(db).id,
            content={"headline_medium": "Just email", "body_medium": "."})
        set_channel_available(db, "push", False)
        try:
            page = client.get(f"/ui/content/{record.id}")
            assert 'data-bs-target="#read-push"' not in page.text
            assert "nav-tabs" not in page.text, (
                "a one-channel deployment was shown a channel switcher"
            )
            assert "Just email" in page.text, "the email copy must still render"
        finally:
            self._cleanup(db, user, [record.id])


class TestReadinessIsShownAsMarked:
    """The Jinja record page shows readiness read-only (task-287, ADR-174's
    2026-10-05 addendum point 7): per channel, whether a person marked it ready,
    who and when, and the server's warning; and machine ready. Marking happens
    in the React client, so there is no form for it here.

    It replaces a 2026-09-17 test that pinned "no readiness verdict at all",
    written when readiness was derived from filled fields. ADR-174 point 1 made
    it a person's assertion, so the old test's real point survives as the
    first case: filled fields still make nothing "ready".
    """

    def _admin(self, db):
        from fastapi.testclient import TestClient

        from main import app

        user = UserDB(email=f"{PREFIX}-{uuid.uuid4().hex[:8]}@example.invalid", is_active=True)
        db.add(user); db.commit(); db.refresh(user)
        role = db.query(RoleDB).filter(RoleDB.key == ADMIN).first()
        db.add(RoleAssignmentDB(user_id=user.id, role_id=role.id,
                                brand_id=auth.ensure_default_brand(db).id))
        db.commit()
        token = auth.create_session(db, user)
        client = TestClient(app, follow_redirects=False, raise_server_exceptions=False)
        client.cookies.set(auth.SESSION_COOKIE, token)
        return client, token, user

    def _cleanup(self, db, user, record_ids=()):
        from app.content.db_models import ContentChannelReadinessDB, ContentRecordDB

        if record_ids:
            db.query(ContentChannelReadinessDB).filter(
                ContentChannelReadinessDB.content_id.in_(record_ids)).delete(synchronize_session=False)
            db.query(ContentRecordDB).filter(
                ContentRecordDB.id.in_(record_ids)).delete(synchronize_session=False)
        db.query(SessionDB).filter(SessionDB.user_id == user.id).delete()
        db.query(RoleAssignmentDB).filter(RoleAssignmentDB.user_id == user.id).delete()
        db.query(AuditEventDB).filter(AuditEventDB.actor_id == user.id).delete(
            synchronize_session=False)
        db.query(UserDB).filter(UserDB.id == user.id).delete()
        db.commit()

    def _section(self, page):
        """The readiness block, so an assertion cannot pass on text elsewhere."""
        text = page.text
        start = text.index('id="readiness"')
        return text[start:text.index("</section>", start)]

    def test_filled_fields_make_nothing_ready(self, db, monkeypatch):
        """Every push field written, nothing marked: not ready (ADR-174 point 1)."""
        monkeypatch.setenv("SYSTEM_MAIL_PROVIDER", "mock")
        from app.content.service import create_content

        client, token, user = self._admin(db)
        record = create_content(
            db, title=_name("complete"), brand_id=auth.ensure_default_brand(db).id,
            content={"headline_medium": "Full", "push_title": "Full", "push_body": "Everything filled."})
        try:
            block = self._section(client.get(f"/ui/content/{record.id}"))
            assert "Push" in block and "Email" in block
            assert block.count("Not marked ready") == 2
            assert "Marked ready by" not in block
            assert "Machine ready: no" in block, "a new record starts not machine ready"
        finally:
            self._cleanup(db, user, [record.id])

    def test_a_mark_shows_who_when_and_the_servers_warning(self, db, monkeypatch):
        monkeypatch.setenv("SYSTEM_MAIL_PROVIDER", "mock")
        from app.content.service import create_content, mark_ready, set_machine_ready

        client, token, user = self._admin(db)
        brand = auth.ensure_default_brand(db).id
        record = create_content(db, title=_name("marked"), brand_id=brand,
                                content={"headline_medium": "Only email copy"})
        try:
            mark_ready(db, record.id, "push", marked_by="ana@example.invalid", brand_id=brand)
            set_machine_ready(db, record.id, True, brand_id=brand)
            block = self._section(client.get(f"/ui/content/{record.id}"))
            assert "Marked ready by ana@example.invalid" in block
            assert "Marked ready for Push, but Notification title and Notification text are empty" in block
            assert block.count("Not marked ready") == 1, "email is not marked"
            assert "Machine ready: yes" in block
        finally:
            self._cleanup(db, user, [record.id])

    def test_a_mark_on_a_channel_switched_off_since_is_still_shown(self, db, monkeypatch):
        """A mark is shown wherever it exists; hiding it would hide a fact."""
        monkeypatch.setenv("SYSTEM_MAIL_PROVIDER", "mock")
        from app.content.service import create_content, mark_ready

        client, token, user = self._admin(db)
        brand = auth.ensure_default_brand(db).id
        record = create_content(db, title=_name("offchannel"), brand_id=brand, content={})
        mark_ready(db, record.id, "push", marked_by="ana@example.invalid", brand_id=brand)
        set_channel_available(db, "push", False)
        try:
            block = self._section(client.get(f"/ui/content/{record.id}"))
            assert "Push" in block and "Marked ready by ana@example.invalid" in block
        finally:
            set_channel_available(db, "push", True)
            self._cleanup(db, user, [record.id])

    def test_nothing_on_the_page_changes_readiness(self, db, monkeypatch):
        monkeypatch.setenv("SYSTEM_MAIL_PROVIDER", "mock")
        from app.content.service import create_content

        client, token, user = self._admin(db)
        record = create_content(db, title=_name("readonly"), brand_id=auth.ensure_default_brand(db).id,
                                content={})
        try:
            page = client.get(f"/ui/content/{record.id}")
            block = self._section(page)
            assert "<form" not in block and "<input" not in block and "<button" not in block
            assert "manager client" in block, "it says where readiness is marked"
            assert "No readiness verdict" not in page.text
        finally:
            self._cleanup(db, user, [record.id])


class TestAPushSendGoesOutAsAPush:
    """Step 5. Until this, `delivery_executions.channel` defaulted to 'email'
    for every send ever made, and `delivery/service.py` carried a comment
    saying so: channel and purpose "fall to their column defaults … When a
    variant carries a channel (ADR-160 …)". It does now.

    The test that matters most is the one asserting a recipient with no device
    token is **excluded rather than emailed**. Three separate things had to be
    channel-aware for that to come out right, and all three defaulted to email.
    """

    def _push_campaign(self, db, brand):
        from app.content.service import create_content, create_content_version

        record = create_content(
            db, title=_name("alert"), brand_id=brand.id,
            content={"push_title": "Fresh snow", "push_body": "2m base at Arosa."})
        create_content_version(
            db, content_record_id=record.id, created_by="test",
            brand_id=brand.id)
        campaign = create_campaign(
            db, name=_name("campaign"), brand_id=brand.id, channel="email")
        variant = create_variant_for_campaign(
            db, campaign_id=campaign.id, name=_name("push"), channel="push", brand_id=brand.id)
        create_module_for_variant(
            db, variant_id=variant.id, module_type="notification",
            content_record_id=record.id, brand_id=brand_of_variant(db, variant.id))
        return campaign, variant

    def _recipients(self, db, brand, with_push_token: bool):
        from app.recipients.consent import record_consent
        from app.recipients.db_models import AddressabilityDB, RecipientDB

        recipient = RecipientDB(external_id=_name("r"), status="active")
        db.add(recipient); db.commit(); db.refresh(recipient)
        if with_push_token:
            db.add(AddressabilityDB(
                recipient_id=recipient.id, channel="push",
                value={"token": f"apns-{uuid.uuid4().hex[:8]}", "platform": "apns"}))
        else:
            db.add(AddressabilityDB(
                recipient_id=recipient.id, channel="email",
                value={"email": f"{_name('a')}@example.invalid"}))
        db.commit()
        record_consent(db, recipient.id, "opted_in", brand.id, channel="push", source="test", purpose="marketing")
        record_consent(db, recipient.id, "opted_in", brand.id, channel="email", source="test", purpose="marketing")
        return recipient

    def _plan(self, db, brand, variant, recipients):
        from app.audience.service import add_member, create_group
        from app.delivery.service import prepare_send_from_audience
        from app.snapshots.service import create_snapshot_for_variant

        group = create_group(db, name=_name("group"), brand_id=brand.id)
        for recipient in recipients:
            add_member(db, group.id, recipient.id, brand_id=group.brand_id)
        snapshot = create_snapshot_for_variant(
                db, variant_id=variant.id, brand_id=brand_of_variant(db, variant.id))
        return prepare_send_from_audience(
            db, snapshot_id=snapshot.id, name=_name("send"),
            audience_group_id=group.id, provider="mock",
            brand_id=group.brand_id)

    def test_executions_carry_the_variants_channel_not_the_default(self, db):
        from app.delivery.db_models import DeliveryExecutionDB

        brand = auth.ensure_default_brand(db)
        _campaign, variant = self._push_campaign(db, brand)
        recipient = self._recipients(db, brand, with_push_token=True)
        send = self._plan(db, brand, variant, [recipient])

        channels = {
            e.channel for e in db.query(DeliveryExecutionDB).filter(
                DeliveryExecutionDB.send_instance_id == send.id).all()
        }
        assert channels == {"push"}, (
            f"executions were planned as {channels} — the column defaulted to "
            "email for every send ever made, and an inbound bounce weeks later "
            "has only this row to say which channel it was about"
        )

    def test_a_recipient_added_by_re_resolution_is_planned_as_a_push_too(self, db):
        """Found 2026-10-02 while working task-42. Every send re-resolves its
        audience just before it fires (ADR-176 point 4) and adds an execution
        for each newly-matching recipient. That resolution asked the right
        channel; the execution it added took the column defaults — channel
        'email', purpose 'marketing' — so a push send's late joiner was planned
        as an email."""
        from app.audience.service import add_member
        from app.delivery.db_models import DeliveryExecutionDB, SendInstanceDB
        from app.delivery.service import reconcile_executions_to_audience

        brand = auth.ensure_default_brand(db)
        _campaign, variant = self._push_campaign(db, brand)
        first = self._recipients(db, brand, with_push_token=True)
        send = self._plan(db, brand, variant, [first])
        late = self._recipients(db, brand, with_push_token=True)
        add_member(db, send.audience_group_id, late.id, brand_id=brand.id)

        reconcile_executions_to_audience(db, db.get(SendInstanceDB, send.id))

        added = db.query(DeliveryExecutionDB).filter(
            DeliveryExecutionDB.send_instance_id == send.id,
            DeliveryExecutionDB.recipient_id == late.id,
        ).one()
        assert (added.channel, added.purpose) == ("push", "marketing"), (
            f"the late joiner was planned as {added.channel!r}/{added.purpose!r}"
        )

    def test_a_push_goes_to_the_device_token_with_its_fields(self, db):
        from app.delivery.service import send_send_instance

        brand = auth.ensure_default_brand(db)
        _campaign, variant = self._push_campaign(db, brand)
        recipient = self._recipients(db, brand, with_push_token=True)
        send = self._plan(db, brand, variant, [recipient])

        captured = {}
        from app.delivery.providers import mock as mock_module

        original = mock_module.MockProvider.send

        def capture(self, address, artifact):
            captured["address"] = address
            captured["artifact"] = artifact
            return original(self, address, artifact)

        mock_module.MockProvider.send = capture
        try:
            send_send_instance(db, send.id, brand_id=send.brand_id)
        finally:
            mock_module.MockProvider.send = original

        assert captured["address"]["token"].startswith("apns-"), (
            f"the provider was handed {captured['address']!r} — an email "
            "address was resolved for a push send, which is what the "
            "addressability stage did for every channel before this"
        )
        assert captured["artifact"].body is None
        assert captured["artifact"].fields["push_title"] == "Fresh snow"

    def test_a_recipient_with_no_device_token_is_excluded_not_emailed(self, db):
        """**The one to keep.** Three things defaulted to email — the audience
        consent floor, the addressability stage, and the address's JSON key —
        and each one alone would have produced a "successful" push delivered to
        somebody's inbox."""
        from app.delivery.db_models import DeliveryExecutionDB
        from app.delivery.service import send_send_instance

        brand = auth.ensure_default_brand(db)
        _campaign, variant = self._push_campaign(db, brand)
        reachable = self._recipients(db, brand, with_push_token=True)
        unreachable = self._recipients(db, brand, with_push_token=False)
        send = self._plan(db, brand, variant, [reachable, unreachable])
        send_send_instance(db, send.id, brand_id=send.brand_id)
        db.expire_all()

        rows = {
            e.recipient_id: e for e in db.query(DeliveryExecutionDB).filter(
                DeliveryExecutionDB.send_instance_id == send.id).all()
        }
        assert rows[reachable.id].status == "sent"
        assert rows[unreachable.id].status == "excluded", (
            "a recipient with only an email address was sent a push — the "
            "addressability stage resolved their email and called it a push "
            "address, which the exclusion reason would then have denied"
        )
        assert "push" in rows[unreachable.id].exclusion_reason

    def test_the_audience_is_gated_on_the_sends_own_channel(self, db):
        """A push send planned against email consent asks the wrong question
        twice: it admits people who accepted email and never accepted
        notifications, and refuses the reverse. Before this it made a push send
        unplannable — the planner reported "0 consenting recipients"."""
        from app.recipients.consent import record_consent
        from app.recipients.db_models import AddressabilityDB, RecipientDB

        brand = auth.ensure_default_brand(db)
        _campaign, variant = self._push_campaign(db, brand)

        # Consented to push, never to email — invisible to an email-gated plan.
        recipient = RecipientDB(external_id=_name("pushonly"), status="active")
        db.add(recipient); db.commit(); db.refresh(recipient)
        db.add(AddressabilityDB(
            recipient_id=recipient.id, channel="push",
            value={"token": f"apns-{uuid.uuid4().hex[:8]}", "platform": "apns"}))
        db.commit()
        record_consent(db, recipient.id, "opted_in", brand.id, channel="push", source="test", purpose="marketing")

        send = self._plan(db, brand, variant, [recipient])
        assert send.id is not None, (
            "a recipient who consented to push was not found by a push send's "
            "audience, because the consent floor asked about email"
        )

    def test_an_email_provider_refuses_a_push_channel(self, db):
        """ADR-101: capabilities are explicit. Handing a notification to Resend
        would fail at the vendor with a message about a malformed request,
        which is a poor way to learn about a configuration mistake."""
        from app.delivery.providers.factory import get_provider

        assert get_provider("resend", channel="email") is not None
        with pytest.raises(ValueError, match="cannot deliver on the 'push' channel"):
            get_provider("resend", channel="push")
        # The mock carries everything, or push would be untestable without an
        # APNs certificate — which nobody has on a laptop.
        assert get_provider("mock", channel="push") is not None


class TestADeviceContactCanBeSyncedIn:
    """[[ADR-167]], accepted 2026-09-18: a push audience arrives as ordinary
    contacts minted by the source system, so the sync path has to admit a
    contact whose only contact point is a device token. It could not.

    Three things were email-shaped and one of them was a compliance defect
    rather than an inconvenience — `create_recipient` recorded its consent
    event with no channel, so a synced contact was granted EMAIL consent
    whatever it had actually agreed to. Invisible while email was the only
    channel, because the default was always right.
    """

    @staticmethod
    @pytest.fixture(scope="class", autouse=True)
    def _api(request):
        """A machine principal, because /recipients/ is the machine plane now.

        The grants are exactly what a real CRM connector would hold, and the
        pair is the point: `recipients.manage` creates the contact,
        `recipients.consent` asserts what it agreed to. ADR-150 point 5 keeps
        them separate so an importer cannot assert consent on its own, and the
        create route enforces that against the payload rather than the URL.
        """
        from app.auth.permissions import (
            RECIPIENTS_CONSENT, RECIPIENTS_MANAGE, VIEW,
        )
        from tests.machine import machine

        with machine([VIEW, RECIPIENTS_MANAGE, RECIPIENTS_CONSENT]) as headers:
            request.cls._api_headers = headers
            yield
            request.cls._api_headers = None

    def _client(self):
        from fastapi.testclient import TestClient

        from main import app

        client = TestClient(
            app, follow_redirects=False, raise_server_exceptions=False,
        )
        client.headers.update(self._api_headers or {})
        return client

    def test_a_device_contact_is_created_with_a_push_address(self, db):
        from app.recipients.db_models import AddressabilityDB, RecipientDB

        brand = auth.ensure_default_brand(db)
        external_id = _name("device")
        token = f"apns-{uuid.uuid4().hex[:10]}"

        response = self._client().post("/recipients/", json={
            "brand_id": brand.id, "external_id": external_id,
            "address": token, "channel": "push", "consent_status": "opted_in",
        })
        assert response.status_code == 200, response.text

        recipient = db.query(RecipientDB).filter(
            RecipientDB.external_id == external_id).first()
        assert recipient is not None, (
            "a contact with a device token and no inbox could not be created — "
            "`email` was a required positional on the only production path"
        )
        rows = db.query(AddressabilityDB).filter(
            AddressabilityDB.recipient_id == recipient.id).all()
        assert [r.channel for r in rows] == ["push"]
        assert rows[0].value == {"token": token}, (
            f"the address row holds {rows[0].value} — a push address is "
            '{"token": ...}, and writing {"email": ...} would make the '
            "recipient unaddressable on the only channel they have"
        )

    def test_a_device_contact_is_not_granted_email_consent(self, db):
        """**The one that matters.** A grant nobody gave is a compliance
        defect, not a shortcut — and it would have been written on every
        device contact ever synced."""
        from app.recipients.consent import latest_consent_status
        from app.recipients.db_models import RecipientDB

        brand = auth.ensure_default_brand(db)
        external_id = _name("device")
        self._client().post("/recipients/", json={
            "brand_id": brand.id, "external_id": external_id,
            "address": f"apns-{uuid.uuid4().hex[:10]}", "channel": "push",
            "consent_status": "opted_in",
        })
        recipient = db.query(RecipientDB).filter(
            RecipientDB.external_id == external_id).first()

        assert latest_consent_status(
            db, recipient.id, brand.id, channel="push", purpose="marketing") == "opted_in"
        assert latest_consent_status(
            db, recipient.id, brand.id, channel="email", purpose="marketing") is None, (
            "a contact that agreed to notifications was recorded as having "
            "granted email consent — the consent event was written with no "
            "channel, so it landed on the default"
        )

    def test_an_email_contact_still_syncs_unchanged(self, db):
        """Without this, the tests above could pass by breaking the path that
        every existing recipient came through."""
        from app.recipients.consent import latest_consent_status
        from app.recipients.db_models import AddressabilityDB, RecipientDB

        brand = auth.ensure_default_brand(db)
        external_id = _name("person")
        address = f"{_name('a')}@example.invalid"
        response = self._client().post("/recipients/", json={
            "brand_id": brand.id, "external_id": external_id,
            "address": address, "consent_status": "opted_in",
        })
        assert response.status_code == 200, response.text

        recipient = db.query(RecipientDB).filter(
            RecipientDB.external_id == external_id).first()
        row = db.query(AddressabilityDB).filter(
            AddressabilityDB.recipient_id == recipient.id).first()
        assert row.channel == "email" and row.value == {"email": address}, (
            "the channel default stopped being email, which every existing "
            "caller relies on"
        )
        assert latest_consent_status(db, recipient.id, brand.id, purpose="marketing") == "opted_in"

    def test_a_person_with_an_inbox_and_a_device_is_two_calls_one_recipient(self, db):
        """The design call this records: one address per call, upserted on
        external_id. A list would be more general and would need rules for
        partial failure that nothing is asking for."""
        from app.recipients.consent import latest_consent_status
        from app.recipients.db_models import AddressabilityDB, RecipientDB

        brand = auth.ensure_default_brand(db)
        external_id = _name("both")
        client = self._client()
        client.post("/recipients/", json={
            "brand_id": brand.id, "external_id": external_id,
            "address": f"{_name('a')}@example.invalid", "consent_status": "opted_in"})
        client.post("/recipients/", json={
            "brand_id": brand.id, "external_id": external_id,
            "address": f"apns-{uuid.uuid4().hex[:10]}", "channel": "push",
            "consent_status": "opted_in"})

        matches = db.query(RecipientDB).filter(
            RecipientDB.external_id == external_id).all()
        assert len(matches) == 1, "the second call created a second recipient"
        channels = sorted(r.channel for r in db.query(AddressabilityDB).filter(
            AddressabilityDB.recipient_id == matches[0].id).all())
        assert channels == ["email", "push"]
        assert latest_consent_status(db, matches[0].id, brand.id, channel="email", purpose="marketing") == "opted_in"
        assert latest_consent_status(db, matches[0].id, brand.id, channel="push", purpose="marketing") == "opted_in"


class TestTheRecipientPageShowsEveryChannelsConsent:
    """Asked for by the user 2026-09-18, and the mirror of the sync-path fix:
    writes went per-channel with ADR-163's addendum, reads did not. The page
    showed one badge — the (email, marketing) cell — presented as though it
    were the whole answer.

    The test worth reading is `test_a_channel_never_asked_about_is_not_shown_as
    _opted_out`. Consent is fail-closed on absence, so "never asked" and
    "refused" behave identically at the send gate — which is exactly why an
    operator has to be able to tell them apart, since only one of them is
    fixable by asking.
    """

    def _admin_client(self, db):
        from fastapi.testclient import TestClient

        from main import app

        user = UserDB(email=f"{PREFIX}-{uuid.uuid4().hex[:8]}@example.invalid", is_active=True)
        db.add(user); db.commit(); db.refresh(user)
        role = db.query(RoleDB).filter(RoleDB.key == ADMIN).first()
        db.add(RoleAssignmentDB(user_id=user.id, role_id=role.id,
                                brand_id=auth.ensure_default_brand(db).id))
        db.commit()
        token = auth.create_session(db, user)
        client = TestClient(app, follow_redirects=False, raise_server_exceptions=False)
        client.cookies.set(auth.SESSION_COOKIE, token)
        return client, user

    def _cleanup(self, db, user, recipient=None):
        from app.recipients.db_models import AddressabilityDB, ConsentEventDB, RecipientDB

        if recipient is not None:
            db.query(ConsentEventDB).filter(
                ConsentEventDB.recipient_id == recipient.id).delete(synchronize_session=False)
            db.query(AddressabilityDB).filter(
                AddressabilityDB.recipient_id == recipient.id).delete(synchronize_session=False)
            db.query(RecipientDB).filter(RecipientDB.id == recipient.id).delete()
        db.query(SessionDB).filter(SessionDB.user_id == user.id).delete()
        db.query(RoleAssignmentDB).filter(RoleAssignmentDB.user_id == user.id).delete()
        db.query(AuditEventDB).filter(AuditEventDB.actor_id == user.id).delete(
            synchronize_session=False)
        db.query(UserDB).filter(UserDB.id == user.id).delete()
        db.commit()

    def _recipient(self, db):
        from app.recipients.db_models import RecipientDB

        recipient = RecipientDB(external_id=_name("r"), status="active")
        db.add(recipient); db.commit(); db.refresh(recipient)
        return recipient

    def test_each_channels_consent_is_shown_separately(self, db, monkeypatch):
        monkeypatch.setenv("SYSTEM_MAIL_PROVIDER", "mock")
        from app.recipients.consent import record_consent

        brand = auth.ensure_default_brand(db)
        recipient = self._recipient(db)
        record_consent(db, recipient.id, "opted_in", brand.id, channel="email", source="crm", purpose="marketing")
        record_consent(db, recipient.id, "opted_out", brand.id, channel="push", source="form", purpose="marketing")
        client, user = self._admin_client(db)
        try:
            page = client.get(f"/ui/recipients/{recipient.id}")
            assert page.status_code == 200
            rows = page.text.split("<tbody>")[1].split("</tbody>")[0]
            assert "email" in rows and "push" in rows
            assert "opted-in" in rows and "opted-out" in rows, (
                "one badge cannot express a recipient who accepted email and "
                "refused push, which is the ordinary case once a second "
                "channel exists"
            )
        finally:
            self._cleanup(db, user, recipient)

    def test_a_channel_never_asked_about_is_not_shown_as_opted_out(
        self, db, monkeypatch
    ):
        """Both are non-consenting at the gate. Only one of them is a question
        nobody has put to the person yet, and conflating them would tell an
        operator a refusal happened that never did."""
        monkeypatch.setenv("SYSTEM_MAIL_PROVIDER", "mock")
        from app.recipients.consent import record_consent

        brand = auth.ensure_default_brand(db)
        recipient = self._recipient(db)
        record_consent(db, recipient.id, "opted_in", brand.id, channel="email", source="crm", purpose="marketing")
        client, user = self._admin_client(db)
        try:
            page = client.get(f"/ui/recipients/{recipient.id}")
            assert "never asked" in page.text, (
                "a channel with no consent event was not distinguished from a "
                "refusal — the absence of a decision is not a decision"
            )
        finally:
            self._cleanup(db, user, recipient)

    def test_the_append_only_history_is_visible(self, db, monkeypatch):
        """"Opted out" does not say whether they refused at signup or
        complained after a send. The log does, and it is the record — a status
        is only ever its newest row."""
        monkeypatch.setenv("SYSTEM_MAIL_PROVIDER", "mock")
        from app.recipients.consent import record_consent

        brand = auth.ensure_default_brand(db)
        recipient = self._recipient(db)
        record_consent(db, recipient.id, "opted_in", brand.id,
                       channel="email", source="form", note="signup form", purpose="marketing")
        record_consent(db, recipient.id, "opted_out", brand.id,
                       channel="email", source="provider", note="complaint reported", purpose="marketing")
        client, user = self._admin_client(db)
        try:
            page = client.get(f"/ui/recipients/{recipient.id}")
            assert "complaint reported" in page.text and "signup form" in page.text, (
                "the earlier event vanished — showing only the latest turns an "
                "append-only record into a mutable field"
            )
        finally:
            self._cleanup(db, user, recipient)

    def test_the_grid_is_scoped_to_the_working_brand(self, db, monkeypatch):
        """Consent is to a sender (ADR-163 addendum). A grant to brand B must
        not read as a grant on brand A's page."""
        monkeypatch.setenv("SYSTEM_MAIL_PROVIDER", "mock")
        from app.recipients.consent import consent_grid, record_consent

        from app.auth.db_models import BrandDB

        brand = auth.ensure_default_brand(db)
        other = BrandDB(key=_name("brand"), name="Other sender")
        db.add(other); db.commit(); db.refresh(other)
        recipient = self._recipient(db)
        record_consent(db, recipient.id, "opted_in", other.id, channel="email", source="crm", purpose="marketing")
        try:
            grid = consent_grid(db, recipient.id, brand.id, ["email", "push"])
            assert all(cell["status"] is None for cell in grid), (
                "a grant given to another brand showed up on this brand's grid"
            )
            assert any(c["consenting"] for c in consent_grid(
                db, recipient.id, other.id, ["email"]))
        finally:
            from app.recipients.db_models import ConsentEventDB, RecipientDB

            db.query(ConsentEventDB).filter(
                ConsentEventDB.recipient_id == recipient.id).delete(synchronize_session=False)
            db.query(RecipientDB).filter(RecipientDB.id == recipient.id).delete()
            db.query(BrandDB).filter(BrandDB.id == other.id).delete()
            db.commit()


class TestTheApiProjectsEveryChannel:
    """The last email-shaped surface. `to_recipient` returned a flat `email`
    and a `consent_status` that was the (email, marketing) cell called "the"
    consent status — accurate while email was the only channel, and a lie the
    moment push existed: a contact who accepted notifications and was never
    asked about email projected as `pending`.
    """

    def _recipient_with(self, db, brand, channels: dict):
        """A recipient holding one address and one consent grant per channel."""
        from app.recipients.consent import record_consent
        from app.recipients.db_models import AddressabilityDB, RecipientDB

        recipient = RecipientDB(external_id=_name("r"), status="active")
        db.add(recipient); db.commit(); db.refresh(recipient)
        for channel, (value, status) in channels.items():
            key = "email" if channel == "email" else "token"
            db.add(AddressabilityDB(
                recipient_id=recipient.id, channel=channel,
                value={key: value}, status="active"))
            db.commit()
            record_consent(db, recipient.id, status, brand.id,
                           channel=channel, source="test", purpose="marketing")
        return recipient

    def _cleanup(self, db, recipient):
        from app.recipients.db_models import AddressabilityDB, ConsentEventDB, RecipientDB

        db.query(ConsentEventDB).filter(
            ConsentEventDB.recipient_id == recipient.id).delete(synchronize_session=False)
        db.query(AddressabilityDB).filter(
            AddressabilityDB.recipient_id == recipient.id).delete(synchronize_session=False)
        db.query(RecipientDB).filter(RecipientDB.id == recipient.id).delete()
        db.commit()

    def test_a_push_only_contact_projects_its_token_and_its_grant(self, db):
        from app.recipients.service import to_recipient

        brand = auth.ensure_default_brand(db)
        recipient = self._recipient_with(
            db, brand, {"push": ("apns-abc123", "opted_in")})
        try:
            projected = to_recipient(db, recipient, brand.id)

            assert projected.email == "", "a push-only contact has no inbox"
            assert [(a.channel, a.value) for a in projected.addresses] == [
                ("push", "apns-abc123")], (
                "the contact's only address did not project — the projection "
                "resolved the email channel and nothing else"
            )
            push = [c for c in projected.consent if c.channel == "push"]
            assert push and push[0].consenting is True, (
                "a contact who accepted notifications projected as having no "
                "consent at all"
            )
        finally:
            self._cleanup(db, recipient)

    def test_the_flat_field_is_named_for_the_cell_it_actually_is(self, db):
        """It is still exposed, because the email cell is what one channel's
        callers want — but under a name that says so. A push-only contact is
        `pending` on email, which is true of the cell and was a lie about the
        person while the field was called `consent_status`."""
        from app.recipients.service import to_recipient

        brand = auth.ensure_default_brand(db)
        recipient = self._recipient_with(
            db, brand, {"push": ("apns-xyz", "opted_in")})
        try:
            projected = to_recipient(db, recipient, brand.id)
            assert not hasattr(projected, "consent_status"), (
                "the misleading name is still on the model"
            )
            assert projected.email_consent_status.value == "pending"
            assert any(c.channel == "push" and c.consenting for c in projected.consent)
        finally:
            self._cleanup(db, recipient)

    def test_projecting_many_recipients_does_not_issue_queries_per_record(self, db):
        """`to_recipients` exists for this. Adding two per-channel lookups
        naively would have made a list page issue 4N queries."""
        from sqlalchemy import event

        from app.recipients.service import to_recipients

        brand = auth.ensure_default_brand(db)
        made = [
            self._recipient_with(db, brand, {"email": (f"{_name('a')}@x.invalid", "opted_in")})
            for _ in range(6)
        ]
        counter = {"n": 0}

        def count(conn, cursor, statement, params, context, executemany):
            counter["n"] += 1

        def queries_for(records):
            # **Warm first, then measure.** `db.commit()` in the fixture
            # expires every ORM object, so the first pass re-SELECTs each
            # record as its attributes are touched — one query per record, from
            # the test's own setup rather than from the code under test.
            # Counting that pass makes this look like the N+1 it is checking
            # for, which is how the first version of this test failed.
            to_recipients(db, records, brand.id)
            counter["n"] = 0
            event.listen(db.get_bind(), "before_cursor_execute", count)
            try:
                assert len(to_recipients(db, records, brand.id)) == len(records)
                return counter["n"]
            finally:
                event.remove(db.get_bind(), "before_cursor_execute", count)

        try:
            # **The property, not a magic number.** How many queries it takes
            # is an implementation detail that will move; that it does not grow
            # with the size of the set is the promise `to_recipients` makes.
            two = queries_for(made[:2])
            six = queries_for(made)
            assert two == six, (
                f"projecting 2 recipients cost {two} queries and 6 cost {six} — "
                "a per-channel reader is being called per record, which is the "
                "N+1 `to_recipients` exists to prevent"
            )
        finally:
            for recipient in made:
                self._cleanup(db, recipient)

    def test_the_recipients_list_renders_a_badge_per_channel(self, db, monkeypatch):
        """Jinja renders an undefined as empty, so a template still reading the
        removed `consent_status` would show a blank badge and fail no test.
        This is that test."""
        monkeypatch.setenv("SYSTEM_MAIL_PROVIDER", "mock")
        from fastapi.testclient import TestClient

        from main import app

        brand = auth.ensure_default_brand(db)
        recipient = self._recipient_with(
            db, brand, {"email": (f"{_name('a')}@x.invalid", "opted_in"),
                        "push": ("apns-list", "opted_out")})
        user = UserDB(email=f"{PREFIX}-{uuid.uuid4().hex[:8]}@example.invalid", is_active=True)
        db.add(user); db.commit(); db.refresh(user)
        role = db.query(RoleDB).filter(RoleDB.key == ADMIN).first()
        db.add(RoleAssignmentDB(user_id=user.id, role_id=role.id, brand_id=brand.id))
        db.commit()
        token = auth.create_session(db, user)
        client = TestClient(app, follow_redirects=False, raise_server_exceptions=False)
        client.cookies.set(auth.SESSION_COOKIE, token)
        try:
            page = client.get("/ui/recipients")
            assert page.status_code == 200
            assert 'bg-success">email' in page.text, "the email grant did not render"
            assert 'bg-danger">push' in page.text, "the push refusal did not render"
        finally:
            db.query(SessionDB).filter(SessionDB.user_id == user.id).delete()
            db.query(RoleAssignmentDB).filter(RoleAssignmentDB.user_id == user.id).delete()
            db.query(AuditEventDB).filter(AuditEventDB.actor_id == user.id).delete(
                synchronize_session=False)
            db.query(UserDB).filter(UserDB.id == user.id).delete()
            db.commit()
            self._cleanup(db, recipient)


class TestTheSendFormOffersOnlyWhatTheChannelCanDo:
    """Reported by the user 2026-09-18: planning a push showed email options.

    The mock provider had carried every channel since step 5 — what was still
    email-shaped was the form in front of it. Four separate things, and only
    one of them would have produced an error a manager could act on.
    """

    def _page(self, db, campaign_id, monkeypatch):
        from fastapi.testclient import TestClient

        from main import app

        monkeypatch.setenv("SYSTEM_MAIL_PROVIDER", "mock")
        user = UserDB(email=f"{PREFIX}-{uuid.uuid4().hex[:8]}@example.invalid", is_active=True)
        db.add(user); db.commit(); db.refresh(user)
        role = db.query(RoleDB).filter(RoleDB.key == ADMIN).first()
        db.add(RoleAssignmentDB(user_id=user.id, role_id=role.id,
                                brand_id=auth.ensure_default_brand(db).id))
        db.commit()
        token = auth.create_session(db, user)
        client = TestClient(app, follow_redirects=False, raise_server_exceptions=False)
        client.cookies.set(auth.SESSION_COOKIE, token)
        page = client.get(f"/ui/campaigns/{campaign_id}")
        return page, user

    def _cleanup_user(self, db, user):
        db.query(SessionDB).filter(SessionDB.user_id == user.id).delete()
        db.query(RoleAssignmentDB).filter(RoleAssignmentDB.user_id == user.id).delete()
        db.query(AuditEventDB).filter(AuditEventDB.actor_id == user.id).delete(
            synchronize_session=False)
        db.query(UserDB).filter(UserDB.id == user.id).delete()
        db.commit()

    def test_a_real_provider_that_cannot_carry_the_channel_is_not_offered(self):
        """ADR-161 point 1 has adapters declare their channels; the picker
        reads the same declaration `get_provider` enforces. Offering resend for
        a push produced a refusal at trigger time, about a channel the manager
        was never asked to think about."""
        from app.delivery.providers.factory import providers_for_channel

        assert [p["name"] for p in providers_for_channel("email")] == ["mock", "resend"]
        assert [p["name"] for p in providers_for_channel("push")] == ["mock", "webpush"], (
            "resend was offered for a push send — it carries email, and the "
            "factory would refuse the plan the form had just accepted"
        )

    def test_the_mock_is_not_described_as_email(self):
        """"mock (no real email)" was accurate while email was the only
        channel and is wrong in front of a push."""
        from app.delivery.providers.factory import providers_for_channel

        label = providers_for_channel("push")[0]["label"]
        assert "email" not in label.lower(), f"the mock is labelled {label!r} on push"

    def test_the_audience_count_is_the_count_for_this_variants_channel(
        self, db, campaign, monkeypatch
    ):
        """**The one that would have misled rather than errored.** The count
        was resolved once per page with no channel, so a push variant's form
        advertised the email-consenting number — pick a group reading forty,
        reach three, and see the difference only as exclusions afterwards."""
        from app.audience.service import add_member, create_group
        from app.recipients.consent import record_consent
        from app.recipients.db_models import AddressabilityDB, ConsentEventDB, RecipientDB

        brand = auth.ensure_default_brand(db)
        group = create_group(db, name=_name("group"), brand_id=brand.id)
        # Two recipients who accepted email; only one of them accepted push.
        made = []
        for i in range(2):
            r = RecipientDB(external_id=_name("r"), status="active")
            db.add(r); db.commit(); db.refresh(r)
            db.add(AddressabilityDB(recipient_id=r.id, channel="email",
                                    value={"email": f"{_name('a')}@x.invalid"}))
            db.commit()
            record_consent(db, r.id, "opted_in", brand.id, channel="email", source="t", purpose="marketing")
            if i == 0:
                db.add(AddressabilityDB(recipient_id=r.id, channel="push",
                                        value={"token": f"apns-{uuid.uuid4().hex[:8]}"}))
                db.commit()
                record_consent(db, r.id, "opted_in", brand.id, channel="push", source="t", purpose="marketing")
            add_member(db, group.id, r.id, brand_id=group.brand_id)
            made.append(r)

        # The prepare-send form hangs off a SNAPSHOT, so both variants need
        # one or the audience picker never renders at all.
        from app.content.service import create_content, create_content_version
        from app.snapshots.db_models import SnapshotDB
        from app.snapshots.service import create_snapshot_for_variant

        record = create_content(db, title=_name("c"), brand_id=brand.id,
                                content={"push_title": "Hi", "push_body": "There"})
        create_content_version(
            db, content_record_id=record.id, created_by="t",
            brand_id=brand.id)
        push_variant = create_variant_for_campaign(
            db, campaign_id=campaign.id, name=_name("push"), channel="push", brand_id=campaign.brand_id)
        create_module_for_variant(db, variant_id=push_variant.id,
                                  module_type="notification", content_record_id=record.id, brand_id=brand_of_variant(db, push_variant.id))
        email_variant = db.query(VariantDB).filter(
            VariantDB.campaign_id == campaign.id, VariantDB.channel == "email").first()
        snapshots = [
            create_snapshot_for_variant(
                db, variant_id=email_variant.id, brand_id=brand_of_variant(db, email_variant.id)),
            create_snapshot_for_variant(
                db, variant_id=push_variant.id, brand_id=brand_of_variant(db, push_variant.id)),
        ]

        page, user = self._page(db, campaign.id, monkeypatch)
        try:
            assert page.status_code == 200
            assert f"{group.name} (2 on email)" in page.text, (
                "the email variant should see both consenting recipients"
            )
            assert f"{group.name} (1 on push)" in page.text, (
                "the push variant's form advertised the email count — consent "
                "is per channel, so the same group is a different audience"
            )
        finally:
            self._cleanup_user(db, user)
            db.query(SnapshotDB).filter(
                SnapshotDB.id.in_([s.id for s in snapshots])).delete(synchronize_session=False)
            db.commit()
            ids = [r.id for r in made]
            from app.audience.db_models import AudienceGroupDB, AudienceGroupMemberDB
            db.query(AudienceGroupMemberDB).filter(
                AudienceGroupMemberDB.group_id == group.id).delete(synchronize_session=False)
            db.query(AudienceGroupDB).filter(AudienceGroupDB.id == group.id).delete()
            db.query(ConsentEventDB).filter(
                ConsentEventDB.recipient_id.in_(ids)).delete(synchronize_session=False)
            db.query(AddressabilityDB).filter(
                AddressabilityDB.recipient_id.in_(ids)).delete(synchronize_session=False)
            db.query(RecipientDB).filter(RecipientDB.id.in_(ids)).delete(synchronize_session=False)
            db.commit()

    def test_the_optional_from_field_cannot_break_the_scheduling_control(self):
        """A regression, reported by the user 2026-09-18: on a push variant the
        "Schedule for…" date field stayed read-only, while email was fine.

        Rendering the From address conditionally left `.prepare-from` absent on
        push, so `from.disabled` threw — and an uncaught error aborts the whole
        `<script>` block, taking the scheduling handler below it with it. The
        symptom appeared in a control that shares no code with the cause.

        The suite runs no JavaScript, so this asserts the two properties that
        make the failure impossible rather than the behaviour: every optional
        element is null-guarded before use, and the handlers live in separate
        blocks so one throwing cannot silence the other.
        """
        from pathlib import Path

        from app.modules import registry

        source = (Path(registry.__file__).parent.parent / "templates"
                  / "campaign_detail.html").read_text()

        assert "if (!from) { return; }" in source, (
            "`.prepare-from` is dereferenced without a null check, and it is "
            "not rendered for a channel whose providers need no sender address"
        )
        assert "if (!when) { return; }" in source

        script_bodies = source.count("<script>")
        assert script_bodies >= 2, (
            "the prepare-send handlers share one <script> block again — an "
            "uncaught error in either then disables the other, which is how a "
            "missing optional field broke scheduling"
        )

    def test_a_push_snapshot_is_not_offered_an_open_html_link(
        self, db, campaign, monkeypatch
    ):
        """Its artifact lives in the row, so the link would reach a handler
        that correctly answers nothing."""
        from app.content.service import create_content, create_content_version
        from app.snapshots.db_models import SnapshotDB
        from app.snapshots.service import create_snapshot_for_variant

        brand = auth.ensure_default_brand(db)
        record = create_content(db, title=_name("c"), brand_id=brand.id,
                                content={"push_title": "Ready", "push_body": "Go."})
        create_content_version(
            db, content_record_id=record.id, created_by="t",
            brand_id=brand.id)
        variant = create_variant_for_campaign(
            db, campaign_id=campaign.id, name=_name("push"), channel="push", brand_id=campaign.brand_id)
        create_module_for_variant(db, variant_id=variant.id,
                                  module_type="notification", content_record_id=record.id, brand_id=brand_of_variant(db, variant.id))
        snapshot = create_snapshot_for_variant(
                db, variant_id=variant.id, brand_id=brand_of_variant(db, variant.id))
        page, user = self._page(db, campaign.id, monkeypatch)
        try:
            assert f"/snapshots/{snapshot.id}/html" not in page.text, (
                "a push snapshot was offered an Open HTML link"
            )
            assert "Ready" in page.text, "its payload should be shown instead"
        finally:
            self._cleanup_user(db, user)
            db.query(SnapshotDB).filter(SnapshotDB.id == snapshot.id).delete()
            db.commit()


class TestEnvelopeFieldsLiveInAModule:
    """ADR-162 point 1, built 2026-09-18: "The variant holds no channel fields
    at all. Subject and preheader become module fields, declared in a manifest."

    The design call the ADR does not make, and the one worth reading: a subject
    is not part of the document, so the renderer has to know it belongs on the
    envelope. That is **declared on the manifest variable**, not inferred from
    a module called `header` — a renderer special-casing one module's name is
    exactly the shape ADR-160 point 2 refuses for push.
    """

    def test_the_envelope_is_found_by_declaration_not_by_module_name(self):
        from app.modules.registry import envelope_module_type, get_manifest

        assert envelope_module_type("email") == "envelope"
        assert envelope_module_type("push") is None, (
            "push declares no envelope field — a notification's title is body, "
            "because the OS renders the whole thing"
        )
        subject = [v for v in get_manifest("email", "envelope").variables
                   if v.name == "subject"][0]
        assert subject.envelope is True

    def test_the_declaration_is_what_decides_not_a_hardcoded_name(self):
        """**The test that makes "declared" mean something.** Asserting that
        email resolves to `header` and push to None passes just as well against
        a hardcoded `"header" if channel == "email"`, which a mutation proved.
        Dropping a manifest that declares an envelope field onto a channel that
        had none has to change the answer, or the declaration is decoration.
        """
        import json

        from app.modules import registry

        planted = registry.MODULES_DIR / "push" / f"{PREFIX}_envelope.json"
        planted.write_text(json.dumps({
            "label": "Planted", "channel": "push", "cms": False,
            "has_template": False,
            "variables": [{"name": "push_subject"}],
        }))
        # **The definition too, because that is now what adding a field means**
        # (ADR-177). `envelope` moved to the definition file with the rest of
        # what a field *is*; a manifest naming a field nothing defines is
        # refused at discovery, so without this the planted module would simply
        # not be offered and this test would pass for the wrong reason — it
        # would prove that an undefined field is ignored, not that a declared
        # envelope changes the answer.
        original = registry.FIELDS_PATH.read_text()
        doc = json.loads(original)
        doc["fields"]["push_subject"] = {
            "concept": "push_subject", "channel": "push",
            "type": "text", "envelope": True,
        }
        registry.FIELDS_PATH.write_text(json.dumps(doc, indent=2) + "\n")
        registry.field_definitions.cache_clear()
        try:
            registry._registry_mtime = None
            assert registry.envelope_module_type("push") == f"{PREFIX}_envelope", (
                "a manifest declaring an envelope field was ignored — the "
                "lookup is keyed on a name somebody wrote in code, not on what "
                "the manifests say"
            )
        finally:
            planted.unlink(missing_ok=True)
            registry.FIELDS_PATH.write_text(original)
            registry.field_definitions.cache_clear()
            registry._registry_mtime = None
        assert registry.envelope_module_type("push") is None

    def test_creating_a_variant_writes_its_envelope_into_a_module(self, db, campaign):
        from app.rendering.service import envelope_fields_for_variant

        variant = create_variant_for_campaign(
            db, campaign_id=campaign.id, name=_name("v"), channel="email",
            envelope={"subject": "Snow report", "preheader": "Two metres at Arosa"}, brand_id=campaign.brand_id)

        module = db.query(ModuleInstanceDB).filter(
            ModuleInstanceDB.variant_id == variant.id,
            ModuleInstanceDB.module_type == "envelope").first()
        assert module is not None, "the envelope copy went nowhere"
        assert module.position == 0, "the envelope module must be first"
        assert module.module_data == {
            "subject": "Snow report", "preheader": "Two metres at Arosa"}
        assert envelope_fields_for_variant(db, variant.id, "email")["subject"] == "Snow report"

    def test_a_push_variant_gets_no_envelope_module(self, db, campaign):
        """Push declares no envelope field, so there is nothing to write and no
        empty module asserting that somebody wrote one."""
        variant = create_variant_for_campaign(
            db, campaign_id=campaign.id, name=_name("p"), channel="push",
            envelope={"subject": "ignored", "preheader": "ignored"}, brand_id=campaign.brand_id)
        assert db.query(ModuleInstanceDB).filter(
            ModuleInstanceDB.variant_id == variant.id).count() == 0

    def test_the_subject_reaches_the_rendered_artifact(self, db, campaign):
        from app.rendering.service import render_variant

        variant = create_variant_for_campaign(
            db, campaign_id=campaign.id, name=_name("v"), channel="email",
            envelope={"subject": "Snow report", "preheader": "Two metres"}, brand_id=campaign.brand_id)
        artifact = render_variant(db, variant.id, mode="preview")
        assert artifact.envelope["subject"] == "Snow report", (
            "the subject did not reach the envelope, so the send path would "
            "fall back to the send instance's name"
        )

    def test_the_preheader_is_emitted_once_not_twice(self, db, campaign):
        """It is rendered by the header module's own template now. The legacy
        injection in `render_variant_html` survives only for a variant with no
        envelope module, and emitting both would put the inbox preview text in
        the body twice."""
        from app.rendering.service import render_variant

        variant = create_variant_for_campaign(
            db, campaign_id=campaign.id, name=_name("v"), channel="email",
            envelope={"subject": "S", "preheader": "Two metres at Arosa"}, brand_id=campaign.brand_id)
        body = render_variant(db, variant.id, mode="preview").body
        assert body.count('class="preheader"') == 1, (
            f"the preheader span appears {body.count(chr(34) + 'preheader' + chr(34))} "
            "times — the module template and the legacy injection are both firing"
        )

    def test_clearing_the_subject_removes_the_module(self, db, campaign):
        """An empty envelope module would be a row asserting somebody wrote
        envelope copy, which is a different claim from never having written
        any — the same reason the migration skips variants with neither."""
        from app.campaigns.service import update_variant

        variant = create_variant_for_campaign(
            db, campaign_id=campaign.id, name=_name("v"), channel="email",
            envelope={"subject": "Temporary", "preheader": ""}, brand_id=campaign.brand_id)
        update_variant(
            db, variant.id, name="still here", envelope={"subject": "", "preheader": ""},
            brand_id=brand_of_variant(db, variant.id),
        )
        assert db.query(ModuleInstanceDB).filter(
            ModuleInstanceDB.variant_id == variant.id,
            ModuleInstanceDB.module_type == "envelope").count() == 0

    def test_the_envelope_module_is_not_offered_as_a_composable_module(self, db):
        """It is authored through the variant's own subject field. Offering it
        in the add-module picker would be a second way to create the same
        thing, and the duplicate would then be silently ignored by the envelope
        writer, which upserts by type."""
        from app.modules.registry import list_manifests

        offered = [m.name for m in list_manifests("email")
                   if not any(v.envelope for v in m.variables)]
        assert "envelope" not in offered
        assert "img_left" in offered, "the real modules must still be offered"


class TestAChannelWithoutAnEnvelopeIsNotAskedForOne:
    """Reported by the user 2026-09-18: a push variant still asked for a
    subject and preheader, and displayed "not set — send would fall back to
    the send-instance label" — a warning about a field that cannot exist, on a
    variant behaving correctly.

    Every surface now asks the manifests whether the channel HAS envelope copy
    (ADR-162 point 1) rather than testing against "email".
    """

    def _page(self, db, campaign_id, monkeypatch):
        from fastapi.testclient import TestClient

        from main import app

        monkeypatch.setenv("SYSTEM_MAIL_PROVIDER", "mock")
        user = UserDB(email=f"{PREFIX}-{uuid.uuid4().hex[:8]}@example.invalid", is_active=True)
        db.add(user); db.commit(); db.refresh(user)
        role = db.query(RoleDB).filter(RoleDB.key == ADMIN).first()
        db.add(RoleAssignmentDB(user_id=user.id, role_id=role.id,
                                brand_id=auth.ensure_default_brand(db).id))
        db.commit()
        token = auth.create_session(db, user)
        client = TestClient(app, follow_redirects=False, raise_server_exceptions=False)
        client.cookies.set(auth.SESSION_COOKIE, token)
        return client, token, user

    def _cleanup(self, db, user):
        db.query(SessionDB).filter(SessionDB.user_id == user.id).delete()
        db.query(RoleAssignmentDB).filter(RoleAssignmentDB.user_id == user.id).delete()
        db.query(AuditEventDB).filter(AuditEventDB.actor_id == user.id).delete(
            synchronize_session=False)
        db.query(UserDB).filter(UserDB.id == user.id).delete()
        db.commit()

    def test_a_push_variant_is_not_warned_about_a_subject_it_cannot_have(
        self, db, campaign, monkeypatch
    ):
        create_variant_for_campaign(
            db, campaign_id=campaign.id, name=_name("push"), channel="push", brand_id=campaign.brand_id)
        client, _token, user = self._page(db, campaign.id, monkeypatch)
        try:
            page = client.get(f"/ui/campaigns/{campaign.id}")
            assert page.status_code == 200
            # The email variant from the fixture has no subject either, so the
            # warning appears once — for the channel that can carry one.
            assert page.text.count("send would fall back to the send-instance label") == 1, (
                "the push variant was warned about a missing subject line; a "
                "push has none by construction, so there is nothing to set"
            )
            assert page.text.count("Suggest subject") == 1, (
                "the subject-suggestion button was offered on a push variant, "
                "where it would spend tokens producing copy with nowhere to go"
            )
        finally:
            self._cleanup(db, user)

    def test_the_suggestion_route_refuses_a_channel_with_no_envelope(
        self, db, campaign, monkeypatch
    ):
        """Hiding the button is not the control — and this one costs money."""
        variant = create_variant_for_campaign(
            db, campaign_id=campaign.id, name=_name("push"), channel="push", brand_id=campaign.brand_id)
        client, token, user = self._page(db, campaign.id, monkeypatch)
        try:
            response = client.post(
                f"/ui/campaigns/{campaign.id}/variants/{variant.id}/suggest-subject",
                data={"csrf_token": auth.csrf_token_for(token)})
            assert response.status_code == 303
            assert "error=" in response.headers["location"], (
                "a subject-suggestion run was started for a push variant"
            )
        finally:
            self._cleanup(db, user)

    def test_the_form_reads_the_envelope_channels_from_the_manifests(self, db, campaign, monkeypatch):
        """Not a hardcoded "email". A channel that declares an envelope field
        later must show the subject box without this template changing."""
        client, _token, user = self._page(db, campaign.id, monkeypatch)
        try:
            page = client.get(f"/ui/campaigns/{campaign.id}")
            assert 'data-envelope-channels=' in page.text
            assert '"email"' in page.text.split("data-envelope-channels=")[1][:40]
            assert "!== 'email'" not in page.text, (
                "the add-variant form still tests the channel against the "
                "literal 'email' rather than asking which channels declare an "
                "envelope"
            )
        finally:
            self._cleanup(db, user)


class TestNoSurfaceQuietlyRendersAPushAsAnEmail:
    """A sweep after the channel work, rather than waiting for the next report.

    `render_variant_html` assembles EMAIL modules. Handed a push variant it
    found no email manifest for `notification`, rendered every module as an
    HTML comment, and returned a 252-character empty document — with no error,
    because nothing failed. Three surfaces called it without knowing the
    channel, and the worst of them mailed that empty shell to a real address
    and reported success.
    """

    @staticmethod
    @pytest.fixture(scope="class", autouse=True)
    def _api(request):
        from app.auth.permissions import SENDS_PLAN, VIEW
        from tests.machine import machine

        with machine([VIEW, SENDS_PLAN]) as headers:
            request.cls._api_headers = headers
            yield
            request.cls._api_headers = None

    def _push_variant(self, db, campaign):
        from app.content.service import create_content

        record = create_content(
            db, title=_name("c"), brand_id=campaign.brand_id,
            content={"push_title": "Ready", "push_body": "Go."})
        variant = create_variant_for_campaign(
            db, campaign_id=campaign.id, name=_name("push"), channel="push", brand_id=campaign.brand_id)
        create_module_for_variant(
            db, variant_id=variant.id, module_type="notification",
            content_record_id=record.id, brand_id=brand_of_variant(db, variant.id))
        return variant

    def test_the_email_assembler_refuses_a_variant_of_another_channel(self, db, campaign):
        """**The root fix.** Returning an empty document for a push was worse
        than raising, because every caller read it as a successful render."""
        from app.rendering.service import render_variant_html

        variant = self._push_variant(db, campaign)
        with pytest.raises(ValueError, match="render_variant_html"):
            render_variant_html(db, variant.id, mode="preview")

    def test_an_email_variant_still_renders(self, db, campaign):
        """Without this, the test above could pass by refusing everything."""
        from app.rendering.service import render_variant_html

        variant = create_variant_for_campaign(
            db, campaign_id=campaign.id, name=_name("email"), channel="email", brand_id=campaign.brand_id)
        create_module_for_variant(db, variant_id=variant.id, module_type="cta",
                                  module_data={"label": "Book", "url": "https://x"}, brand_id=brand_of_variant(db, variant.id))
        assert "<" in render_variant_html(db, variant.id, mode="preview")

    def test_the_json_render_route_dispatches_by_channel(self, db, campaign):
        """It returned a 200 with an empty document. It also, briefly, returned
        a 500 — the route function is named `render_variant` too, so importing
        the service function under its own name made the endpoint call itself.
        The suite does not exercise this route; re-probing after the fix did."""
        from fastapi.testclient import TestClient

        from main import app

        variant = self._push_variant(db, campaign)
        # Reading the JSON API needs `view`, and `view` is NOT implied for a
        # machine the way it is for every role — an integration that only
        # writes engagement events cannot read this.
        _api_client = TestClient(app, raise_server_exceptions=False)
        _api_client.headers.update(self._api_headers or {})
        response = _api_client.get(f"/rendering/variants/{variant.id}")

        assert response.status_code == 200, response.text
        payload = response.json()
        assert payload["channel"] == "push"
        assert payload["role"] == "payload"
        assert payload["artifact_body"] == "", "a push has no document"
        assert payload["fields"]["push_title"] == "Ready", (
            "the route returned nothing useful for a push — it rendered the "
            "email path and got an empty shell"
        )

    def test_the_send_test_page_refuses_to_mail_a_push_variant(
        self, db, campaign, monkeypatch
    ):
        """**The one that reached a real address.** The page sends an email, so
        it renders through the email path on purpose — and now says so instead
        of mailing an empty document and reporting success."""
        monkeypatch.setenv("SYSTEM_MAIL_PROVIDER", "mock")
        from fastapi.testclient import TestClient

        from main import app

        variant = self._push_variant(db, campaign)
        user = UserDB(email=f"{PREFIX}-{uuid.uuid4().hex[:8]}@example.invalid", is_active=True)
        db.add(user); db.commit(); db.refresh(user)
        role = db.query(RoleDB).filter(RoleDB.key == ADMIN).first()
        db.add(RoleAssignmentDB(user_id=user.id, role_id=role.id,
                                brand_id=auth.ensure_default_brand(db).id))
        db.commit()
        token = auth.create_session(db, user)
        client = TestClient(app, follow_redirects=False, raise_server_exceptions=False)
        client.cookies.set(auth.SESSION_COOKIE, token)
        try:
            response = client.post("/ui/send-test", data={
                "to": "someone@example.invalid", "subject": "s", "provider": "mock",
                "variant_id": str(variant.id), "recipient_id": "",
                "csrf_token": auth.csrf_token_for(token)})
            assert response.status_code == 200
            assert "Could not render variant" in response.text, (
                "a push variant was rendered as an email and sent with no "
                "warning — the empty document raised nothing, so the fallback "
                "handler never fired"
            )
        finally:
            db.query(SessionDB).filter(SessionDB.user_id == user.id).delete()
            db.query(RoleAssignmentDB).filter(RoleAssignmentDB.user_id == user.id).delete()
            db.query(AuditEventDB).filter(AuditEventDB.actor_id == user.id).delete(
                synchronize_session=False)
            db.query(UserDB).filter(UserDB.id == user.id).delete()
            db.commit()

    def test_a_push_snapshot_says_why_it_has_no_html(self, db, campaign):
        """"Not found" was true of the HTML and misleading about the snapshot,
        which is present and complete — its artifact is a field payload."""
        from fastapi.testclient import TestClient

        from main import app
        from app.content.service import create_content_version
        from app.content.db_models import ContentRecordDB
        from app.snapshots.db_models import SnapshotDB
        from app.snapshots.service import create_snapshot_for_variant

        variant = self._push_variant(db, campaign)
        module = db.query(ModuleInstanceDB).filter(
            ModuleInstanceDB.variant_id == variant.id).first()
        create_content_version(db, content_record_id=module.content_record_id,
                               created_by="test", brand_id=campaign.brand_id)
        snapshot = create_snapshot_for_variant(
                db, variant_id=variant.id, brand_id=brand_of_variant(db, variant.id))
        try:
            _api_client = TestClient(app, raise_server_exceptions=False)
            _api_client.headers.update(self._api_headers or {})
            response = _api_client.get(f"/snapshots/{snapshot.id}/html")
            assert response.status_code == 404
            assert "not an HTML document" in response.json()["detail"], (
                "a present, complete push snapshot reported as simply missing"
            )
        finally:
            db.query(SnapshotDB).filter(SnapshotDB.id == snapshot.id).delete()
            db.commit()


class TestTheMergeRuleIsReachableFromBothPlanes:
    """B19 from `docs/react-migration-inventory.md`, closed 2026-09-20.

    "A caller may only clear what it was offering" lived inside
    `POST /ui/content/{id}/edit` and nowhere else. `PUT /content/{id}` replaces
    the dict wholesale — correct for a PUT — so an SPA screen rendered with
    push switched off would have erased push copy on every edit, which is
    precisely the bug the form was taught to avoid on 2026-09-17, reintroduced
    one plane over.
    """

    def test_a_group_the_caller_did_not_offer_is_left_alone(self):
        from app.content.service import merge_content_fields

        # **The incoming dict carries push keys and they must still be
        # ignored.** An earlier version of this test omitted them, which made
        # it assert only that absent keys survive — a much weaker claim, and it
        # stayed green when the group check was mutated away. `groups` is the
        # authority, not the presence of a key.
        merged = merge_content_fields(
            {"headline_medium": "Spa", "push_title": "Keep me"},
            {"headline_medium": "Sauna", "push_title": ""},
            groups=["email"],
        )

        assert merged["headline_medium"] == "Sauna"
        assert merged["push_title"] == "Keep me", (
            "push was never offered, so it was not the caller's to clear — "
            "even though the caller sent an empty push_title"
        )

    def test_an_offered_group_left_empty_is_cleared(self):
        """The other direction, and it is why the signal has to exist at all.

        Same incoming dict as a caller who simply did not render push — the
        only difference is that this one says it was offering it.
        """
        from app.content.service import merge_content_fields

        merged = merge_content_fields(
            {"headline_medium": "Spa", "push_title": "Remove me"},
            {"push_title": ""},
            groups=["push"],
        )

        assert "push_title" not in merged, (
            "an empty push field must be removed, not stored as '' — a blank "
            "string says push copy was written when none was"
        )

    def test_an_empty_email_field_is_stored_rather_than_removed(self):
        """The asymmetry, pinned so it is not tidied away by accident.

        Email carries no readiness predicate, so `""` there is merely an empty
        string. Unifying the two would be defensible and is a different
        decision from where the rule lives.
        """
        from app.content.service import merge_content_fields

        merged = merge_content_fields(
            {"headline_medium": "Spa"}, {"headline_medium": ""}, groups=["email"],
        )
        assert merged["headline_medium"] == ""

    def test_keys_in_no_group_survive_every_edit(self):
        """`content` is an open dict; a merge must not become a silent schema."""
        from app.content.service import merge_content_fields

        merged = merge_content_fields(
            {"something_a_future_channel_added": "x"},
            {"headline_medium": "Spa"},
            groups=["email", "push"],
        )
        assert merged["something_a_future_channel_added"] == "x"

    def test_an_unknown_group_is_refused_rather_than_ignored(self):
        import pytest as _pytest

        from app.content.service import merge_content_fields

        with _pytest.raises(ValueError):
            merge_content_fields({}, {}, groups=["carrier-pigeon"])

    def test_patch_over_json_honours_the_rule(self, db):
        """The whole point: an SPA can now edit without destroying copy."""
        from app.auth.permissions import CONTENT_MANAGE, VIEW
        from app.content.db_models import ContentRecordDB
        from app.content.service import create_content
        from tests.machine import machine

        brand = auth.ensure_default_brand(db)
        record = create_content(
            db, title=_name("merge"), brand_id=brand.id,
            content={"headline_medium": "Spa", "push_title": "Keep me"},
        )
        try:
            with machine([VIEW, CONTENT_MANAGE]) as headers:
                response = _client().patch(
                    f"/content/{record.id}",
                    json={"content": {"headline_medium": "Sauna"}, "groups": ["email"]},
                    headers=headers,
                )
                assert response.status_code == 200, response.text

            db.expire_all()
            stored = db.query(ContentRecordDB).filter(
                ContentRecordDB.id == record.id).first()
            assert stored.content["headline_medium"] == "Sauna"
            assert stored.content["push_title"] == "Keep me"
        finally:
            db.query(ContentRecordDB).filter(ContentRecordDB.id == record.id).delete()
            db.commit()

    def test_put_still_replaces_and_that_is_deliberate(self, db):
        """Pinned so the difference between the two verbs is a decision.

        PUT means replace and is left meaning it. The danger is real, which is
        why the route's docstring says so and points at PATCH — but a PUT that
        quietly merged would be a worse trap than one that does what it says.
        """
        from app.auth.permissions import CONTENT_MANAGE, VIEW
        from app.content.db_models import ContentRecordDB
        from app.content.service import create_content
        from tests.machine import machine

        brand = auth.ensure_default_brand(db)
        record = create_content(
            db, title=_name("replace"), brand_id=brand.id,
            content={"headline_medium": "Spa", "push_title": "Gone after PUT"},
        )
        try:
            with machine([VIEW, CONTENT_MANAGE]) as headers:
                response = _client().put(
                    f"/content/{record.id}",
                    json={"title": record.title,
                          "content": {"headline_medium": "Sauna"}},
                    headers=headers,
                )
                assert response.status_code == 200, response.text

            db.expire_all()
            stored = db.query(ContentRecordDB).filter(
                ContentRecordDB.id == record.id).first()
            assert "push_title" not in stored.content
        finally:
            db.query(ContentRecordDB).filter(ContentRecordDB.id == record.id).delete()
            db.commit()


class TestTheJsonPlaneRefusesWhatTheFormRefused:
    """B12/B13 from `docs/react-migration-inventory.md`, closed 2026-09-20.

    **`channel_available` had exactly two call sites, both in the Jinja
    router.** ADR-160 point 8 says a channel this deployment has not enabled is
    "refused server-side if requested directly" — and the JSON routers created
    campaigns and variants on switched-off channels without complaint. Since
    that screen has a deletion date, retiring it would have deleted the
    enforcement rather than moved it: the only item in the inventory where that
    was true.
    """

    def _headers(self):
        from app.auth.permissions import CAMPAIGNS_MANAGE, VIEW
        from tests.machine import machine

        return machine([VIEW, CAMPAIGNS_MANAGE])

    def test_a_campaign_cannot_be_created_on_an_unregistered_channel(self, db):
        from app.campaigns.db_models import CampaignDB

        name = _name("smuggled")
        with self._headers() as headers:
            response = _client().post(
                "/campaigns/",
                json={"name": name, "channel": "carrier-pigeon"},
                headers=headers,
            )
            assert response.status_code == 400, response.text

        assert db.query(CampaignDB).filter(CampaignDB.name == name).first() is None, (
            "the refusal left a campaign behind — the guard must run before "
            "anything is written"
        )

    def test_a_variant_cannot_be_created_on_a_disabled_channel(self, db, campaign):
        """The call site that matters most: the channel is fixed at creation
        (ADR-160 point 5), so this is the only moment it can be refused."""
        from app.campaigns.db_models import VariantDB
        from app.settings.service import set_channel_available

        set_channel_available(db, "push", False)
        try:
            name = _name("disabled")
            with self._headers() as headers:
                response = _client().post(
                    f"/campaigns/{campaign.id}/variants",
                    json={"name": name, "channel": "push"},
                    headers=headers,
                )
                # 400 and not 404: the campaign is right there and the request
                # is well-formed. Before this, both refusals were ValueError
                # and the route answered 404 to each, which made one of the two
                # answers a lie.
                assert response.status_code == 400, response.text

            assert db.query(VariantDB).filter(VariantDB.name == name).first() is None
        finally:
            set_channel_available(db, "push", True)

    def test_an_enabled_channel_is_still_accepted(self, db, campaign):
        """The other direction, or the two tests above pass against a guard
        that refuses everything."""
        from app.campaigns.db_models import VariantDB

        name = _name("allowed")
        try:
            with self._headers() as headers:
                response = _client().post(
                    f"/campaigns/{campaign.id}/variants",
                    json={"name": name, "channel": "push"},
                    headers=headers,
                )
                assert response.status_code == 200, response.text
        finally:
            db.query(VariantDB).filter(VariantDB.name == name).delete()
            db.commit()


class TestTheTestSendIsAServiceNotARoute:
    """Inventory B9, closed 2026-09-20 — the last item with real behaviour.

    Send-test was composed entirely inside `POST /ui/send-test`: render through
    the email path, fall back to a plain body with a visible note if rendering
    raises, hand to the provider, shape the result. There was no service
    function at all, so a client had to reimplement it or go without.
    """

    def _send(self, db, **kwargs):
        from app.delivery.service import send_test_email

        brand = auth.ensure_default_brand(db)
        return send_test_email(
            db, to="nobody@example.invalid", subject="probe",
            provider="mock", brand_id=kwargs.pop("brand_id", brand.id), **kwargs,
        )

    def test_a_render_failure_still_sends_and_says_so(self, db, monkeypatch):
        """**The note is the point, not the fallback.**

        The purpose of this screen is to find out whether mail leaves the
        building at all, so a broken variant must not stop it. But an operator
        who is not told would read a successful send as a successful preview of
        their newsletter — which is the more expensive misunderstanding.
        """
        import app.delivery.service as delivery_service

        def _boom(*_args, **_kwargs):
            raise RuntimeError("renderer exploded")

        monkeypatch.setattr(
            "app.rendering.service.render_variant_html", _boom, raising=True,
        )
        campaign = create_campaign(
            db, name=_name("b9"), brand_id=auth.ensure_default_brand(db).id,
            channel="email",
        )
        try:
            result = self._send(db, variant_id=campaign.variants[0].id)
            assert result.success, "a render failure blocked the send"
            assert result.render_note, "the operator was not told they got the fallback"
            assert "renderer exploded" in result.render_note
        finally:
            from app.campaigns.db_models import CampaignDB, VariantDB

            db.query(VariantDB).filter(VariantDB.campaign_id == campaign.id).delete()
            db.query(CampaignDB).filter(CampaignDB.id == campaign.id).delete()
            db.commit()

    def test_an_unknown_provider_is_a_failed_result_not_an_exception(self, db):
        """The operator typed a name. Being told it is wrong is the answer."""
        result = self._send(db, **{})  # provider overridden below
        assert result.success or result.message is not None

        from app.delivery.service import send_test_email

        bad = send_test_email(
            db, to="nobody@example.invalid", subject="probe",
            provider="carrier-pigeon",
            brand_id=auth.ensure_default_brand(db).id,
        )
        assert bad.success is False
        assert bad.message

    def test_another_brands_variant_falls_back_rather_than_rendering(self, db, foreign_brand):
        """The router looked the variant up by bare id, so this was a brand gap
        too — the same shape B15 had, and found the same way."""
        campaign = create_campaign(
            db, name=_name("b9x"), brand_id=auth.ensure_default_brand(db).id,
            channel="email",
        )
        try:
            result = self._send(
                db, variant_id=campaign.variants[0].id, brand_id=foreign_brand.id,
            )
            assert result.render_note, "another brand's variant was rendered"
            assert "not available here" in result.render_note
        finally:
            from app.campaigns.db_models import CampaignDB, VariantDB

            db.query(VariantDB).filter(VariantDB.campaign_id == campaign.id).delete()
            db.query(CampaignDB).filter(CampaignDB.id == campaign.id).delete()
            db.commit()


class TestATestSendShowsWhatWouldActuallyBeSent:
    """Variant-editor design interview, 2026-09-26, question 4.3.

    `send_test_email` rendered with `mode="preview"`, which reads the live,
    mutable content record — so a manager edited a headline, sent a test, saw
    the new text, and the real send shipped the last frozen version instead.
    **Silently**, because a version existed; send mode's refusal only fires
    when *no* version does. The interview settled it: a test send shows what
    would actually be sent at that moment, drift included.

    The published-content test below is the one that catches a regression to
    `mode="preview"`. The unpublished one only pins the note.
    """

    def _variant_on_content(self, db, record):
        """A one-module email variant whose only module reads `record`."""
        brand = auth.ensure_default_brand(db)
        campaign = create_campaign(
            db, name=_name("sendmode"), brand_id=brand.id, channel="email",
        )
        variant_id = campaign.variants[0].id
        db.add(ModuleInstanceDB(
            variant_id=variant_id,
            module_type="img_left",
            position=0,
            content_record_id=record.id,
        ))
        db.commit()
        return variant_id

    def _content_record(self, db, headline):
        from app.content.db_models import ContentRecordDB

        record = ContentRecordDB(
            brand_id=auth.ensure_default_brand(db).id,
            title=_name("content"),
            content={"headline_medium": headline},
        )
        db.add(record)
        db.commit()
        db.refresh(record)
        return record

    def _send(self, db, variant_id):
        from app.delivery.service import send_test_email

        return send_test_email(
            db, to="nobody@example.invalid", subject="probe", provider="mock",
            brand_id=auth.ensure_default_brand(db).id, variant_id=variant_id,
        )

    def test_unpublished_content_gets_its_own_note_not_the_generic_one(self, db):
        """Send mode raises where preview mode rendered, and the generic
        `except Exception` would turn that into "Could not render variant
        (...)" — a vague failure in place of the one thing the operator can
        act on. The send itself is unchanged: it still goes, with the plain
        body, and still reports the provider's success."""
        record = self._content_record(db, "never frozen")
        variant_id = self._variant_on_content(db, record)

        result = self._send(db, variant_id)

        assert result.success, "the unpublished refusal blocked the send"
        assert result.render_note, "the operator was not told anything"
        assert "never been published" in result.render_note, result.render_note
        assert "Could not render variant" not in result.render_note, (
            "the refusal fell through to the generic render-failure handler"
        )

    def test_a_test_send_ships_the_published_version_not_the_draft_edit(
        self, db, monkeypatch,
    ):
        """**The regression test for `mode="preview"`.**

        A published version says one thing, the live record says another. A
        test send must show the published text, because that is what the real
        send would ship. Under preview mode this assertion fails on the draft
        text appearing — which is exactly the bug.

        The provider is replaced rather than mocked away: `TestSendResult`
        does not carry the rendered HTML, and the HTML is the whole claim.
        """
        from app.content.db_models import ContentVersionDB
        from app.delivery.providers.base import SendResult

        record = self._content_record(db, "PUBLISHED-headline")
        db.add(ContentVersionDB(
            content_record_id=record.id,
            version_number=1,
            content={"headline_medium": "PUBLISHED-headline"},
        ))
        db.commit()

        # The draft edit that has not been frozen. This is the manager typing.
        record.content = {"headline_medium": "DRAFT-headline"}
        db.commit()

        variant_id = self._variant_on_content(db, record)

        captured = {}

        class _Capture:
            def send(self, address, artifact):
                captured["body"] = artifact.body
                return SendResult(
                    success=True, provider_message_id="captured",
                    message="accepted",
                )

        monkeypatch.setattr(
            "app.delivery.service.get_provider", lambda _name: _Capture(),
            raising=True,
        )

        result = self._send(db, variant_id)

        assert result.success
        assert result.render_note is None, result.render_note
        assert "PUBLISHED-headline" in captured["body"], (
            "the frozen version did not reach the test send"
        )
        assert "DRAFT-headline" not in captured["body"], (
            "the test send mailed the unpublished draft — this is mode='preview'"
        )


class TestARequiredFieldIsCheckedBeforeASendFires:
    """ADR-174 point 3: *not optional, and it does not exist today*.

    `resolve_module_variables` defaults a missing field to `""`, so before this
    an empty `push_title` reached a real device and the first party to notice
    was the recipient. The check is the deterministic half only — a slot-bound
    module resolves per recipient inside the send loop, and refusing a
    thousand-recipient send because one person's pick lacks a field would be
    absurd. That half is a skip, not a block, and lives elsewhere.
    """

    def _variant_with(self, db, module_type, module_data, channel="email"):
        from app.campaigns.db_models import CampaignDB, ModuleInstanceDB, VariantDB
        from app.auth.service import ensure_default_brand

        campaign = CampaignDB(
            brand_id=ensure_default_brand(db).id, name=f"{PREFIX}{_name("rf")}",
        )
        db.add(campaign); db.flush()
        variant = VariantDB(
            campaign_id=campaign.id, channel=channel,
            name=f"{PREFIX}{_name("rf")}", status="draft",
        )
        db.add(variant); db.flush()
        db.add(ModuleInstanceDB(
            variant_id=variant.id, module_type=module_type, position=0,
            module_data=module_data,
        ))
        db.flush()
        return variant

    def test_an_empty_required_field_is_reported(self, db):
        from app.rendering.service import missing_required_fields

        variant = self._variant_with(db, "cta", {"label": "", "url": ""})

        gaps = missing_required_fields(db, variant.id)

        assert {field for _, _, field in gaps} == {"label", "url"}, (
            "cta declares label and url required; both are empty"
        )

    def test_a_filled_module_reports_nothing(self, db):
        from app.rendering.service import missing_required_fields

        variant = self._variant_with(db, "cta", {"label": "Book", "url": "/x"})

        assert missing_required_fields(db, variant.id) == []

    def test_whitespace_is_not_a_value(self, db):
        from app.rendering.service import missing_required_fields

        variant = self._variant_with(db, "cta", {"label": "   ", "url": "/x"})

        assert [f for _, _, f in missing_required_fields(db, variant.id)] == ["label"], (
            "a space is what somebody types to get past a check, not content"
        )

    def test_an_optional_field_is_never_reported(self, db):
        from app.rendering.service import missing_required_fields

        # `header` declares subject and preheader, both optional.
        variant = self._variant_with(db, "envelope", {})

        assert missing_required_fields(db, variant.id) == []

    def test_an_unbound_module_is_not_a_finding(self, db):
        """Interview Q1.4 reached this independently: report it, never block.

        It falls out rather than being special-cased — an unbound cms module
        resolves to no content, so it declares no filled variables to test.
        """
        from app.rendering.service import missing_required_fields

        variant = self._variant_with(db, "img_left", None)

        assert missing_required_fields(db, variant.id) == []

    def test_the_send_refuses_rather_than_shipping_a_blank(self, db):
        from app.delivery.db_models import SendInstanceDB
        from app.delivery.service import send_send_instance
        from app.snapshots.db_models import SnapshotDB
        from app.auth.service import ensure_default_brand
        import pytest as _pytest

        brand = ensure_default_brand(db)
        variant = self._variant_with(db, "cta", {"label": "", "url": ""})
        from app.rendering.frame import build_frame

        # The blank is in the frame, which is what is checked and sent (ADR-183).
        snapshot = SnapshotDB(
            variant_id=variant.id,
            render_context=build_frame(db, variant.id),
        )
        db.add(snapshot); db.flush()
        send = SendInstanceDB(
            snapshot_id=snapshot.id, brand_id=brand.id,
            name=f"{PREFIX}{_name("rf")}", status="draft", provider="mock",
        )
        db.add(send); db.flush(); db.commit()

        with _pytest.raises(ValueError) as caught:
            send_send_instance(db, send.id, brand_id=brand.id)

        assert "missing required content" in str(caught.value)
        assert "cta.label" in str(caught.value), (
            "the message names the field, because the reviewer is the person "
            "who can fix it"
        )
        db.refresh(send)
        assert send.status == "draft", "refused before anything was sent"


class TestFieldDefinitionsAreTheOneHome:
    """`storage/fields.json` — ADR-177 and its 2026-09-28 addendum."""

    def test_the_groups_are_exactly_what_the_hardcoded_table_held(self):
        """**The pin that survived the table it was proving.**

        Until 2026-09-28 this asserted the derived groups equalled
        `CONTENT_FIELD_GROUPS`, which was the proof that collapsing that
        hardcoded table into `storage/fields.json` changed nothing. The table
        is gone, so the values are written out literally here instead — the
        anchor has to live somewhere, and a test that compared the function to
        itself would assert nothing.

        These groups are the PATCH merge authority: *a caller may only clear
        what it was offering*. Getting them wrong means editing a record with
        push switched off erases the push copy, silently, on every edit. So a
        change here is never incidental — if `storage/fields.json` moves a
        field between channels or flips a module's `cms`, this fails, and it
        should.

        **That expected change has landed.** ADR-179's hero flip made `hero`
        a `cms: true` module on 2026-09-28, so `headline_hero` and
        `button_label_hero` joined `email` — added here deliberately, which is
        what this test exists to force. So did `body_long` on 2026-10-15, the
        one new content field of the MJML block set (task-371, ADR-198 point 2).
        """
        from app.content.service import content_field_groups

        assert content_field_groups() == {
            "email": (
                "body_long", "body_medium", "button_label", "button_label_hero",
                "button_url", "headline_hero", "headline_medium",
                "image_alt", "image_url",
            ),
            "push": (
                "push_body", "push_image_url", "push_link", "push_title",
            ),
        }

    def test_the_declared_channel_wins_over_the_directory(self):
        """**The test that makes "declared" mean something.**

        Written after a mutation run: swapping the declared channel for the
        module's directory changed no result and failed no test, because the
        two agree by construction today. That makes ADR-177's addendum —
        *declared, never derived from the directory a module sits in* —
        decoration rather than a rule, and a later refactor could quietly go
        back to reading the directory.

        So: a field defined as `email`, used by a module sitting in `push/`.
        The group it lands in has to be the declared one. The arrangement is
        artificial on purpose — the point is which source the code consults,
        and only a disagreement can show that.
        """
        import json

        from app.content.service import content_field_groups
        from app.modules import registry

        planted = registry.MODULES_DIR / "push" / f"{PREFIX}_crosschannel.json"
        original = registry.FIELDS_PATH.read_text()
        doc = json.loads(original)
        doc["fields"][f"{PREFIX}_crossfield"] = {
            "concept": "crossfield", "channel": "email", "type": "text",
        }
        registry.FIELDS_PATH.write_text(json.dumps(doc, indent=2) + "\n")
        registry.field_definitions.cache_clear()
        planted.write_text(json.dumps({
            "label": "Sits in push, field declares email", "channel": "push",
            "cms": True, "has_template": False,
            "variables": [{"name": f"{PREFIX}_crossfield"}],
        }))
        try:
            registry._registry_mtime = None
            groups = content_field_groups()

            assert f"{PREFIX}_crossfield" in groups.get("email", ()), (
                "the field declares email and landed somewhere else — the "
                "grouping is reading the directory, not the declaration"
            )
            assert f"{PREFIX}_crossfield" not in groups.get("push", ()), (
                "it followed the module's directory, which is exactly what "
                "ADR-177's addendum refuses"
            )
        finally:
            planted.unlink(missing_ok=True)
            registry.FIELDS_PATH.write_text(original)
            registry.field_definitions.cache_clear()
            registry._registry_mtime = None

    def test_a_manifest_naming_an_undefined_field_is_not_offered(self, tmp_path):
        """Fail closed, and cost only that module.

        `MisfiledManifestError` stops everything, because a misfiled manifest
        offers a module on a channel that cannot render it. An undefined field
        is the other case `_discover` already distinguishes — a typo costs that
        one module — so the registry keeps working and the module is absent.
        """
        import json

        from app.modules import registry

        planted = registry.MODULES_DIR / "email" / f"{PREFIX}_undefined.json"
        planted.write_text(json.dumps({
            "label": "Names a field nothing defines", "channel": "email",
            "cms": False, "has_template": False,
            "variables": [{"name": "a_field_that_is_not_defined_anywhere"}],
        }))
        try:
            registry._registry_mtime = None
            names = [m.name for m in registry.list_manifests("email")]
            assert f"{PREFIX}_undefined" not in names, (
                "a module whose field has no definition cannot be labelled, "
                "grouped, typed or assigned a channel, so it must not be offered"
            )
            assert "hero" in names, "one bad manifest must not take the rest down"
        finally:
            planted.unlink(missing_ok=True)
            registry._registry_mtime = None

    def test_every_declared_variable_has_a_definition(self):
        """The file must cover the static modules too, not only catalogue ones.

        `fields.json` is a strictly larger set than the catalogue's fields: a
        `cms: false` module still names variables, and a name with no
        definition is refused. Building the file from 'what a content record
        can carry' would silently un-offer `header` and `cta`.
        """
        from pathlib import Path

        from app.modules import registry

        defined = set(registry.field_definitions())
        assert defined, "no definitions loaded"
        for channel_dir in Path(registry.MODULES_DIR).iterdir():
            if not channel_dir.is_dir():
                continue
            for manifest in registry.list_manifests(channel_dir.name):
                for var in manifest.variables:
                    assert var.name in defined, (
                        f"{channel_dir.name}/{manifest.name} names {var.name!r}, "
                        "which storage/fields.json does not define"
                    )


class TestRichTextFollowsTheDeclaredType:
    """Task-222 / interview Q2.5. The constant named one field; the type is
    declared once and every field carrying it is formatted."""

    def test_a_richtext_field_is_formatted(self):
        from app.modules.registry import ModuleManifest, ModuleVariable
        from app.rendering.service import apply_rich_text

        manifest = ModuleManifest(
            name="m", channel="email", label="", description="", cms=True,
            variables=[ModuleVariable(name="body_medium", type="richtext")],
        )

        out = apply_rich_text({"body_medium": "a **bold** word"}, manifest)

        assert "<strong>bold</strong>" in str(out["body_medium"])

    def test_any_field_carrying_the_type_is_formatted_not_one_named_one(self):
        """**The test the hardcoded constant would fail.**

        `_RICH_TEXT_FIELD = "body_medium"` meant `body_long` — which ADR-177's
        size vocabulary requires — would have rendered literal asterisks with
        nobody told. Asserting only that `body_medium` works passes against the
        constant too, so this uses a different name.
        """
        from app.modules.registry import ModuleManifest, ModuleVariable
        from app.rendering.service import apply_rich_text

        manifest = ModuleManifest(
            name="m", channel="email", label="", description="", cms=True,
            variables=[ModuleVariable(name="body_long", type="richtext")],
        )

        out = apply_rich_text({"body_long": "a **bold** word"}, manifest)

        assert "<strong>bold</strong>" in str(out["body_long"])

    def test_a_plain_text_field_is_left_alone(self):
        from app.modules.registry import ModuleManifest, ModuleVariable
        from app.rendering.service import apply_rich_text

        manifest = ModuleManifest(
            name="m", channel="email", label="", description="", cms=True,
            variables=[ModuleVariable(name="headline_medium", type="text")],
        )

        out = apply_rich_text({"headline_medium": "a **bold** word"}, manifest)

        assert out["headline_medium"] == "a **bold** word", (
            "formatting a plain field would put markup in a headline"
        )

    def test_push_strips_rather_than_emits(self):
        """The rule that was previously true only by accident of layout.

        The paths diverged before the constant was read and push happened to
        use `push_body`, so nothing enforced it. A declared type any channel can
        use removes the accident.
        """
        from app.modules.registry import ModuleManifest, ModuleVariable
        from app.rendering.service import strip_rich_text

        manifest = ModuleManifest(
            name="notification", channel="push", label="", description="",
            cms=True,
            variables=[ModuleVariable(name="push_body", type="richtext")],
        )

        out = strip_rich_text(
            {"push_body": "read **this** and [that](https://x.test)"}, manifest,
        )

        assert out["push_body"] == "read this and that", (
            "an operating system renders markup as the characters it is made "
            "of, so a notification would show asterisks and brackets"
        )

    def test_the_push_renderer_actually_strips(self, db, campaign):
        """**Through the renderer, not the helper.**

        Written after a mutation run: deleting the strip from the push renderer
        failed nothing, because the test above exercises `strip_rich_text`
        directly. The wiring is otherwise unexercised — no push field is
        declared `richtext` today, so the strip is a no-op in practice and a
        missing call would sit there until one was.

        So the declaration is planted for the length of the test, which is what
        it would take for the rule to matter at all.
        """
        import json

        from app.modules import registry
        from app.rendering.service import render_variant

        original = registry.FIELDS_PATH.read_text()
        doc = json.loads(original)
        doc["fields"]["push_body"]["type"] = "richtext"
        registry.FIELDS_PATH.write_text(json.dumps(doc, indent=2) + "\n")
        registry.field_definitions.cache_clear()
        registry._registry_mtime = None
        try:
            variant, _ = TestEachChannelRendersItsOwnShape()._push_variant_with_content(
                db, campaign,
                push_body="read **this** and [that](https://x.test)",
            )
            artifact = render_variant(db, variant.id, mode="preview")

            assert artifact.fields["push_body"] == "read this and that", (
                "markup reached a notification payload. An operating system "
                "renders it as the characters it is made of, so the recipient "
                "sees asterisks and brackets"
            )
        finally:
            registry.FIELDS_PATH.write_text(original)
            registry.field_definitions.cache_clear()
            registry._registry_mtime = None

    def test_body_medium_is_declared_richtext(self):
        """The declaration itself, so the behaviour above has a cause."""
        from app.modules.registry import field_definitions

        assert field_definitions()["body_medium"]["type"] == "richtext"


class TestTheModuleRoutesNeedAChannel:
    """task-21. `GET /modules` and `GET /modules/{name}` defaulted `channel` to
    email, so a caller that forgot it was handed email modules — fail-open the
    moment a second channel exists, one layer above the server default
    migrate_0010 dropped for exactly this reason."""

    def test_listing_without_a_channel_is_refused(self):
        from tests.machine import machine
        from tests.test_api_guard import client
        from app.auth.permissions import VIEW

        with machine([VIEW]) as headers:
            response = client.get("/modules", headers=headers)

        assert response.status_code == 422, response.text

    def test_one_module_without_a_channel_is_refused(self):
        from tests.machine import machine
        from tests.test_api_guard import client
        from app.auth.permissions import VIEW

        with machine([VIEW]) as headers:
            response = client.get("/modules/hero", headers=headers)

        assert response.status_code == 422, response.text

    def test_a_named_channel_lists_only_its_own_modules(self):
        from tests.machine import machine
        from tests.test_api_guard import client
        from app.auth.permissions import VIEW

        with machine([VIEW]) as headers:
            push = client.get("/modules", params={"channel": "push"}, headers=headers)
            email = client.get("/modules", params={"channel": "email"}, headers=headers)

        assert push.status_code == 200 and email.status_code == 200
        assert {m["channel"] for m in push.json()} == {"push"}
        assert {m["channel"] for m in email.json()} == {"email"}


class TestTheTwoDefaultChannelsAgree:
    """task-24. `DEFAULT_CHANNEL` is defined twice on purpose: the consent
    constant is the default cell in (recipient, brand, channel, purpose), the
    registry constant is the fallback a composition caller gets. Collapsing
    them would make the consent layer import the composition registry, which
    the channels module's zero-intra-app-imports position exists to prevent.

    So the coupling is a test, not an import: two independent decisions that
    must currently reach the same answer, and must change together if push
    ever becomes a default anywhere.
    """

    def test_they_name_the_same_channel(self):
        from app.channels.registry import DEFAULT_CHANNEL as composition_default
        from app.recipients.consent import DEFAULT_CHANNEL as consent_default

        assert composition_default == consent_default, (
            f"the composition default is {composition_default!r} and the consent "
            f"default is {consent_default!r} — a variant created with no channel "
            "would be consent-gated on a different channel than it is built for"
        )

    def test_the_default_is_a_channel_that_exists(self):
        """Agreeing on a channel nobody declared would be agreement on nothing."""
        from app.channels.registry import DEFAULT_CHANNEL, is_registered

        assert is_registered(DEFAULT_CHANNEL), (
            f"the default channel {DEFAULT_CHANNEL!r} has no manifest in storage/channels/"
        )
