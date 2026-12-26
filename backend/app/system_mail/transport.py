"""Handing a system mail to the provider that carries it (ADR-204).

Shared by the sign-in code (`auth/service.py`) and the send alerts
(`delivery/notices.py`). A system mail has no campaign, no snapshot, no consent
gate and no channel behind it, but goes through the same adapters.
"""
import logging
import os

from app.rendering.renderers.base import RenderedArtifact

logger = logging.getLogger(__name__)


def system_mail_provider() -> str:
    """Which send provider carries system mail. **Mock by default.**

    Same posture as everywhere else in the architecture: the free, offline
    option is what you get unless a deployment opts in. Deliberately *not*
    inferred from whether a provider key happens to be present — a developer
    machine legitimately holds a real key for testing sends, and inferring
    from it once caused this code to email a live message to a throwaway test
    address. Enabling real system mail is an explicit act.
    """
    return (os.environ.get("SYSTEM_MAIL_PROVIDER") or "mock").strip().lower()


def system_mail_from() -> str | None:
    """Sender for system mail. None means "fall back to the marketing sender".

    Which is the thing to avoid: campaign complaint rates degrade the
    reputation of everything sent from that domain, and system mail landing in
    spam locks operators out of the platform. A separate verified domain or
    subdomain is the intent — see the module note above.

    Not enforced, because the correct value depends on DNS a deployment
    controls. Falling back is allowed and warned about, never silent.
    """
    return (os.environ.get("SYSTEM_MAIL_FROM") or "").strip() or None


#: Domains that can never receive mail (RFC 2606 and RFC 6761): the second-level
#: names reserved for documentation, and the reserved top-level names.
RESERVED_MAIL_DOMAINS = frozenset({"example.com", "example.net", "example.org"})
RESERVED_MAIL_TLDS = frozenset({"example", "test", "invalid", "localhost"})


def undeliverable_address(email: str) -> bool:
    """Whether the address is on a reserved domain that can never receive mail.

    Such an account's mail is logged and never sent, even when a real provider
    is configured (ADR-151 addendum 2026-11-26). It is how a test or demo
    account signs in on an instance that mails its real operators: sending
    would only bounce off a domain that cannot exist and cost the sender
    reputation, and the log is the one place the code could be read.
    """
    domain = email.strip().lower().rpartition("@")[2].rstrip(".")
    if not domain:
        return False
    if domain.rpartition(".")[2] in RESERVED_MAIL_TLDS:
        return True
    return any(domain == reserved or domain.endswith("." + reserved) for reserved in RESERVED_MAIL_DOMAINS)


def hand_over(email: str, mail: RenderedArtifact) -> None:
    """Give one mail to the provider. Raises when it was not accepted, with the
    provider's reason; the caller decides what a failure means."""
    from app.delivery.providers.factory import get_provider

    sender = system_mail_from()
    if sender is None:
        logger.warning(
            "SYSTEM_MAIL_FROM is not set — system mail is going out from the marketing "
            "sender, so campaign complaint rates can push sign-in codes into spam and "
            "lock operators out. Use a separate verified domain."
        )
    result = get_provider(system_mail_provider(), from_address=sender).send({"email": email}, mail)
    if not result.success:
        raise NotAccepted(result.message)


class NotAccepted(Exception):
    """The provider did not take the mail."""


def record_attempt(user_id: int | None, mail: str, *, sent: bool) -> None:
    """One audit entry per mail attempted (ADR-204 addendum 2026-12-24): the
    kind of mail and the account's internal id, never the text or the address.

    Its own session, and its own guard: a log that cannot be written must not
    undo a sent mail."""
    from app.audit import service as audit
    from app.database import SessionLocal

    try:
        with SessionLocal() as db:
            audit.record(
                db, audit.SYSTEM_MAIL_SENT if sent else audit.SYSTEM_MAIL_FAILED,
                actor_type=audit.ACTOR_SYSTEM, subject_type="user", subject_id=user_id, detail={"mail": mail},
            )
    except Exception as error:  # noqa: BLE001 — see above
        logger.error("a system mail's audit entry was not written: %s", error)
