"""Each distinct mail is built once and filled in per person (task-127.8).

A million people do not get a million different mails: how many there are
depends on the content picked. The personal parts, the entries (ADR-199) and
the unsubscribe link (ADR-191), are filled into a finished version, and the
result must be byte for byte the mail built the old way, because its hash is
the record of what was sent (ADR-183).
"""
import copy

import pytest

import app.delivery.service as delivery
from app.brand_profiles.structure import profile_structure
from app.delivery.db_models import DeliveryExecutionDB
from app.delivery.providers import mock as mock_module
from app.delivery.service import reconstruct_delivery
from app.modules import registry
from app.modules.registry import list_manifests
from app.rendering import service as rendering
from app.rendering import shared_mail
from app.rendering.frame import render_frame
from app.rendering.shared_mail import SharedMails
from tests.test_personalised_rendering import db, setup, world  # noqa: F401

NAMES = ("greeting", "name")
AWKWARD = [
    "Anna", "O'Brien", 'The "Boss"', "Tom & Jerry", "<b>x</b>", "a\xa0b", "Zoë 李 😀", "&amp; already", "{{name}}",
    "a\nb", "a\rb", "a\x00b", "a\x0cb", "", "  ", 'href="https://evil.example"', "\\1", "\ue0000\ue001", "\ue000u\ue001",
]
EMAIL_MODULES = [m.name for m in list_manifests("email")]


def _frame(names, text="Hello {{greeting}}, **{{ name }}** & co"):
    """An email frame holding these modules, each text field personalised."""
    manifests = {m.name: m for m in list_manifests("email")}
    profile = {f.name: "#112233" if "colour" in f.name else "Text" for f in profile_structure()}
    profile.update(menu_links="A | https://a.example/x", footer_links="B | https://b.example/y",
                   logo="https://i.example/l.png")
    return {
        "frame_version": 4, "variant_id": 1, "channel": "email", "templates_fingerprint": "x",
        "envelope": {"subject": "Hi {{name}}", "preheader": "P"},
        "modules": [{
            "module_id": i, "module_type": name, "position": i, "kind": "content", "content_record_id": 7,
            "content_version_id": 1, "hidden_fields": [],
            "variables": {v.name: text if v.type in ("text", "richtext") else "https://example.com/a?b=1&c=2"
                          for v in manifests[name].variables},
        } for i, name in enumerate(names, start=1)],
        "expressions": {"language": "en", "entries": {n: {"cases": [], "fallback": "x"} for n in NAMES}},
        "brand_profile": {"id": 1, "name": "p", "language": "en", "kind": "marketing", "values": profile},
        "link_params": [["utm_source", "x"]],
    }


def _mail(frame, value, mails=None, *, url="https://m.example/u/tok_-1?a=1&b=2", name=None):
    artifact, _ = render_frame(None, frame, None, picks=[], mails=mails,
                               unsubscribe={"url": url, "brand": "B"} if url else None,
                               personal={"greeting": value, "name": value if name is None else name})
    return artifact.body, artifact.envelope, artifact.personal, artifact.personal_missing


def _builds(monkeypatch):
    calls = []
    real = rendering.email_document

    def spy(*args, **kwargs):
        calls.append(1)
        return real(*args, **kwargs)
    monkeypatch.setattr(rendering, "email_document", spy)
    return calls


# --- the same mail ----------------------------------------------------------------------

@pytest.mark.parametrize("names", [[n] for n in EMAIL_MODULES] + [EMAIL_MODULES, ["column", "column"]],
                         ids=lambda names: "+".join(names) if len(names) < 3 else "all")
def test_a_filled_in_mail_is_the_mail_built_the_old_way(names):
    frame, mails = _frame(names), SharedMails("email")
    for value in ["Warm", "Up"] + AWKWARD:
        assert _mail(frame, value, mails) == _mail(frame, value), repr(value)
    assert mails.shared == 1, "nothing was shared, so nothing was tested"


