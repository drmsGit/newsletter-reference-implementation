"""The send-time exclusion stack (ADR-163 point 7).

Four ordered stages, run immediately before an artifact is handed to a
provider. Every stage answers one question about one recipient, and a recipient
who fails any stage is excluded **with the reason recorded** — which is the
whole point, and the property whose absence made the open P0 read as a
rendering behaviour rather than a compliance defect (point 8).

    1. addressability — is there a valid address for this channel, and is this
                        the first recipient to claim it?
    2. consent        — is there a grant for this (channel, purpose)?
    3. suppression    — hard bounce, complaint, manual blocklist
    4. frequency      — post-POC (ADR-161 point 8)

**Why this exists at all.** Consent is checked when an audience is resolved,
but a send materialises its executions at plan time and then never looks again.
Someone who opts out between planning and sending is still mailed. The fix is
to re-check *permission* at the moment of sending, without re-checking
*targeting*: a materialised audience must never freeze permission to contact.

**Re-resolving the audience is not a substitute, although since
[[ADR-176 — A Negative Decision Outranks a Positive One]] point 4 made
re-resolution unconditional it can look like one.** Targeting and permission
are different questions that happen to agree on consent and do not agree on
suppression or addressability — and a send with no audience group is never
re-resolved at all, so for those sends this stack is the only gate there is.

**Order is a performance decision, not a correctness one (point 9).** All four
stages are ANDed, so the order never changes who is excluded — only how many
rows reach the later, more expensive stages. The intuition that consent should
come first is right for email and probably wrong for push: on email everyone
has an address and some opted out, so consent is the selective filter; on push
few people have a live token at all while most who installed granted
permission, so addressability is. Most-selective-first is therefore
channel-dependent and is deliberately **not** hardcoded as universal. The order
below is the documented default for email.

**Stages are set operations, not per-recipient loops (point 10).** Each stage
takes the surviving set and returns a smaller one; the difference is the
exclusion, recorded in bulk. That keeps per-stage attribution without the N+1
the send path is already flagged for.
"""
from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.recipients.consent import (
    DEFAULT_CHANNEL,
    MARKETING,
    TRANSACTIONAL,
    is_consenting_filter,
    address_key_for,
    address_value,
    provider_suppressed_filter,
    resolve_send_targets,
)
from app.recipients.db_models import RecipientDB

# Stage names, recorded verbatim on the execution row so "why didn't Anna get
# this?" is answerable from the data rather than from a log line.
STAGE_ADDRESSABILITY = "addressability"
STAGE_CONSENT = "consent"
STAGE_SUPPRESSION = "suppression"
STAGE_FREQUENCY = "frequency"
# After rendering, per recipient, in the send loop rather than this stack
# (task-228; ADR-086 addendum 2026-10-08): the stack runs before anything is
# rendered and this needs the rendered result. Its reasons land in the same
# column, so "why didn't this person get it" still has one place to look.
STAGE_RENDER = "render"
#: Before the stack, in the send loop (task-328): a recipient whose execution
#: is not final and who is no longer in the send's re-resolved audience — say,
#: one whose first attempt failed and who has since left the group. Recorded,
#: not deleted, so the earlier attempt keeps its trace.
STAGE_AUDIENCE = "audience"
REASON_LEFT_AUDIENCE = "no longer in the send's audience"
#: The floor: nothing but the envelope rendered. Not a manager's choice.
REASON_NOTHING_TO_SHOW = "nothing to show — no module produced content for this person"
#: The send's switch for a fully dynamic variant: no content record at all,
#: neither picked by a slot nor placed by hand (ADR-086 addendum 2026-10-11).
REASON_NO_PICK = ("no content record for this person: no personalised block found anything "
                  "and none is placed by hand")
#: Their slot pick's content uses an entry the frame holds no text for in the
#: message's language (ADR-199): excluded rather than sent with {{name}} in it.
REASON_PERSONAL_MISSING = "personalisation without a text in this message's language"


@dataclass(frozen=True)
class Exclusion:
    """One recipient, dropped by one stage, for one stated reason."""

    recipient_id: int
    stage: str
    reason: str


