"""The machine plane — ADR-166 stage 3, launch gate 3.

Until 2026-09-18 the JSON API was an unauthenticated control plane: 36
state-changing routes with no guard at all, sitting under a UI that was locked.
ADR-166's Context calls that worse than either state alone, "because it looks
protected". These tests are the gate closing.

**The most valuable test here is the last one**, which walks every write route
the app actually registers and fails if one has no policy entry. The failure
mode of route guards is the endpoint somebody forgot, and per-route decorators
fail *open* — the new route silently has none. Here it fails closed and loudly,
and this test moves the discovery from production to CI.

Runs against the shared dev database like the rest of the suite, and removes
everything it creates.
"""
import uuid
from contextlib import contextmanager

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.auth import integrations as ints
from app.auth import service as auth
from app.auth.db_models import (
    IntegrationAuthFailureDB, IntegrationCredentialDB,
)
from app.auth.permissions import (
    CONTENT_MANAGE, INSIGHT_WRITE, RECIPIENTS_CONSENT, RECIPIENTS_MANAGE, VIEW,
)
from app.auth.policy import (
    PROVIDER_SIGNED, PUBLIC_AUTH, RECIPIENT_TOKEN, UNMAPPED, required_permission,
)
from app.database import SessionLocal
from main import app
from tests.machine import machine

client = TestClient(app, raise_server_exceptions=False)


@contextmanager
def signed_in(db, role_key="admin"):
    """A browser session against the JSON API — what the SPA will be.

    Yields (client, session token, csrf token). The CSRF token is derived from
    the session token rather than stored, so the test computes it the same way
    the SPA will: from a value the server handed it.
    """
    user = auth.create_user(
        db, email=f"apitest-{uuid.uuid4().hex[:8]}@example.invalid", role_key=role_key,
    )
    token = auth.create_session(db, user)
    cookied = TestClient(app, raise_server_exceptions=False)
    cookied.cookies.set(auth.SESSION_COOKIE, token)
    try:
        yield cookied, token, auth.csrf_token_for(token)
    finally:
        db.rollback()
        for table in ("login_codes", "auth_sessions", "role_assignments"):
            db.execute(text(f"DELETE FROM {table} WHERE user_id = :u"), {"u": user.id})
        db.execute(text("DELETE FROM users WHERE id = :u"), {"u": user.id})
        db.commit()



@pytest.fixture
def db():
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


def _content_payload():
    return {
        "brand_id": 1,
        "title": f"apitest-{uuid.uuid4().hex[:8]}",
        "content_type": "cms",
        "content": {"headline": "x", "body_medium": "y"},
    }


class TestNothingGetsInWithoutACredential:

    def test_an_unauthenticated_write_is_refused(self):
        response = client.post("/content/", json=_content_payload())
        assert response.status_code == 401
        assert response.json()["detail"] == "Authentication required"

    def test_an_unauthenticated_read_is_refused(self):
        """`GET /recipients/` returned the recipient list to anybody who could
        reach the port. It is one of the four routes ADR-166's Context names."""
        assert client.get("/recipients/").status_code == 401

    def test_a_malformed_authorization_header_is_refused(self):
        for header in ("", "Bearer", "Bearer nodot", "Basic a.b", "nri_x.secret"):
            response = client.post(
                "/content/", json=_content_payload(),
                headers={"Authorization": header} if header else {},
            )
            assert response.status_code == 401, header

    def test_a_session_cookie_without_a_csrf_token_is_refused(self, db):
        """A cookie is an ambient credential; a header is not.

        ADR-168 put people back on this plane, so CSRF returned with them —
        carried in `X-CSRF-Token` rather than a form field, because the existing
        form-borne guard reads a JSON body as an empty FormData and would refuse
        every write while doing nothing at all on a bearer request.
        """
        with signed_in(db, "admin") as (cookied, _token, _csrf):
            response = cookied.post("/content/", json=_content_payload())
            assert response.status_code == 403
            assert "CSRF" in response.json()["detail"]

    def test_both_credentials_at_once_is_refused(self, db):
        """ADR-168 point 4, and the reason is about the audit row.

        A guard can always pick. What it cannot do is leave "who acted"
        derivable from what was sent, once it has picked silently.
        """
        from app.auth.permissions import CONTENT_MANAGE, VIEW

        with signed_in(db, "admin") as (cookied, _token, csrf):
            with machine([VIEW, CONTENT_MANAGE]) as headers:
                response = cookied.post(
                    "/content/", json=_content_payload(),
                    headers={**headers, "X-CSRF-Token": csrf},
                )
                assert response.status_code == 400
                assert "both" in response.json()["detail"].lower()


