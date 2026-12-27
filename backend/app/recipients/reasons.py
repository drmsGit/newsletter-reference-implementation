"""Why a person gets no mail: one fixed list of codes (ADR-208 point 3).

The same in every installation; a new code arrives with a release. There is no
free text, because a text could hold personal details that nothing would clear.
Serves opt-outs today; pauses use the same list (task-437).
"""
from typing import Any

OTHER = "other"
OPT_OUT_REASONS = ("unsubscribed", "bounced", "complained", "source_block", "fatigue", "cycle",
                   "paused_by_person", "manual", OTHER)

#: What a provider's feedback event means.
_PROVIDER_EVENTS = {"bounce": "bounced", "complaint": "complained"}


def provider_reason(event_type: str) -> str:
    """Never refuses: an event this list does not know still opts out."""
    return _PROVIDER_EVENTS.get(event_type, OTHER)


def reason_from_outside(sent: Any, *, opted_out: bool) -> tuple[str | None, bool]:
    """The code to store for what a CRM sent, and whether it was used as sent.

    Never refuses, because an opt-out in the same call has to count (task-246).
    Something unknown becomes `other`, and its text is kept nowhere. Only an
    opt-out has a reason."""
    if sent is None or (isinstance(sent, str) and not sent.strip()):
        return None, True
    if not opted_out:
        return None, False
    code = sent.strip().lower() if isinstance(sent, str) else None
    return (code, True) if code in OPT_OUT_REASONS else (OTHER, False)


#: What a CRM may name as the source of a consent. The other sources are the
#: platform's own and mean something: `provider` also stops transactional mail
#: and cannot be overridden (ADR-195 point 2). A route of the platform's own
#: never stores one of these four: the drift list reads them as the CRM's word
#: (task-314).
CRM_SOURCES = ("crm", "form", "import", "manual")


def source_from_outside(sent: Any) -> tuple[str, bool]:
    """The source to store for what a CRM sent, and whether it was used as
    sent. Never refuses, for the reason `reason_from_outside` does not."""
    if sent is None or (isinstance(sent, str) and not sent.strip()):
        return "crm", True
    source = sent.strip().lower() if isinstance(sent, str) else None
    return (source, True) if source in CRM_SOURCES else ("crm", False)
