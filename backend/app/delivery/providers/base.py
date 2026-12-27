"""The **addressed** delivery interface — ADR-161 point 1.

One interface for every channel that delivers to an address: email, push, SMS,
WhatsApp and (per point 5) letter, "with the payload type declared by the
manifest". Not one interface per channel, and emphatically not one interface
with optional methods — that is a capability system whose capabilities are
discovered by calling and catching, which is the thing ADR-101 exists to
prevent.

The second interface ADR-161 names is **audience-delegated** (paid social,
roughly `sync_audience` + `attach_creative`). It is not built, because paid
social is deferred. When it is, it lives beside this one rather than growing
optional methods here, and the typed contracts buy fail-closed behaviour for
free: code that only knows how to address recipients cannot be handed a
delegated provider, because the type does not fit.

**Why `send` takes an artifact rather than subject + html.** A `subject`
parameter is an email concern that every other channel would have to ignore,
and a push has no document to put in `html`. The artifact carries its own
payload and its own envelope, so the interface says the same thing for all of
them: deliver this, to this address.

**Why the address is the stored value, not a string** (ADR-205 point 3). An
email has one scalar, but a Web Push subscription is an endpoint plus two keys
and a postal address is four fields. The adapter is handed the address row's
JSON value as it is stored — `{"email": …}`, `{"token": …, "platform": …,
"p256dh": …, "auth": …}` — and reads the keys its vendor needs. Code that
builds an email by hand (a test send, the sign-in code) passes
`{"email": to}`.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import ClassVar

from pydantic import BaseModel

from app.rendering.renderers.base import RenderedArtifact


class SendResult(BaseModel):
    success: bool
    # None on failure — a failed send has no provider message id, and the
    # DeliveryExecution column is nullable+unique (multiple nulls are fine),
    # so failures don't collide on an empty string.
    provider_message_id: str | None = None
    message: str | None = None
    #: The provider may have accepted the message before the answer was lost —
    #: a read timeout, a connection dropped mid-response (task-327). Not a
    #: failure to retry: the send records it `uncertain` and never sends it
    #: again (task-318, decided by the user: never risk a duplicate).
    uncertain: bool = False
    #: The vendor says this address no longer exists — a Web Push service's
    #: 404 or 410 (ADR-205 point 5). The send loop marks that one address
    #: `expired`; it is not a suppression of the person, whose other addresses
    #: stay live.
    address_gone: bool = False
    #: Certainly not accepted, and worth trying again after so many seconds:
    #: the provider says "too fast" (task-127.3). None otherwise.
    wait_seconds: float | None = None


class DeliveryProvider(ABC):
    """A vendor that delivers to an address.

    `channels` is the adapter's own declaration of what it can carry, and the
    factory refuses a mismatch rather than letting it fail at the vendor —
    ADR-101's "capabilities are explicit", applied to the one capability that
    is now ambiguous: Resend cannot deliver a push, and asking it to is a
    configuration error worth naming at the point of the request.
    """

    #: Channel names this adapter can deliver. Empty means every channel,
    #: which only a mock should claim.
    channels: frozenset[str] = frozenset()
    #: Which push `platform`s it carries (ADR-205 point 3): an APNs token, an
    #: FCM token and a Web Push subscription all sit on the `push` channel,
    #: and no one vendor delivers all three. Empty means every platform, which
    #: only a mock should claim. Ignored on channels whose addresses carry no
    #: platform.
    push_platforms: frozenset[str] = frozenset()
    #: Whether a click on this provider can say which content it was on
    #: (ADR-182 point 4, ADR-101). False is not a fault: the provider stays
    #: selectable, and its clicks count for the email and credit no category.
    click_content_attribution: bool = False
    #: Whether what this adapter sends lands in a real inbox (task-330). True
    #: by default, so a new adapter is treated as real until it says otherwise.
    #: A real mail carries an unsubscribe link fixed into it for good, so a
    #: real send refuses an address that would only work on this machine.
    reaches_real_inboxes: bool = True

    def supports(self, channel: str) -> bool:
        return not self.channels or channel in self.channels

    @abstractmethod
    def send(self, address: dict, artifact: RenderedArtifact) -> SendResult:
        ...


@dataclass
class BatchMail:
    address: dict
    artifact: RenderedArtifact


@dataclass
class BatchAnswer:
    """What came of one call with many mails. `results`, one per mail in the
    order given, only with ANSWERED; every other outcome is about all of them."""

    ANSWERED: ClassVar[str] = "answered"
    #: Nobody accepted, because at least one mail is not valid.
    INVALID: ClassVar[str] = "invalid"
    #: Nobody accepted for now: too fast, or the provider was not reached.
    SLOW_DOWN: ClassVar[str] = "slow_down"
    #: Nobody accepted, and trying again does not help: a wrong key, or the
    #: account's allowance is used up.
    REFUSED: ClassVar[str] = "refused"
    #: Everybody may have been accepted: the answer was lost or makes no sense.
    UNCLEAR: ClassVar[str] = "unclear"

    outcome: str = ANSWERED
    results: list[SendResult] = field(default_factory=list)
    wait_seconds: float | None = None
    message: str | None = None


class BatchSending(ABC):
    """An adapter whose vendor takes many mails in one call, each with its own
    content, implements this beside `DeliveryProvider` (ADR-213 point 6). A
    second interface and not an optional method (ADR-161 point 1): without it
    mails go out one at a time. A vendor that takes one template with values per
    call does not fit: people in one send can get different content.
    """

    #: The most mails one call takes.
    batch_size: int
    #: Whether the vendor recognises a repeated call by its key and mails nobody
    #: again. False if its documentation does not promise it.
    repeat_is_safe: bool

    @abstractmethod
    def send_batch(self, mails: list[BatchMail], key: str) -> BatchAnswer:
        """Never raises for what the vendor or the network does."""