class TestAPersonMayUseTheJsonApi:
    """ADR-168 — what makes a React manager client possible at all.

    Between 2026-09-18 and 2026-09-19 this plane took machine credentials only,
    and the narrowing left the SPA with no way to authenticate. These tests pin
    the two halves of the answer: a session is accepted, and it brings its own
    working brand rather than being asked for a header it has no reason to send.
    """

    def test_a_session_with_a_csrf_token_is_admitted(self, db):
        with signed_in(db, "admin") as (cookied, _token, csrf):
            payload = _content_payload()
            payload["brand_id"] = auth.ensure_default_brand(db).id
            response = cookied.post(
                "/content/", json=payload, headers={"X-CSRF-Token": csrf},
            )
            assert response.status_code in (200, 201), response.text
            created = response.json()
        db.execute(text("DELETE FROM content_records WHERE id = :i"),
                   {"i": created["id"]})
        db.commit()

    def test_no_x_brand_header_is_needed(self, db):
        """**The prerequisite ADR-168's Notes call out.**

        `enforce_api_policy` raises `BrandNotDeclared` when a brand-scoped
        permission arrives without a working brand. A person sends no `X-Brand`
        — theirs is in the session — so landing the cookie half alone would have
        refused every brand-scoped SPA write with a 400: the whole campaign,
        content and audience surface.
        """
        with signed_in(db, "admin") as (cookied, _token, csrf):
            response = cookied.post(
                "/content/", json=_content_payload(),
                headers={"X-CSRF-Token": csrf},
            )
            assert response.status_code != 400, (
                "a person was asked for the header only a machine should send"
            )
            if response.status_code in (200, 201):
                db.execute(text("DELETE FROM content_records WHERE id = :i"),
                           {"i": response.json()["id"]})
                db.commit()

    def test_the_row_lands_in_the_brand_the_caller_was_authorised_for(self, db):
        """The other half of the same prerequisite.

        The routers used to check the permission against the declared brand and
        then write the row to the DEFAULT brand — authorising a caller for
        brand B and putting the row in brand A.

        **Asserted against a NON-DEFAULT brand, and that is the whole test.**
        The first version used the default brand, so deleting the write-back
        entirely still passed: `_request_brand` falls back to
        `ensure_default_brand`, which returned exactly the id being asserted. A
        fallback that equals the expected value is not a test.
        """
        from app.auth.db_models import BrandDB
        from app.auth.permissions import CONTENT_MANAGE, VIEW
        from app.content.db_models import ContentRecordDB

        other = BrandDB(key=f"apitest-{uuid.uuid4().hex[:8]}", name="Second brand")
        db.add(other)
        db.commit()
        db.refresh(other)
        created = None
        try:
            with machine([VIEW, CONTENT_MANAGE], brand_id=other.id) as headers:
                assert int(headers["X-Brand"]) == other.id
                response = client.post(
                    "/content/", json=_content_payload(), headers=headers,
                )
                assert response.status_code in (200, 201), response.text
                created = response.json()["id"]
            row = db.query(ContentRecordDB).filter(
                ContentRecordDB.id == created
            ).first()
            assert row.brand_id == other.id, (
                f"authorised for brand {other.id}, wrote to {row.brand_id}"
            )
        finally:
            db.rollback()
            if created:
                db.execute(text("DELETE FROM content_records WHERE id = :i"),
                           {"i": created})
            db.query(BrandDB).filter(BrandDB.id == other.id).delete()
            db.commit()

    def test_a_machine_still_needs_no_csrf_token(self, db):
        """A cross-site page cannot make a browser attach an Authorization
        header it does not know, so there is nothing for a token to defend."""
        from app.auth.permissions import CONTENT_MANAGE, VIEW

        with machine([VIEW, CONTENT_MANAGE]) as headers:
            response = client.post(
                "/content/", json=_content_payload(), headers=headers,
            )
            assert response.status_code in (200, 201), response.text
            db.execute(text("DELETE FROM content_records WHERE id = :i"),
                       {"i": response.json()["id"]})
            db.commit()

    def test_every_json_router_carries_the_csrf_guard(self):
        """**The line ADR-168's Negative section names as the dangerous one.**

        `enforce_csrf` was once wired onto the frontend router alone, leaving
        the thirteen most privileged forms in the system unprotected while the
        gate record said "CSRF on all 62 forms". A guard on eleven of twelve
        routers fails identically and reports identically.
        """
        from app.auth.dependencies import enforce_api_csrf

        guarded, unguarded = [], []
        for route in app.routes:
            path = getattr(route, "path", "")
            methods = getattr(route, "methods", set()) or set()
            if path.startswith("/ui") or path.startswith("/static"):
                continue
            if not (methods & {"POST", "PUT", "PATCH", "DELETE"}):
                continue
            # The recipient's unsubscribe page (ADR-191) is the one exemption,
            # and it is asserted exactly in `TestPermissionsDecideTheRest`:
            # its token is the credential and no session is read, so there is
            # no cookie-authorised request for CSRF to protect.
            if required_permission("POST", path) == RECIPIENT_TOKEN:
                continue
            # Read the resolved `dependant`, not `route.dependencies`: FastAPI
            # merges router-level dependencies into the former, and the latter
            # holds only what the route declared for itself. Asserting against
            # the wrong one produced an empty list and a test that could never
            # have caught the bug it is named after.
            deps = [
                d.call for d in route.dependant.dependencies
                if getattr(d, "call", None)
            ]
            (guarded if enforce_api_csrf in deps else unguarded).append(path)

        assert guarded, "no JSON write route carries the API CSRF guard at all"
        assert not unguarded, (
            "JSON write routes with no CSRF guard:\n  " + "\n  ".join(sorted(unguarded))
        )


class TestPermissionsDecideTheRest:

    def test_a_credential_without_the_permission_is_refused(self):
        with machine([VIEW]) as headers:
            response = client.post("/content/", json=_content_payload(), headers=headers)
            assert response.status_code == 403
            assert "content.manage" in response.json()["detail"]

    def test_a_credential_with_the_permission_is_admitted(self, db):
        with machine([VIEW, CONTENT_MANAGE]) as headers:
            payload = _content_payload()
            payload["brand_id"] = auth.ensure_default_brand(db).id
            response = client.post("/content/", json=payload, headers=headers)
            assert response.status_code in (200, 201), response.text
            created = response.json()
        db.execute(text("DELETE FROM content_records WHERE id = :i"), {"i": created["id"]})
        db.commit()

    def test_reads_need_view_and_a_machine_is_not_given_it_for_free(self):
        """`view` is implied by every role and by no grant. A machine that
        writes engagement events has no business listing recipients.

        Since 2026-10-08 (task-53, ADR-166 addendum) a write permission admits
        reads of what it writes, so `recipients.manage` may list recipients
        (tests/test_machine_reads.py); `insight.write` writes events, not
        people, and still may not."""
        with machine([INSIGHT_WRITE]) as headers:
            assert client.get("/recipients/", headers=headers).status_code == 403


