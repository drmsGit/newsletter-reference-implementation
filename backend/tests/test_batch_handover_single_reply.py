"""An unreadable reply cannot confirm a single mail handover."""

from tests import test_batch_handover as fixtures


def test_a_success_status_without_a_readable_reply_does_not_confirm_a_single_mail(monkeypatch):
    provider, calls = fixtures._resend(monkeypatch, fixtures.Answer(200))
    [mail] = fixtures._mails(1)

    result = provider.send(mail.address, mail.artifact)

    assert len(calls) == 1
    assert (result.success, result.uncertain, result.provider_message_id) == (False, True, None)
