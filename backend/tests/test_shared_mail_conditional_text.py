"""A shared email must preserve a custom template's conditional text."""

from app.rendering import service as rendering
from app.rendering.shared_mail import SharedMails
from tests import test_shared_mail as fixtures


def test_a_custom_template_keeps_text_selected_by_a_personal_value(monkeypatch):
    frame = fixtures._frame(["single_text"], text="{{name}}")
    template = (
        "{% if headline_medium == 'Mitglied' %}<p>Nur für Mitglieder</p>{% endif %}"
        "<p>{{ headline_medium }}</p>"
    )
    monkeypatch.setattr(rendering, "get_template_html", lambda channel, name: template)
    mails = SharedMails("email")

    for name in ("Anna", "Ben"):
        assert fixtures._mail(frame, name, mails) == fixtures._mail(frame, name)

    ordinary = fixtures._mail(frame, "Mitglied")
    assert "Nur für Mitglieder" in ordinary[0]
    assert fixtures._mail(frame, "Mitglied", mails) == ordinary