class TestTheBrandHeader:
    """ADR-166 point 8: a machine declares its working brand, and declaring it
    grants nothing — it selects which grant is checked."""

    def test_a_brand_scoped_write_without_the_header_says_so(self):
        with machine([VIEW, CONTENT_MANAGE]) as headers:
            headers.pop("X-Brand")
            response = client.post("/content/", json=_content_payload(), headers=headers)
            assert response.status_code == 400, response.text
            detail = response.json()["detail"]
            assert "X-Brand" in detail
            # The mitigation named in point 8's Negative: this must not read
            # like a permission refusal, because that is how "somebody scoped
            # the integration to a second brand" becomes "permissions broke".
            assert "permission" not in detail.lower()

    def test_declaring_a_brand_the_integration_holds_nothing_on_is_refused(self):
        with machine([VIEW, CONTENT_MANAGE]) as headers:
            headers["X-Brand"] = "999999"
            response = client.post("/content/", json=_content_payload(), headers=headers)
            assert response.status_code == 403

    def test_a_malformed_brand_is_treated_as_absent(self):
        with machine([VIEW, CONTENT_MANAGE]) as headers:
            headers["X-Brand"] = "not-a-number"
            assert client.post(
                "/content/", json=_content_payload(), headers=headers
            ).status_code == 400


class TestTheWorkingBrandIsResolvedForEveryRequest:
    """ADR-172 points 1 and 2, built 2026-09-19.

    Before this, the brand was resolved only inside `if is_brand_scoped(...)`.
    Every GET maps to `view`, `view` is platform-level, so no read on this
    plane ever had a working brand — which is why `GET /content/` returned
    every brand's rows to anybody who could authenticate.
    """

    def test_a_platform_level_read_with_a_brand_it_holds_nothing_on_is_refused(self):
        """**This returned 200 before ADR-172, and it is the only test that
        pins point 2.**

        Its brand-scoped twin — `test_declaring_a_brand_the_integration_holds_
        nothing_on_is_refused` — passes through `has_permission` against the
        declared brand, so it would keep passing even if point 2's explicit
        grant check were deleted entirely. That makes it useless as a guard for
        this. `recipients.manage` is platform-level, so nothing else here
        checks the declared brand at all: if the explicit check goes, this goes
        green and the machine reads a brand it holds nothing on.
        """
        with machine([VIEW]) as headers:
            headers["X-Brand"] = "999999"
            response = client.get("/content/categories", headers=headers)
            assert response.status_code == 403, response.text

    def test_a_machine_with_no_brand_still_reaches_a_platform_level_route(self):
        """Point 2 did not make `X-Brand` universal, and that matters.

        ADR-172's Negative says a machine must now declare a brand on reads
        too. This is where the qualifier lives: on *brand-owned* reads. A
        platform-level route with no declared brand resolves nothing, checks
        nothing, and is admitted — otherwise every integration that reads the
        recipient list would break for a reason unrelated to brands.
        """
        with machine([VIEW]) as headers:
            headers.pop("X-Brand")
            assert client.get("/content/categories", headers=headers).status_code == 200

    def test_the_grant_check_and_the_permission_check_refuse_independently(self):
        """Two guards that each refuse alone will mask each other otherwise.

        A machine that holds nothing on the declared brand *and* lacks the
        permission proves neither check exists. These two hold exactly one
        thing wrong each, so deleting either guard turns exactly one of them
        red.
        """
        # Holds the permission, but not on the brand it declares.
        with machine([VIEW]) as headers:
            headers["X-Brand"] = "999999"
            assert client.get("/content/categories", headers=headers).status_code == 403

        # Holds a grant on the brand it declares, but not this permission.
        with machine([VIEW]) as headers:
            assert client.post(
                "/content/", json=_content_payload(), headers=headers,
            ).status_code == 403


class TestTheAuthOffCarveOut:
    """Decided 2026-09-19 beside ADR-172, because point 3 does not cover it.

    With enforcement off the guard returns before anything resolves a brand, so
    point 3's refusal would make every brand-owned JSON route unusable in the
    one posture that exists to make a broken deployment fixable. The carve-out
    resolves a brand there and nowhere else.
    """

    @contextmanager
    def _enforcement_off(self):
        from app.auth.dependencies import AUTH_ENFORCED_KEY
        from app.settings.service import get_config, set_config

        db = SessionLocal()
        try:
            # Read the STORED value, not `auth_enforced()` — reading through
            # the function under test is how a restore fixture once persisted
            # a mutated answer into the running deployment.
            previous = get_config(db, AUTH_ENFORCED_KEY, True)
            set_config(db, AUTH_ENFORCED_KEY, False)
            db.commit()
        finally:
            db.close()
        try:
            yield
        finally:
            db = SessionLocal()
            try:
                set_config(db, AUTH_ENFORCED_KEY, previous)
                db.commit()
            finally:
                db.close()

    def test_a_brand_owned_write_still_works_with_enforcement_off(self):
        created = None
        with self._enforcement_off():
            response = client.post("/content/", json=_content_payload())
            assert response.status_code in (200, 201), response.text
            created = response.json()["id"]

        db = SessionLocal()
        try:
            from app.auth.service import ensure_default_brand
            from app.content.db_models import ContentRecordDB

            row = db.query(ContentRecordDB).filter(ContentRecordDB.id == created).first()
            assert row is not None
            assert row.brand_id == ensure_default_brand(db).id, (
                "the carve-out resolved something other than the default brand"
            )
            db.query(ContentRecordDB).filter(ContentRecordDB.id == created).delete()
            db.commit()
        finally:
            db.close()

    def test_the_default_brand_is_unreachable_the_moment_enforcement_returns(self):
        """The other direction, and the reason this pair exists.

        One test proves the carve-out works; deleting the `if not
        auth_enforced` condition would leave it green while the default brand
        became reachable for everybody. This is the test that goes red.
        """
        with machine([VIEW, CONTENT_MANAGE]) as headers:
            headers.pop("X-Brand")
            response = client.post("/content/", json=_content_payload(), headers=headers)
            assert response.status_code == 400, response.text
            assert "X-Brand" in response.json()["detail"]


