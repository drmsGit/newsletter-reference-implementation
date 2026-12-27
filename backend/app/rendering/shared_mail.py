"""Each distinct mail of a send built once, and filled in per person (task-127.8).

How many different mails a send has depends on the content picked, not on how
many people receive it. Building one, above all moving the CSS into every
element, takes milliseconds; filling a finished one in takes a fraction of
that. So a send keeps the versions it has built, with placeholders where the
person's entries (ADR-199) and unsubscribe link (ADR-191) go.

**A filled-in mail is byte for byte the mail built for that person alone**: its
hash is the record of what was sent (ADR-183), and the rebuild of a delivery
never comes through here. That holds for a value standing in the text of the
document. A template may do more with a value, put it in an attribute, a
comment or a filter, and a company adds its own templates. So every version
proves itself before it is used: filled in with an awkward test value it has to
equal the same mail built the ordinary way, or it is never shared. A template
that decides something by a personal text, a condition on what it says or how
long it is, could pass that proof, so its structure is checked as well
(`template_check.py`).
"""
import hashlib
import json
import logging
import re

from app.rendering.frame import templates_fingerprint
from app.rendering.template_check import CLOSE as _CLOSE, OPEN as _OPEN, DecidesByPersonalText

logger = logging.getLogger(__name__)

#: How many versions one send keeps, about 30 MB of ordinary mails. When full,
#: further versions are built per person as before. None is dropped for
#: another: with more versions than fit, that would build each again and again.
KEPT_VERSIONS = 500
#: How many versions seen once are remembered, a hash each.
KNOWN_VERSIONS = 100_000

_PLACE = re.compile(f"{_OPEN}([0-9]+){_CLOSE}")
#: An HTML parser drops or changes these, so a value holding one is not filled in.
_CONTROL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f-\x9f]")
_PROBE = "'\"&<b>\xa0é;"
_PROBE_URL = "https://probe.example/?a=1&b='2'"


def _written(value: str) -> str:
    """A value as the CSS inliner writes it into the text of a document."""
    return (value.replace("&", "&amp;").replace("\xa0", "&nbsp;")
            .replace("<", "&lt;").replace(">", "&gt;"))


class _Version:
    """One finished mail, cut at its placeholders."""

    def __init__(self, body: str, used: set[str], missing: set[str]):
        pieces = _PLACE.split(body)
        self.texts, self.places = pieces[::2], [int(p) for p in pieces[1::2]]
        self.used, self.missing = used, missing

    def filled(self, values: list[str]) -> str:
        written = [_written(value) for value in values]
        out = [self.texts[0]]
        for place, text in zip(self.places, self.texts[1:]):
            out += (written[place], text)
        return "".join(out)


class SharedMails:
    """The versions one run of a send has built. One per run: it is not shared
    between sends or processes."""

    def __init__(self, channel: str):
        self.channel = channel
        self._layout: str | None = None
        self._known: set[str] = set()
        self._versions: dict[str, _Version | None] = {}

    @property
    def shared(self) -> int:
        return sum(1 for version in self._versions.values() if version is not None)

    def begin_group(self) -> None:
        """Called for every group of people: a changed template or manifest
        makes every version kept so far an old one."""
        layout = templates_fingerprint(self.channel)
        if layout != self._layout:
            self._layout = layout
            self._known.clear()
            self._versions.clear()

    def body(self, content, entries, url: str | None, build) -> str:
        """This person's mail.

        `content` is everything that decides the mail apart from the person;
        `entries` their `Personal` (None for a frame without entries), `url`
        their unsubscribe link; `build(entries, url)` builds a mail whole."""
        names = sorted(entries.values) if entries is not None else []
        values = [entries.values[name] for name in names] + ([url] if url else [])
        text = json.dumps([content, names, bool(url)], sort_keys=True, default=str, ensure_ascii=False)
        key = hashlib.sha256(text.encode("utf-8", "surrogatepass")).hexdigest()

        if key not in self._versions:
            if key not in self._known:
                # Seen for the first time: many versions are never needed twice.
                if len(self._known) < KNOWN_VERSIONS:
                    self._known.add(key)
                return build(entries, url)
            if len(self._versions) >= KEPT_VERSIONS:
                return build(entries, url)
            self._versions[key] = None if _OPEN in text else self._proven(names, entries, url, build)

        version = self._versions[key]
        if version is None or '"' in (url or "") or any(not v or _CONTROL.search(v) for v in values):
            return build(entries, url)
        if entries is not None:
            entries.used |= version.used
            entries.missing |= version.missing
        return version.filled(values)

    def _proven(self, names: list[str], entries, url: str | None, build) -> _Version | None:
        def made(values: list[str], link: str):
            stand_in = type(entries)(dict(zip(names, values))) if entries is not None else None
            return build(stand_in, link if url else None), stand_in

        places = [f"{_OPEN}{n}{_CLOSE}" for n in range(len(names) + 1)]
        try:
            body, stand_in = made(places[:-1], places[-1])
        except DecidesByPersonalText:
            return self._not_shared()
        version = _Version(body, stand_in.used if stand_in else set(), stand_in.missing if stand_in else set())
        probes = [f"{n}{_PROBE}" for n in range(len(names))]
        expected, _ = made(probes, _PROBE_URL)
        if version.filled(probes + [_PROBE_URL]) == expected:
            return version
        return self._not_shared()

    @staticmethod
    def _not_shared() -> None:
        logger.warning("a mail cannot be shared between people: one of its templates does more with a "
                       "personal text than show it. It is built for each person, which is slower")