def test_a_field_that_is_only_an_empty_value_is_hidden_as_before():
    """A template leaves an empty field out, with the space around it."""
    frame, mails = _frame(["single_text", "hero"], text="{{name}}"), SharedMails("email")
    for value in ["Anna", "Ben", "", "Cleo"]:
        assert _mail(frame, value, mails) == _mail(frame, value), repr(value)
    assert mails.shared == 1


def test_two_values_and_the_link_keep_their_own_places():
    frame, mails = _frame(["single_text"]), SharedMails("email")
    for greeting, name, url in [("A", "B", "https://m.example/1"), ("C", "D", "https://m.example/2"),
                                ("E", "F", "https://m.example/3")]:
        filled = _mail(frame, greeting, mails, name=name, url=url)
        assert filled == _mail(frame, greeting, name=name, url=url)
        assert f"Hello {greeting}, " in filled[0] and f'href="{url}"' in filled[0]


def test_a_mail_without_a_link_is_its_own_version():
    frame, mails = _frame(["cta"]), SharedMails("email")
    for url in ["https://m.example/1", None] * 3:
        assert _mail(frame, "Anna", mails, url=url) == _mail(frame, "Anna", url=url)
    assert mails.shared == 2


def test_the_link_is_part_of_the_version_whatever_the_caller_says():
    mails = SharedMails("email")

    def build(entries, url):
        return f'<a href="{url}">Leave</a>'.replace("&", "&amp;") if url else "no link"
    for url in ["https://m.example/1", None] * 3:
        assert mails.body("the same content", None, url, build) == build(None, url)


def test_content_and_look_make_a_version_of_their_own():
    mails, one = SharedMails("email"), _frame(["cta"])
    other = _frame(["cta"], text="Bye {{name}}")
    look = copy.deepcopy(one)
    look["brand_profile"]["values"]["legal_company_name"] = "Someone else"
    for frame in (one, other, look) * 3:
        assert _mail(frame, "Anna", mails) == _mail(frame, "Anna")
    assert mails.shared == 3


# --- when a version may not be shared ---------------------------------------------------

@pytest.mark.parametrize("template", [
    '<div title="{{ headline_medium }}">x</div>',
    "<!-- {{ headline_medium }} -->",
    "<p>{{ headline_medium | upper }}</p>",
    "<p>{{ headline_medium | truncate(4) }}</p>",
])
def test_a_template_that_does_more_with_a_name_is_built_per_person(monkeypatch, template):
    frame, mails = _frame(["single_text"], text="{{name}}"), SharedMails("email")
    monkeypatch.setattr(rendering, "get_template_html", lambda channel, name: template)
    for value in ["Anna", "Ben", 'The "Boss" & <co>', "O'Brien"]:
        assert _mail(frame, value, mails) == _mail(frame, value)
    assert mails.shared == 0


@pytest.mark.parametrize("number", [0, 99])
def test_a_placeholder_character_in_the_content_is_never_taken_for_ours(number):
    frame, mails = _frame(["single_text"], text=f"\ue000{number}\ue001 {{{{name}}}}"), SharedMails("email")
    for value in ["Anna", "Ben", "Cleo"]:
        assert _mail(frame, value, mails) == _mail(frame, value)
    assert mails.shared == 0


# --- how many are built -----------------------------------------------------------------

def test_the_number_of_builds_follows_the_versions(monkeypatch):
    frame, mails = _frame(["cta"]), SharedMails("email")
    calls = _builds(monkeypatch)
    _mail(frame, "Anna", mails)
    assert len(calls) == 1, "a version used once costs no more than before"
    for number in range(50):
        _mail(frame, f"Person {number}", mails)
    assert len(calls) == 3, "the version, and its check, on the second person"


def test_the_kept_versions_have_a_limit(monkeypatch):
    monkeypatch.setattr(shared_mail, "KEPT_VERSIONS", 2)
    mails = SharedMails("email")
    frames = [_frame(["cta"], text=f"{n} {{{{name}}}}") for n in range(5)]
    for _ in range(3):
        for frame in frames:
            assert _mail(frame, "Anna", mails) == _mail(frame, "Anna")
    assert mails.shared == 2
    calls = _builds(monkeypatch)
    _mail(frames[4], "Anna", mails)
    assert len(calls) == 1, "past the limit a mail costs what it did before"