class TestTheSignedProviderDoorStaysOpen:
    """ADR-166 point 6: two inbound mechanisms coexist deliberately.

    A send provider cannot hold a credential this platform issued and will not
    be asked to. ADR-106 makes bounce and complaint feedback mandatory, so if
    authentication made this path awkward an adopter would disable it — and
    disabled feedback is a deliverability failure with a delay on it.
    """

    def test_the_webhook_is_not_asked_for_a_platform_credential(self):
        response = client.post("/provider/webhooks/resend", json={"type": "x"})
        assert response.status_code == 401
        # The distinction that matters: refused by the SIGNATURE check, not by
        # the credential guard. Same status, different door.
        assert response.json()["detail"] == "invalid webhook signature"

    def test_the_unsigned_sibling_is_not_exempt(self):
        """`POST /provider/events` reaches the same service function as the
        signed route, with the lock removed — forged engagement against real
        recipients, steering personalisation."""
        assert client.post("/provider/events", json={}).status_code == 401
        assert required_permission("POST", "/provider/events") != PROVIDER_SIGNED


class TestConsentIsNotASideEffectOfImporting:

    def test_importing_a_contact_cannot_assert_its_consent(self, db):
        """ADR-150 point 5's separation, enforced against the payload.

        The route is mapped to `recipients.manage`; the body carries
        `consent_status`. One mapping would have let the weaker grant assert
        consent through the body — the compliance record a UWG §7 complaint is
        answered with.
        """
        brand = auth.ensure_default_brand(db).id
        with machine([VIEW, RECIPIENTS_MANAGE]) as headers:
            response = client.post("/recipients/", headers=headers, json={
                "brand_id": brand,
                "external_id": f"apitest-{uuid.uuid4().hex[:8]}",
                "address": "nobody@example.invalid",
                "consent_status": "opted_in",
            })
            assert response.status_code == 403
            assert "recipients.consent" in response.json()["detail"]

    def test_both_grants_together_work(self, db):
        brand = auth.ensure_default_brand(db).id
        external_id = f"apitest-{uuid.uuid4().hex[:8]}"
        with machine([VIEW, RECIPIENTS_MANAGE, RECIPIENTS_CONSENT]) as headers:
            response = client.post("/recipients/", headers=headers, json={
                "brand_id": brand, "external_id": external_id,
                "address": f"{external_id}@example.invalid",
                "consent_status": "opted_in",
            })
            assert response.status_code in (200, 201), response.text
        db.execute(text(
            "DELETE FROM consent_events WHERE recipient_id IN "
            "(SELECT id FROM recipients WHERE external_id = :e)"), {"e": external_id})
        db.execute(text(
            "DELETE FROM recipient_addresses WHERE recipient_id IN "
            "(SELECT id FROM recipients WHERE external_id = :e)"), {"e": external_id})
        db.execute(text("DELETE FROM recipients WHERE external_id = :e"), {"e": external_id})
        db.commit()


class TestFailuresAreCountedNotListed:
    """ADR-153 §6, inherited by ADR-166 point 3.

    An unauthenticated attacker can generate these at will, so a row per
    attempt would hand whoever can reach the port an unbounded write.
    """

    def test_repeated_failures_share_one_row(self, db):
        """Since task-33 an invented key is not its own bucket — it would let a
        caller who varies the key fan the table out row by row. It counts into
        the shared UNKNOWN_KEY bucket for this client and hour, which other
        tests in the same hour also add to, so this measures the delta."""

        def bucket():
            return db.query(IntegrationAuthFailureDB).filter(
                IntegrationAuthFailureDB.key_id == ints.UNKNOWN_KEY,
                IntegrationAuthFailureDB.client_hash == auth.hash_secret("testclient"),
            ).all()

        db.expire_all()
        before = sum(r.attempts for r in bucket())
        for _ in range(3):
            client.post("/content/", json=_content_payload(),
                        headers={"Authorization": f"Bearer nri_{uuid.uuid4().hex[:16]}.wrong"})
        db.expire_all()
        rows = bucket()

        assert len(rows) == 1, "one row per key, client and hour"
        assert sum(r.attempts for r in rows) == before + 3


