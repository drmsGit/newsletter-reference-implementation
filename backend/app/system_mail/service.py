"""System mail: what the platform writes to its own operators (ADR-204).

One file per mail and language in `templates/`, named `<mail>.<language>.html`,
with a `subject` and a `body` block. The files are the only place the text
lives: managers cannot edit it, because these mails decide who gets in. They
sit outside `app/templates`, the old server-rendered pages, so retiring those
does not take a sign-in mail with them.

Adding a mail is a new file here and a call to `compose`. Adding a language is
one more file per mail, plus whatever chooses it: today everything is English,
like the manager app.
"""
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, StrictUndefined
from markupsafe import Markup

from app.product import PRODUCT_NAME
from app.rendering.renderers.base import RenderedArtifact

#: Strict, so a value the caller forgot is an error and not a mail with a hole
#: where the code should be.
_templates = Environment(
    loader=FileSystemLoader(Path(__file__).parent / "templates"),
    autoescape=True,
    undefined=StrictUndefined,
)


def compose(mail: str, *, language: str = "en", **values) -> RenderedArtifact:
    """The mail, ready for a provider. Raises when the file is missing or a
    value it uses was not given; the caller decides what a failure means."""
    template = _templates.get_template(f"{mail}.{language}.html")
    context = template.new_context({"product_name": PRODUCT_NAME, **values})
    subject = "".join(template.blocks["subject"](context))
    return RenderedArtifact.email(
        # A subject is plain text on one line, so the escaping is undone.
        subject=" ".join(Markup(subject).unescape().split()),
        html="".join(template.blocks["body"](context)).strip(),
    )