# --- in a send --------------------------------------------------------------------------

def _people(setup, count):  # noqa: F811
    names = ["Anna", "O'Brien", "Tom & Jerry", "<b>Eve</b>", "Zoë"]
    return [setup["person"]("female", f"{names[i % 5]}{i}", f"Last{i}", picks=True) for i in range(count)]


def test_a_send_gives_everyone_their_own_mail_and_it_still_rebuilds(db, world, setup, monkeypatch):  # noqa: F811
    handed_over = {}
    real = mock_module.MockProvider.send

    def keep(self, address, artifact):
        handed_over[address["email"]] = (artifact.body, dict(artifact.envelope))
        return real(self, address, artifact)
    monkeypatch.setattr(mock_module.MockProvider, "send", keep)
    calls = _builds(monkeypatch)
    people = _people(setup, 6)
    send, rows = world["send"](setup["variant"], people)
    assert {status for status, _ in rows.values()} == {"sent"}
    assert len(calls) <= 5, "one version: built for the first person, then once with its check, plus the snapshot's"

    bodies = [body for body, _ in handed_over.values()]
    assert len(bodies) == 6 and not any("\ue000" in body or "{{" in body for body in bodies)
    links = [envelope["list_unsubscribe"] for _, envelope in handed_over.values()]
    assert len(set(links)) == 6
    for body, envelope in handed_over.values():
        assert [link for link in links if link in body] == [envelope["list_unsubscribe"]], "someone else's link"
    for person in people:
        execution = db.query(DeliveryExecutionDB).filter_by(send_instance_id=send.id, recipient_id=person.id).one()
        # The rebuild never uses shared versions, so this compares both ways.
        rebuilt = reconstruct_delivery(db, execution.id, brand_id=setup["brand"].id)
        assert rebuilt["hash_matches"] is True, person.first_name
        assert rebuilt["body"] in bodies
        assert execution.delivery_record["personal"] == {
            name: setup["says"](name, person) for name in ("salutation_formal", "salutation_informal")}


def test_a_missing_entry_still_excludes_everyone_whose_pick_uses_it(db, world, setup):  # noqa: F811
    from app.content.db_models import ContentVersionDB

    version = db.query(ContentVersionDB).filter_by(content_record_id=world["made"]["records"][0]).order_by(
        ContentVersionDB.version_number.desc()).first()
    original = version.content
    version.content = {**original, "headline_medium": "{{no_such_entry}} picked"}
    db.commit()
    try:
        _, rows = world["send"](setup["variant"], _people(setup, 4))
    finally:
        version.content = original
        db.commit()
    assert {status for status, _ in rows.values()} == {"excluded"}
    assert all("{{no_such_entry}}" in reason for _, reason in rows.values())
    assert world["delivered"] == []


@pytest.mark.usefixtures("one_mail_per_call")
def test_a_template_changed_during_a_send_counts_from_the_next_group(world, setup, monkeypatch):  # noqa: F811
    monkeypatch.setattr(delivery, "SEND_GROUP", 3)
    state = {"print": "one", "text": ""}
    real = registry.get_template_html
    monkeypatch.setattr(rendering, "get_template_html", lambda c, n: real(c, n) + state["text"])
    monkeypatch.setattr(shared_mail, "templates_fingerprint", lambda channel: state["print"])
    bodies = []
    send = mock_module.MockProvider.send

    def change(self, address, artifact):
        bodies.append(artifact.body)
        if len(bodies) == 3:
            state.update(print="two", text="<p>new layout</p>")
        return send(self, address, artifact)
    monkeypatch.setattr(mock_module.MockProvider, "send", change)
    world["send"](setup["variant"], _people(setup, 6))
    assert ["new layout" in body for body in bodies] == [False] * 3 + [True] * 3