class TestNoRouteIsUnguarded:

    def test_every_json_write_route_has_a_policy_entry(self):
        """The UI half has had this test since gate 4. The JSON half is why
        gate 3 was open."""
        unmapped = []
        for route in app.routes:
            path = getattr(route, "path", "")
            if path.startswith("/ui") or path.startswith("/static"):
                continue
            for method in sorted(getattr(route, "methods", set()) or set()):
                if method in {"POST", "PUT", "PATCH", "DELETE"}:
                    if required_permission(method, path) == UNMAPPED:
                        unmapped.append(f"{method} {path}")
        assert not unmapped, (
            "JSON write routes with no entry in app/auth/policy.py:\n  "
            + "\n  ".join(unmapped)
        )

    def _exempt(self, sentinel):
        return sorted(
            f"{m} {getattr(r, 'path', '')}"
            for r in app.routes
            for m in sorted(getattr(r, "methods", set()) or set())
            if m in {"POST", "PUT", "PATCH", "DELETE"}
            and required_permission(m, getattr(r, "path", "")) == sentinel
        )

    def test_only_the_unsubscribe_page_is_exempt_as_recipient_token(self):
        """ADR-191: the token in the path is the whole credential. A second
        route here would be a second door with no principal behind it."""
        assert self._exempt(RECIPIENT_TOKEN) == ["POST /unsubscribe/{token}"]

    def test_exactly_one_route_is_exempt_as_provider_signed(self):
        """The exemption list is a security boundary. It should be one door,
        and adding a second should require editing this assertion."""
        assert self._exempt(PROVIDER_SIGNED) == ["POST /provider/webhooks/resend"]

    def test_the_public_auth_surface_is_exactly_the_session_routes(self):
        """**Two sentinels, asserted separately, because they are exempt for
        unrelated reasons.**

        This test is why they are separate at all: the JSON session routes were
        first mapped to `PROVIDER_SIGNED`, which made the provider assertion
        above fail — correctly, since it says the signed-callback door is one
        door. A caller this platform cannot issue a credential to, and the door
        every credential comes through, are not the same kind of exemption and
        should not share a list.
        """
        assert self._exempt(PUBLIC_AUTH) == [
            "POST /auth/session",
            "POST /auth/session/request",
            "POST /auth/session/verify",
        ]


