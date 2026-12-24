"""System mail is a file, sent by the platform and recorded (ADR-204, task-436)."""
import uuid

import pytest

from app.audit import service as audit
from app.audit.db_models import AuditEventDB
from app.auth import service as auth
from app.auth.db_models import UserDB
from app.database import SessionLocal
from app.product import PRODUCT_NAME
from app.system_mail import service as system_mail

CODE = "314159"


@pytest.fixture
def db():
    session = SessionLocal()
    yield session
    session.close()


@pytest.fixture
def operator(db):
    """An account on a domain that is really mailed; the provider is a fake."""
    user = UserDB(email=f"operator-{uuid.uuid4().hex[:10]}@company.de")
    db.add(user)
    db.commit()
    yield user
    db.query(AuditEventDB).filter_by(subject_type="user", subject_id=user.id).delete()
    db.query(UserDB).filter_by(id=user.id).delete()
    db.commit()


@pytest.fixture
def provider(monkeypatch):
    """Stands in for the real provider and keeps what it was handed."""
    from app.delivery.providers import factory
    from app.delivery.providers.base import SendResult

    class Provider:
        def __init__(self):
            self.handed, self.answer = [], SendResult(success=True, provider_message_id="pm-1")

        def send(self, address, artifact):
            self.handed.append((address, artifact))
            return self.answer

    fake = Provider()
    monkeypatch.setattr(factory, "get_provider", lambda *a, **k: fake)
    monkeypatch.setenv("SYSTEM_MAIL_PROVIDER", "resend")
    monkeypatch.delenv("AUTH_DEV_SHOW_CODE", raising=False)
    return fake


def entries(db, user):
    db.expire_all()
    return db.query(AuditEventDB).filter_by(subject_type="user", subject_id=user.id).all()


def test_the_sign_in_mail_says_whose_code_it_is_and_what_to_do(provider, operator):
    assert auth.deliver_code(operator.email, CODE) is auth.CodeDelivery.sent

    [(address, mail)] = provider.handed
    assert address == {"email": operator.email}
    assert mail.envelope["subject"] == f"Your sign-in code for {PRODUCT_NAME}"
    assert PRODUCT_NAME in mail.body
    assert CODE in mail.body
    assert f"expires in {auth.CODE_TTL_MINUTES} minutes" in mail.body
    assert "If you did not try to sign in" in mail.body
    assert "{#" not in mail.body and "ADR-" not in mail.body


def test_the_code_is_not_in_the_subject_and_the_mail_has_no_link(provider, operator):
    auth.deliver_code(operator.email, CODE)
    [(_, mail)] = provider.handed
    assert CODE not in mail.envelope["subject"]
    assert "href" not in mail.body and "http" not in mail.body


def test_a_name_with_special_characters_reads_right_in_subject_and_body(monkeypatch):
    monkeypatch.setattr(system_mail, "PRODUCT_NAME", "Mails & <More>")
    mail = system_mail.compose("sign_in_code", code=CODE, minutes=10)
    assert mail.envelope["subject"] == "Your sign-in code for Mails & <More>"
    assert "Mails &amp; &lt;More&gt;" in mail.body


@pytest.mark.parametrize("values", [{"code": CODE}, {"minutes": 10}])
def test_a_forgotten_value_is_an_error_not_a_mail_with_a_hole(values):
    with pytest.raises(Exception, match="is undefined"):
        system_mail.compose("sign_in_code", **values)


def test_a_missing_template_is_a_failed_delivery_that_discloses_nothing(
    db, provider, operator, monkeypatch, tmp_path, caplog,
):
    from jinja2 import FileSystemLoader

    monkeypatch.setattr(system_mail._templates, "loader", FileSystemLoader(tmp_path))
    if system_mail._templates.cache is not None:
        system_mail._templates.cache.clear()

    assert auth.deliver_code(operator.email, CODE) is auth.CodeDelivery.failed
    assert provider.handed == []
    assert CODE not in caplog.text
    assert [e.action for e in entries(db, operator)] == [audit.SYSTEM_MAIL_FAILED]


@pytest.mark.parametrize(("accepted", "outcome", "action"), [
    (True, auth.CodeDelivery.sent, audit.SYSTEM_MAIL_SENT),
    (False, auth.CodeDelivery.failed, audit.SYSTEM_MAIL_FAILED),
])
def test_each_attempt_is_recorded_once_without_the_code(db, provider, operator, accepted, outcome, action):
    provider.answer = provider.answer.model_copy(update={"success": accepted, "message": "no"})
    assert auth.deliver_code(operator.email, CODE) is outcome

    [entry] = entries(db, operator)
    assert entry.action == action
    assert (entry.actor_type, entry.actor_id) == (audit.ACTOR_SYSTEM, None)
    # Exactly this: neither the code nor the address.
    assert entry.detail == {"mail": "sign_in_code"}


def test_the_dev_path_sends_nothing_and_records_nothing(db, provider, operator, monkeypatch):
    monkeypatch.setenv("SYSTEM_MAIL_PROVIDER", "mock")
    assert auth.deliver_code(operator.email, CODE) is auth.CodeDelivery.dev_not_attempted
    assert provider.handed == [] and entries(db, operator) == []


def test_a_log_that_cannot_be_written_does_not_undo_a_sent_mail(provider, operator, monkeypatch):
    def refuse(*args, **kwargs):
        raise RuntimeError("the database is gone")

    monkeypatch.setattr(audit, "record", refuse)
    assert auth.deliver_code(operator.email, CODE) is auth.CodeDelivery.sent
