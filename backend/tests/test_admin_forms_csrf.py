"""The old user and role forms refuse a post without a CSRF token.

Goes with those forms (task-440). The integration screen this file once tested
is React over `test_integrations_api.py`.
"""
import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.auth import service as auth
from app.database import SessionLocal
from main import app

TAG = "admincsrf"


@pytest.fixture
def db():
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


def _signed_in(db, role_key):
    user = auth.create_user(
        db, email=f"{TAG}-{uuid.uuid4().hex[:8]}@example.invalid", role_key=role_key,
    )
    token = auth.create_session(db, user)
    client = TestClient(app, follow_redirects=False, raise_server_exceptions=False)
    client.cookies.set(auth.SESSION_COOKIE, token)
    return client, user


# Everything that points at a user, in the order the foreign keys demand.
# Kept as one list because a cleanup that misses a table fails only when some
# test happens to create that row — which is exactly the case a mutation run
# produces, since a mutation that disables a guard makes the refused action
# SUCCEED and leave data behind.
_USER_REFERENCES = ("login_codes", "auth_sessions", "role_assignments")


def _purge_users(db, where_sql, params):
    db.rollback()
    subquery = f"(SELECT id FROM users WHERE {where_sql})"
    for table in _USER_REFERENCES:
        db.execute(text(f"DELETE FROM {table} WHERE user_id IN {subquery}"), params)
    db.execute(text(
        f"UPDATE integrations SET created_by_user_id = NULL "
        f"WHERE created_by_user_id IN {subquery}"), params)
    db.execute(text(f"DELETE FROM users WHERE {where_sql}"), params)
    db.commit()


def _cleanup_user(db, user):
    _purge_users(db, "id = :u", {"u": user.id})


class TestCsrfNowCoversTheAdminForms:
    """Found while building the integration screen, and fixed with it.

    `enforce_csrf` was wired onto the frontend router alone, so the thirteen
    user- and role-administration forms in `auth_router` — the most privileged
    in the system — were the only ones with no CSRF protection, while launch
    gate 4 recorded "CSRF on all 62 forms".
    """

    def test_a_user_admin_post_without_a_token_is_refused(self, db):
        client, user = _signed_in(db, "admin")
        try:
            response = client.post("/ui/users", data={
                "email": f"{TAG}-csrf-{uuid.uuid4().hex[:6]}@example.invalid",
                "role_key": "viewer",
            })
            assert response.status_code == 403
        finally:
            # FK order, and it matters more than it looks: a mutation run that
            # switches this guard off makes the POST SUCCEED, which creates a
            # real user with a role assignment. The cleanup has to survive the
            # case the test exists to detect.
            # A mutation run that switches this guard off makes the POST
            # SUCCEED, which creates a real user with a role assignment. The
            # cleanup has to survive the case the test exists to detect.
            _purge_users(db, "email LIKE :p", {"p": f"{TAG}-csrf-%"})
            _cleanup_user(db, user)

    def test_signing_in_still_works_without_a_session(self):
        """`enforce_csrf` skips a request with no session cookie, which is what
        an anonymous sign-in POST is. Guarding the router must not lock the
        front door."""
        anonymous = TestClient(app, follow_redirects=False,
                               raise_server_exceptions=False)
        response = anonymous.post("/ui/login", data={"email": "nobody@example.invalid"})
        assert response.status_code != 403
