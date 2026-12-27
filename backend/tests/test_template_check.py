"""A mail is shared only if its templates show a personal text and decide
nothing by it (task-452). No test value can prove that, so the structure is read."""
import pytest

from app.rendering import service as rendering
from app.rendering.shared_mail import SharedMails
from app.rendering.template_check import CLOSE, OPEN, DecidesByPersonalText, require_only_shown
from tests.test_shared_mail import _frame, _mail

PLACE = f"Hello {OPEN}0{CLOSE}"


def _shares(source, **values) -> bool:
    try:
        require_only_shown(source, values or {"title": PLACE, "other": "x"})
    except DecidesByPersonalText:
        return False
    return True


@pytest.mark.parametrize("source", [
    "<p>{{ title }}</p>",
    "{% if title %}<p>{{ title }}</p>{% endif %}",
    "{% if title and other %}{{ title }}{% elif not title %}-{% endif %}",
    "{{ title or other }}{{ title if other == 'x' else other }}{{ title | safe }}{{ title | e }}",
    "{% if title is defined %}{{ title }}{% endif %}",
    "{% set t = title %}{% with u = t %}{{ u }}{% endwith %}",
    # Decided by a text that is not personal.
    "{% if other == 'x' %}{{ title }}{% endif %}{{ other | upper }}{% for l in other %}{{ l }}{% endfor %}",
])
def test_a_text_that_is_only_shown_can_be_filled_in(source):
    assert _shares(source)


@pytest.mark.parametrize("source", [
    "{% if title == 'Anna' %}x{% endif %}",
    "{% if other %}{% if 'Anna' in title %}x{% endif %}{% endif %}",
    "{% if not (other and title != 'Anna') %}x{% endif %}",
    "{% if title | length > 20 %}x{% endif %}",
    "{% if title.startswith('A') %}x{% endif %}",
    "{% if title is equalto 'Anna' %}x{% endif %}",
    "{{ title | upper }}", "{{ title | truncate(10) | safe }}", "{{ title[0] }}", "{{ title ~ other }}",
    "{{ other if title == 'Anna' else '' }}",
    "{{ other | replace('x', title) }}",
    "{% for letter in title %}{{ letter }}{% endfor %}",
    "{% set t = title %}{% if t == 'Anna' %}x{% endif %}",
    "{% with t = title %}{% with u = t %}{% if u == 'Anna' %}x{% endif %}{% endwith %}{% endwith %}",
    "{% set s = namespace() %}{% set s.t = title %}{% if s.t == 'Anna' %}x{% endif %}",
    "{% set s = namespace() %}{% set r = namespace() %}{% for i in other %}{% if s.t == 'Anna' %}x{% endif %}"
    "{% set s.t = r.t %}{% set r.t = title %}{% endfor %}",
    "{% set is_anna = title == 'Anna' %}{% if is_anna %}x{% endif %}",
    "{% set t %}{{ title }}{% endset %}{{ t | length }}",
    "{% filter upper %}{{ title }}{% endfilter %}",
    "{% macro m(t) %}{{ t | upper }}{% endmacro %}{{ m(title) }}",
])
def test_a_text_that_decides_something_cannot(source):
    assert not _shares(source)
    assert _shares(source, title="Anna", other="x"), "a mail built for one person is never refused"


def test_the_two_sides_of_a_pair_are_looked_into():
    sides = {"left": {"title": "x"}, "right": {"title": PLACE}}
    assert _shares("{% with t = right.title %}{% if t %}{{ t }}{% endif %}{% endwith %}{{ right['title'] }}", **sides)
    assert _shares("{% if left.title == 'x' %}{{ right.title }}{% endif %}", **sides)
    assert not _shares("{% with t = right.title %}{% if t == 'Anna' %}x{% endif %}{% endwith %}", **sides)


def test_a_condition_on_an_ordinary_field_does_not_make_a_send_slow(monkeypatch):
    template = "{% if button_label == 'Go' %}<b>Go</b>{% endif %}<p>{{ headline_medium }}</p>"
    frame, mails = _frame(["single_text"], text="{{name}}"), SharedMails("email")
    frame["modules"][0]["variables"]["button_label"] = "Go"
    monkeypatch.setattr(rendering, "get_template_html", lambda channel, name: template)
    for name in ("Anna", "Ben", "Cleo"):
        assert _mail(frame, name, mails) == _mail(frame, name)
    assert mails.shared == 1


@pytest.mark.parametrize("where", ["column", "footer"])
def test_the_pair_and_the_legal_footer_are_checked_too(monkeypatch, where):
    """They have templates of their own, which a company may change as well."""
    names, added = (["column", "column"], "{% if left.headline_medium == 'Anna' %}ONLY{% endif %}") if where == "column" \
        else (["single_text"], "{% if unsubscribe_url and 'Anna' in unsubscribe_url %}ONLY{% endif %}")
    real = rendering._template
    marker = rendering._PAIR_SPLIT if where == "column" else "unsubscribe_unlinked"
    checked = rendering.require_only_shown

    def changed(source):
        return added + source if marker in source else source
    monkeypatch.setattr(rendering, "_template", lambda source: real(changed(source)))
    monkeypatch.setattr(rendering, "require_only_shown", lambda source, values: checked(changed(source), values))
    frame, mails = _frame(names, text="{{name}}"), SharedMails("email")

    def mail(name, kept=None):
        return _mail(frame, name, kept, url=f"https://m.example/u/{name}")
    for name in ("Ben", "Cleo", "Anna"):
        assert mail(name, mails) == mail(name)
    assert "ONLY" in mail("Anna")[0]
    assert "ONLY" not in mail("Ben")[0]
    assert mails.shared == 0