class TestAHeldSendIsQueuedNotRefused:
    """ADR-166 point 5 finally meaning what it says (2026-09-19).

    Until the approval surface existed this path answered 403, because storing
    the flag and letting the send through would have shipped something that
    looks like a control and is not. It answers 202 now — "the flow calls an
    action, receives pending approval, and finishes" (ADR-142 §4).

    **The most important test in this class is the escalation one.** Moving the
    flag check below `has_permission` is what stops an integration with no
    `sends.execute` grant from minting a pending send for a human to approve.
    While both answers were 403 the ordering did not matter; the moment one of
    them hands out a queue slot, it does.
    """

    def _pending_rows(self, db):
        from app.approvals.db_models import PendingActionDB

        return db.query(PendingActionDB).filter(
            PendingActionDB.action_key == "send.fire_send_instance",
            PendingActionDB.requested_by_type == "integration",
        ).all()

    def _cleanup(self, db, integration_marker=None):
        """Delete by what this class creates, not by diffing against a snapshot.

        The first version diffed "rows now" against "rows before" — which leaks
        the moment a run fails partway, because the next run's `before` then
        includes the previous run's debris and the diff stops seeing it. One
        leaked row was enough to make a later test hit the duplicate path and
        fail for a reason that had nothing to do with what it tested.

        Rows raised through the API carry a real `requested_by_id`; the seeded
        demo rows use 0 and are deliberately left alone.
        """
        from app.approvals import service as approvals
        from app.approvals.db_models import PendingActionDB
        from app.audit.db_models import AuditEventDB

        db.rollback()
        ids = [
            r.id for r in self._pending_rows(db)
            if r.requested_by_id not in (None, 0)
        ]
        if ids:
            db.query(AuditEventDB).filter(
                AuditEventDB.subject_type == approvals.SUBJECT,
                AuditEventDB.subject_id.in_(ids),
            ).delete(synchronize_session=False)
            db.query(PendingActionDB).filter(
                PendingActionDB.id.in_(ids)
            ).delete(synchronize_session=False)
            db.commit()

    @pytest.fixture
    def draft_send(self, db):
        """A send instance with **no open request already against it**.

        One open request per subject is enforced by a partial unique index, so
        picking an instance that already has one makes every test in this class
        take the duplicate path and assert nothing it means to. The demo seed
        puts requests on several instances, which is exactly the situation a
        test must not be surprised by.
        """
        from app.approvals.db_models import PENDING, PendingActionDB
        from app.delivery.db_models import SendInstanceDB

        db.rollback()
        taken = {
            row.subject_id for row in db.query(PendingActionDB).filter(
                PendingActionDB.action_key == "send.fire_send_instance",
                PendingActionDB.status == PENDING,
            ).all()
        }
        instance = db.query(SendInstanceDB).filter(
            SendInstanceDB.brand_id == auth.ensure_default_brand(db).id,
            SendInstanceDB.id.notin_(taken or {-1}),
        ).order_by(SendInstanceDB.id).first()
        if instance is None:
            pytest.skip("every send instance already has a request waiting")
        return instance

    def test_an_unflagged_integration_gets_a_held_request(self, db, draft_send):
        from app.auth.permissions import SENDS_EXECUTE, VIEW

        before = [r.id for r in self._pending_rows(db)]
        try:
            with machine([VIEW, SENDS_EXECUTE]) as headers:
                response = client.post(
                    f"/delivery/send-instances/{draft_send.id}/send", headers=headers,
                )
                assert response.status_code == 202, response.text
                body = response.json()
                assert body["status"] == "pending_approval"
                assert body["review"].startswith("/ui/approvals/")
                # ADR-142 §4: pending actions expire.
                assert body["expires_at"]

                held = [r for r in self._pending_rows(db) if r.id not in before]
                assert len(held) == 1
                assert held[0].brand_id is not None, (
                    "a brand-less held request is invisible in every inbox"
                )
                assert held[0].requested_by_id is not None
        finally:
            self._cleanup(db)

    def test_an_integration_without_the_grant_mints_nothing(self, db, draft_send):
        """**The escalation test.**

        No `sends.execute` grant at all. Before the reorder this hit the
        unattended-send flag first and would, as a queue, have produced a
        pending send for a human to approve — access the integration was never
        given, arriving through the approval surface.
        """
        from app.auth.permissions import VIEW

        before = [r.id for r in self._pending_rows(db)]
        try:
            with machine([VIEW]) as headers:
                response = client.post(
                    f"/delivery/send-instances/{draft_send.id}/send", headers=headers,
                )
                assert response.status_code == 403, response.text
                assert "sends.execute" in response.json()["detail"]
                assert [r.id for r in self._pending_rows(db)] == before, (
                    "a caller with no grant created a pending send"
                )
        finally:
            self._cleanup(db)

    def test_a_brand_scoped_send_without_the_header_mints_nothing(
        self, db, draft_send
    ):
        """The brand moved above the flag for this: a held request with no
        brand would be invisible in every inbox."""
        from app.auth.permissions import SENDS_EXECUTE, VIEW

        before = [r.id for r in self._pending_rows(db)]
        try:
            with machine([VIEW, SENDS_EXECUTE]) as headers:
                headers.pop("X-Brand")
                response = client.post(
                    f"/delivery/send-instances/{draft_send.id}/send", headers=headers,
                )
                assert response.status_code == 400
                assert [r.id for r in self._pending_rows(db)] == before
        finally:
            self._cleanup(db)

    def test_a_retry_returns_the_same_held_request(self, db, draft_send):
        """An orchestrator that retries must not see an error — the request is
        pending, and saying so keeps the retry idempotent."""
        from app.auth.permissions import SENDS_EXECUTE, VIEW

        before = [r.id for r in self._pending_rows(db)]
        try:
            with machine([VIEW, SENDS_EXECUTE]) as headers:
                first = client.post(
                    f"/delivery/send-instances/{draft_send.id}/send", headers=headers,
                )
                second = client.post(
                    f"/delivery/send-instances/{draft_send.id}/send", headers=headers,
                )
                assert second.status_code == 202
                assert (second.json()["pending_action_id"]
                        == first.json()["pending_action_id"])
                assert len([r for r in self._pending_rows(db)
                            if r.id not in before]) == 1
        finally:
            self._cleanup(db)

    def test_a_flagged_integration_sends_without_being_held(self, db, draft_send):
        """The flag is what changes it, and it must create NO pending row —
        a send that both happens and waits would be the worst of both."""
        from app.auth.db_models import IntegrationDB
        from app.auth.permissions import SENDS_EXECUTE, VIEW

        before = [r.id for r in self._pending_rows(db)]
        try:
            with machine([VIEW, SENDS_EXECUTE]) as headers:
                key_id = headers["Authorization"].split()[1].split(".")[0]
                integration = db.query(IntegrationDB).join(
                    IntegrationCredentialDB,
                    IntegrationCredentialDB.integration_id == IntegrationDB.id,
                ).filter(IntegrationCredentialDB.key_id == key_id).first()
                ints.set_unattended_ceiling(db, integration.id, __import__('app.settings.service', fromlist=['x']).get_max_send_recipients(db))

                response = client.post(
                    f"/delivery/send-instances/{draft_send.id}/send", headers=headers,
                )
                assert response.status_code != 202, (
                    "a flagged integration must not be held"
                )
                assert [r.id for r in self._pending_rows(db)] == before
        finally:
            self._cleanup(db)

    def test_a_route_with_no_approvable_action_is_refused_not_queued(
        self, db, draft_send, monkeypatch
    ):
        """Fail-closed by omission.

        `APPROVABLE_ROUTES` is what grants a route a queue. A route missing from
        it must go back to being refused outright — the behaviour every send had
        before the approval surface existed — rather than reaching the handler
        with nothing to build a request from.

        The mapping is removed for the duration, because every send route in the
        app is currently mapped and there is otherwise no way to reach this
        branch. `delitem` mutates the dict the dependency imported, which is the
        same object.
        """
        from app.auth.permissions import SENDS_EXECUTE, VIEW
        from app.auth.policy import APPROVABLE_ROUTES

        monkeypatch.delitem(
            APPROVABLE_ROUTES, "/delivery/send-instances/{send_instance_id}/send",
        )
        before = [r.id for r in self._pending_rows(db)]
        try:
            with machine([VIEW, SENDS_EXECUTE]) as headers:
                response = client.post(
                    f"/delivery/send-instances/{draft_send.id}/send", headers=headers,
                )
                assert response.status_code == 403, response.text
                assert "cannot be held" in response.json()["detail"]
                assert [r.id for r in self._pending_rows(db)] == before
        finally:
            self._cleanup(db)

    def test_a_machine_is_refused_at_the_approve_route(self, db, draft_send):
        """**Rewritten 2026-09-20, and the rewrite is the point.**

        This used to assert that no such route existed — "the approve route
        lives only on the UI plane" — which was true of the machine plane and
        became wrong for people when ADR-168 put them on it. The property it
        was protecting never changed: a machine may **request** approval
        (ADR-166 point 5) and may never grant it, because one that can approve
        its own held request has defeated the mechanism holding it.

        So the assertion moves from an absence to the property itself, which is
        strictly sharper — an absence stops testing anything the day somebody
        adds the route, and says nothing about *why* it should not be reachable.

        Three things, and the third is the one that matters: the route exists,
        a bearer is refused with a reason that is not about permissions, and
        the held request is still pending afterwards. A refusal that arrives
        after the action ran would satisfy the first two.
        """
        from app.approvals.db_models import PENDING, PendingActionDB
        from app.auth.permissions import SENDS_EXECUTE, VIEW

        try:
            with machine([VIEW, SENDS_EXECUTE]) as headers:
                # Mint a held request the honest way: the machine asks to send.
                queued = client.post(
                    f"/delivery/send-instances/{draft_send.id}/send", headers=headers,
                )
                assert queued.status_code == 202, queued.text
                pending_id = queued.json()["pending_action_id"]

                # ...and is refused when it tries to grant its own request.
                refused = client.post(f"/approvals/{pending_id}/approve", headers=headers)
                assert refused.status_code == 403, refused.text
                detail = refused.json()["detail"]
                assert "may not grant" in detail, detail
                # Not a permission refusal. This credential holds
                # `sends.execute`, which is precisely the permission approving
                # this action requires — so a message sending an operator off
                # to widen a grant would send them to fix something correct.
                assert "permission" not in detail.lower(), detail

                db.rollback()
                row = db.query(PendingActionDB).filter(
                    PendingActionDB.id == pending_id).first()
                assert row.status == PENDING, (
                    f"the action ran before the refusal — status {row.status!r}"
                )

                # The UI plane refuses it too, for its own reason: no session.
                assert client.post(
                    f"/ui/approvals/{pending_id}/approve", headers=headers,
                ).status_code in (401, 403)
        finally:
            self._cleanup(db)


