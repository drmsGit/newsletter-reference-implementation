"""`GET /health` says up or down and nothing else (task-347.1).

Docker's health check and the outside uptime monitor call it without a
session, so it sits outside every guarded router; anyone can reach it, so it
must not say more than whether the app and its database answer.
"""
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError

import main
from main import app


def test_up_when_the_database_answers():
    response = TestClient(app).get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_down_when_the_database_does_not(monkeypatch):
    def refuse():
        raise OperationalError("SELECT 1", {}, Exception("connection refused"))

    monkeypatch.setattr(main.engine, "connect", refuse)
    response = TestClient(app).get("/health")

    assert response.status_code == 503
    assert response.json() == {"status": "unavailable"}


def test_reachable_without_a_session_and_on_a_fresh_client():
    client = TestClient(app)
    response = client.get("/health", follow_redirects=False)

    assert response.status_code == 200
    assert "set-cookie" not in {k.lower() for k in response.headers}


def test_not_in_the_api_description():
    assert "/health" not in TestClient(app).get("/openapi.json").json()["paths"]


def test_down_when_the_database_connects_but_cannot_answer(monkeypatch):
    """A database still starting up accepts the connection and fails the
    query; that is down too."""
    class Silent:
        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

        def execute(self, statement):
            raise OperationalError(str(statement), {}, Exception("the database system is starting up"))

    monkeypatch.setattr(main.engine, "connect", lambda: Silent())
    response = TestClient(app).get("/health")

    assert response.status_code == 503
    assert response.json() == {"status": "unavailable"}