def _duplicate(channel: str, first: int) -> str:
    return f"duplicate {channel} address, already covered by recipient {first}"


class ExclusionStackResult:
    """What survived, what did not, and the address for each survivor.

    The addresses come back because stage 1 had to resolve them anyway —
    making the caller resolve them a second time would reintroduce exactly the
    per-recipient query this stack exists to avoid.
    """

    def __init__(
        self,
        eligible: set[int],
        addresses: dict[int, str],
        exclusions: list[Exclusion],
        targets: dict | None = None,
    ):
        self.eligible = eligible
        #: One scalar per recipient, for showing and searching.
        self.addresses = addresses
        self.exclusions = exclusions
        #: The address rows a send delivers to: one on a pick-one channel,
        #: every live one on a fan-out channel (ADR-205 point 4). The rows the
        #: stage checked are the rows the send uses.
        self.targets = targets or {}

    def shared_with(self, others: dict[int, int], channel: str) -> None:
        """People whose address another person of this send already has, in a
        part of it this stack did not see (ADR-213)."""
        self.eligible -= set(others)
        # First, so it is the reason given: stage 1 comes before the others.
        self.exclusions[:0] = [
            Exclusion(recipient_id, STAGE_ADDRESSABILITY, _duplicate(channel, other))
            for recipient_id, other in others.items()
        ]

    def reason_for(self, recipient_id: int) -> str | None:
        for exclusion in self.exclusions:
            if exclusion.recipient_id == recipient_id:
                return f"{exclusion.stage}: {exclusion.reason}"
        return None