class TestPlanningIsNotFiring:
    """What the ADR-166 point 2 split bought, checked from the machine side.

    This class used to assert that an unflagged integration was REFUSED a send.
    That was true for one day. The approval surface now holds it instead, which
    `TestAHeldSendIsQueuedNotRefused` covers — so the two tests that asserted a
    403 are gone rather than adjusted, because their subject changed rather
    than their expected value.
    """

    def test_planning_is_not_affected_by_the_unattended_flag(self, db):
        """The flag gates firing, not preparing. `sends.plan` reaches nobody,
        so it has nothing to be held for."""
        from app.auth.permissions import SENDS_PLAN, VIEW

        with machine([VIEW, SENDS_PLAN]) as headers:
            response = client.post(
                "/delivery/send-instances", headers=headers, json={},
            )
            assert response.status_code not in (202, 403), response.status_code


class TestRoutesThatMailAPersonAreNotDowngradedByAPrefix:
    """**Three times is a pattern, so this is a control rather than a comment.**

    `app/auth/policy.py` matches by prefix, first match wins, and order is
    semantics with nothing enforcing it. A narrow route that sits *below* a
    broad prefix is silently repriced, and the failure is invisible: the route
    works, the caller is authorised, and the permission asked for is the wrong
    one.

    It has now happened three times:

    * `/delivery/process-due` resolved to `sends.plan` through `/delivery/`
      (2026-09-19) — hours after the ordering hazard was logged;
    * `/campaigns/…/suggest-subject` resolved to `campaigns.manage` through
      `/campaigns` (2026-09-20), pricing a token spend as a structural edit;
    * `/delivery/send-test` would have resolved to `sends.plan` (2026-09-20),
      pricing a real email to a real person as "may prepare a send".

    Each was caught by looking. This asserts the set exactly instead, so the
    fourth is an edit somebody has to justify.
    """

    #: Every route template that can put mail in front of a person.
    #:
    #: `process-due` is on the list because firing due scheduled sends is
    #: sending, whatever the verb in the URL suggests. Approving a held request
    #: is NOT on it: the approve routes are mapped to `view` on purpose and the
    #: real gate is the action's own `approve_permission`, which for the send
    #: action is `sends.execute` — so the property holds there by a different
    #: mechanism, tested separately.
    MAILS_A_PERSON = {
        "/ui/send-instances/{send_instance_id}/send",
        "/ui/deliveries/process-due",
        "/ui/send-test",
        "/delivery/send-instances/{send_instance_id}/send",
        "/delivery/process-due",
        "/delivery/send-test",
        # A test of a variant (task-67) mails one typed address.
        "/delivery/variants/{variant_id}/test",
    }

    #: Mails nobody, and is priced the same on purpose: whoever may start a send
    #: may stop it, and nobody else (ADR-213 point 8).
    STOPS_A_SEND = {"/delivery/send-instances/{send_instance_id}/stop"}

    def test_every_route_that_mails_a_person_is_priced_as_such(self):
        from app.auth.permissions import SENDS_EXECUTE

        wrong = {
            route: required_permission("POST", route)
            for route in self.MAILS_A_PERSON
            if required_permission("POST", route) != SENDS_EXECUTE
        }
        assert not wrong, (
            f"these routes mail a real person and are not priced as "
            f"`sends.execute`: {wrong}. Almost certainly a narrow entry has "
            "drifted below a broad prefix in WRITE_POLICY — order is semantics "
            "in that table and nothing else enforces it."
        )

    def test_the_list_is_every_sends_execute_route_and_no_others(self):
        """The other direction, and it is the half that keeps the list honest.

        A list of routes that mail people is only a control while it is
        complete. If a new `sends.execute` entry appears in the policy table
        and nobody adds it here, this list quietly stops covering the thing it
        exists to cover — so the set is asserted both ways.
        """
        from app.auth.permissions import SENDS_EXECUTE
        from app.auth.policy import WRITE_POLICY

        in_table = {route for route, permission in WRITE_POLICY
                    if permission == SENDS_EXECUTE}
        expected = self.MAILS_A_PERSON | self.STOPS_A_SEND
        assert in_table == expected, (
            f"the policy table and this list disagree: "
            f"{in_table ^ expected}. If a new route genuinely sends "
            "mail, add it here. If it does not, it should not be "
            "`sends.execute`."
        )