def run_exclusion_stack(
    db: Session,
    recipient_ids: set[int],
    brand_id: int,
    *,
    channel: str = DEFAULT_CHANNEL,
    purpose: str,
    platforms: frozenset[str] | None = None,
) -> ExclusionStackResult:
    """Run the four stages over a set of recipients.

    Returns the survivors, their resolved addresses, and one `Exclusion` per
    dropped recipient. Never raises for an excluded recipient — exclusion is an
    ordinary outcome, and a stack that raised would make the common case an
    exception path.

    `platforms` is the chosen provider's push platforms (ADR-205 point 3): a
    person whose live addresses are all on platforms it cannot carry is
    unaddressable for this send. `None`, for a question asked without a
    provider, takes every platform.
    """
    exclusions: list[Exclusion] = []
    surviving = set(recipient_ids)

    if not surviving:
        return ExclusionStackResult(set(), {}, exclusions)

    # --- Stage 1: addressability ------------------------------------------
    # One query for the whole set. A recipient with no active address on this
    # channel is not reachable, which is a different fact from having refused
    # contact — hence a different stage and a different recorded reason.
    # On THIS channel, not on email. The stage has been handed a channel since
    # it was written and reported it in its own exclusion reason, while
    # resolving email addresses regardless — so a push send would have found
    # everyone "addressable" by their email address and delivered to it.
    targets = resolve_send_targets(db, sorted(surviving), channel=channel, platforms=platforms)
    key = address_key_for(channel)
    addresses = {rid: address_value(rows[0], key) for rid, rows in targets.items()}
    unaddressable = surviving - set(addresses)
    # Said apart when the person does have live addresses, just none this
    # provider can carry: "unreachable" and "reachable, but not like this" call
    # for different fixes.
    carried_elsewhere = (
        set(resolve_send_targets(db, sorted(unaddressable), channel=channel))
        if platforms is not None and unaddressable else set()
    )
    for recipient_id in sorted(unaddressable):
        exclusions.append(
            Exclusion(
                recipient_id,
                STAGE_ADDRESSABILITY,
                f"no active {channel} address this provider can carry "
                f"({', '.join(sorted(platforms))})"
                if recipient_id in carried_elsewhere
                else f"no active address on the {channel} channel",
            )
        )
    surviving -= unaddressable

    # One address yields one recipient. `RecipientDB` carries no uniqueness
    # constraint on an address and ADR-163's 2026-09-12 addendum point 3
    # rejected adding one, because two recipient rows legitimately sharing an
    # inbox is a real case — a shared team address, `info@`, a household. The
    # same addendum placed the deduplication **here, in stage 1**.
    #
    # It lived in `audience.service._deduplicate_by_address` until 2026-09-29,
    # which was the wrong layer in two directions: it narrowed *exclude* block
    # criteria, so an unaddressable recipient could not be excluded at all, and
    # it resolved email addresses whatever channel was asked about. Both are
    # answered by being here — the addresses above are already this channel's.
    #
    # **Earliest id wins**, deterministically. The audience query orders by id
    # and so does this, so which of two rows survives does not depend on what
    # the database happened to return.
    #
    # The survivor is kept and the rest are *recorded* rather than dropped into
    # a log line, which is the substantive gain over the old site: point 8 asks
    # why a given person did not receive a mail, and "another recipient row has
    # the same address" is an answer somebody will need.
    seen: dict[str, int] = {}
    duplicates: set[int] = set()
    for recipient_id in sorted(surviving):
        address = addresses[recipient_id]
        first = seen.setdefault(address, recipient_id)
        if first != recipient_id:
            duplicates.add(recipient_id)
            exclusions.append(
                Exclusion(
                    recipient_id,
                    STAGE_ADDRESSABILITY,
                    _duplicate(channel, first),
                )
            )
    surviving -= duplicates

    # --- Stage 2: consent --------------------------------------------------
    # The latest (recipient, brand, channel, purpose) event must be a grant.
    # This is the stage that closes the P0: it runs at send time, so an opt-out
    # recorded after the audience was frozen is seen.
    #
    # `brand_id` is required and defaulted nowhere. Consent is to a sender
    # (ADR-163 addendum 2026-09-15), so gating without one would ask "did this
    # person consent to anybody", which is the question that let a brand-B send
    # reach brand-A's subscribers.
    # Marketing only (ADR-195 point 1): a transactional send asks no opt-in.
    # Any other purpose is refused rather than waved through.
    if purpose not in (MARKETING, TRANSACTIONAL):
        raise ValueError(f"Unknown send purpose {purpose!r}")
    if surviving and purpose == MARKETING:
        consenting = {
            row.id
            for row in db.query(RecipientDB.id)
            .filter(
                RecipientDB.id.in_(sorted(surviving)),
                is_consenting_filter(brand_id, channel, purpose=purpose),
            )
            .all()
        }
        withdrawn = surviving - consenting
        for recipient_id in sorted(withdrawn):
            exclusions.append(
                Exclusion(
                    recipient_id,
                    STAGE_CONSENT,
                    f"no grant for ({channel}, {purpose})",
                )
            )
        surviving -= withdrawn

    # --- Stage 3: suppression ----------------------------------------------
    # Its first rule (ADR-195 point 2): anyone the provider suppressed for
    # this brand and channel, on ANY purpose — a hard bounce, a spam complaint
    # — is excluded from every send, marketing or transactional. A dead
    # address is dead whatever the mail was.
    #
    # Still no store of its own: the provider-sourced opt-out events are read
    # as suppression, the interim reading until task-135 decides the model (to
    # be replaced then, not extended). For marketing, stage 2 usually caught
    # the person already; this stage catches what stage 2 cannot see — a
    # bounce recorded on another purpose — and records it as suppression.
    if surviving:
        suppressed = {
            row.id
            for row in db.query(RecipientDB.id)
            .filter(RecipientDB.id.in_(sorted(surviving)), provider_suppressed_filter(brand_id, channel))
            .all()
        }
        for recipient_id in sorted(suppressed):
            exclusions.append(
                Exclusion(recipient_id, STAGE_SUPPRESSION,
                          f"suppressed by the provider for {channel} (hard bounce or complaint)")
            )
        surviving -= suppressed

    # --- Stage 4: frequency ------------------------------------------------
    # Post-POC by explicit decision (ADR-161 point 8). The platform owns
    # cross-channel capping because nothing else can see across channels, but
    # the numbers belong to the adopting company and the mechanism is not
    # built. Named here so the stack's shape matches the record.

    return ExclusionStackResult(surviving, addresses, exclusions, targets)