class TestTheShellCanReadAndChangeItsBrand:
    """Gap C1, closed 2026-09-20 — the SPA's shell could not work without it.

    `set_session_brand` had no JSON route, so a cookie-authenticated client was
    stuck on whichever brand the session landed on, and every brand-scoped
    screen with it.
    """

    def test_the_session_reports_who_and_where(self, db):
        with signed_in(db) as (cookied, token, csrf):
            response = cookied.get("/auth/session")
            assert response.status_code == 200, response.text
            body = response.json()
            assert body["user"]["email"]
            assert body["brand"]["id"]
            # The brands offered are the ones the user holds a grant on, not
            # every brand that exists. A switcher offering the rest would be a
            # list of other people's brands.
            assert [b["id"] for b in body["brands"]] == [body["brand"]["id"]]

    def test_switching_to_a_brand_you_hold_actually_moves_you(self, db):
        from app.auth.db_models import BrandDB, RoleAssignmentDB, RoleDB
        from app.auth.permissions import ADMIN

        other = BrandDB(key=f"c1-{uuid.uuid4().hex[:8]}", name="Second")
        db.add(other); db.commit(); db.refresh(other)
        try:
            with signed_in(db) as (cookied, token, csrf):
                user = auth.user_for_token(db, token)
                role = db.query(RoleDB).filter(RoleDB.key == ADMIN).first()
                db.add(RoleAssignmentDB(
                    user_id=user.id, role_id=role.id, brand_id=other.id))
                db.commit()

                response = cookied.post(
                    "/auth/session/brand", json={"brand_id": other.id},
                    headers={"X-CSRF-Token": csrf},
                )
                assert response.status_code == 204, response.text
                assert cookied.get("/auth/session").json()["brand"]["id"] == other.id
        finally:
            db.query(RoleAssignmentDB).filter(
                RoleAssignmentDB.brand_id == other.id).delete()
            db.query(BrandDB).filter(BrandDB.id == other.id).delete()
            db.commit()

    def test_a_refused_switch_answers_exactly_like_an_accepted_one(self, db):
        """**The property worth being careful about.**

        A distinct response would tell a signed-in user which brands exist
        beyond their own grants — the enumeration shape ADR-151 point 2 closes
        on the login form, arriving somewhere else. The Jinja route keeps this
        by redirecting unconditionally; this one keeps it by saying nothing.

        So the assertion is not "it refuses" — it is that the refusal is
        *indistinguishable*, and that the working brand did not move.
        """
        with signed_in(db) as (cookied, token, csrf):
            before = cookied.get("/auth/session").json()["brand"]["id"]

            response = cookied.post(
                "/auth/session/brand", json={"brand_id": 999999},
                headers={"X-CSRF-Token": csrf},
            )

            assert response.status_code == 204, response.text
            assert response.content == b"", "a refusal said something an acceptance does not"
            assert cookied.get("/auth/session").json()["brand"]["id"] == before

    def test_a_machine_cannot_switch_a_brand_it_does_not_have(self, db):
        """A bearer credential has no session, so there is nothing to change.
        ADR-166 point 8 has it declare a brand per request instead."""
        from app.auth.permissions import VIEW

        with machine([VIEW]) as headers:
            response = client.post(
                "/auth/session/brand", json={"brand_id": 1}, headers=headers,
            )
            assert response.status_code == 403, response.text
            assert "may not grant" in response.json()["detail"] or "person" in \
                response.json()["detail"].lower()


class TestTheContentFieldsRoute:
    """`GET /content/fields` — ADR-177 point 8, the client is given answers."""

    def test_it_is_not_swallowed_by_the_content_id_route(self, db):
        """FastAPI matches in declaration order, and `/{content_id}` is a
        sibling. Declared after it, this path is read as an id and answers 422.
        A 200 here is the whole assertion; the shape is tested below."""
        with signed_in(db) as (client, _, _):
            response = client.get("/content/fields")

        assert response.status_code == 200, response.text

    def test_it_returns_only_what_a_content_record_can_carry(self, db):
        """The catalogue's fields, not every definition.

        `storage/fields.json` also defines the `cms: false` modules' variables
        — `subject`, `preheader`, `label`, `url`. A content record carrying
        those would hold copy nothing reads, because a static module takes its
        values from `module_data`.
        """
        with signed_in(db) as (client, _, _):
            names = {f["name"] for f in client.get("/content/fields").json()}

        assert "headline_medium" in names and "push_title" in names
        assert not (names & {"subject", "preheader", "label", "url", "text"}), (
            "a field only hand-typed modules read is not a catalogue field"
        )

    def test_each_field_carries_its_definition(self, db):
        with signed_in(db) as (client, _, _):
            fields = {f["name"]: f for f in client.get("/content/fields").json()}

        assert fields["headline_medium"]["concept"] == "headline"
        assert fields["headline_medium"]["size"] == "medium"
        assert fields["headline_medium"]["channel"] == "email"
        assert fields["push_link"]["type"] == "url"
        # The old manifest label, carried as a note until ADR-177's addendum of
        # 2026-10-04 made it the field's label (task-271).
        assert fields["push_title"]["label"] == "Notification title"
        assert fields["push_title"]["note"] is None

    def test_required_is_absent_on_purpose(self, db):
        """It belongs to *(module, field)*.

        One module demands `body_medium` and another never mentions it, so the
        catalogue has no single truth to report — and reporting one would be
        reporting the wrong one. A client asking "must I fill this?" has to name
        a module and ask `GET /modules`.
        """
        with signed_in(db) as (client, _, _):
            fields = client.get("/content/fields").json()

        assert fields and all("required" not in f for f in fields)

    def test_the_names_agree_with_the_merge_groups(self, db):
        """The route and the PATCH authority must describe one catalogue.

        If they drift, a client offers a field it may then not clear — which is
        how push copy gets erased, from the other direction.
        """
        from app.content.service import content_field_groups

        with signed_in(db) as (client, _, _):
            fields = client.get("/content/fields").json()

        by_channel: dict[str, set[str]] = {}
        for field in fields:
            by_channel.setdefault(field["channel"], set()).add(field["name"])

        assert by_channel == {
            channel: set(names) for channel, names in content_field_groups().items()
        }
