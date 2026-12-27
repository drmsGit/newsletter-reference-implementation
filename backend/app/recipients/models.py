from datetime import datetime
from enum import Enum
from typing import Annotated, Any

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, WithJsonSchema

from app.recipients.reasons import CRM_SOURCES, OPT_OUT_REASONS


class Gender(str, Enum):
    """What personalisation can address (task-365, ADR-199). A CRM maps its
    own values onto these; anything else is ignored and named in the answer
    (task-446)."""

    female = "female"
    male = "male"
    diverse = "diverse"


# The contract still states what is expected; validation takes anything. A
# refusal here would refuse the whole call, and with it an unsubscribe sent in
# it, so `clean_personal_fields` sorts out what cannot be used (task-446).
_AnyGender = Annotated[Any, WithJsonSchema(
    {"anyOf": [{"type": "string", "enum": [g.value for g in Gender]}, {"type": "null"}]})]
_AnyReason = Annotated[Any, WithJsonSchema(
    {"anyOf": [{"type": "string", "enum": list(OPT_OUT_REASONS)}, {"type": "null"}]})]
_AnySource = Annotated[Any, WithJsonSchema(
    {"anyOf": [{"type": "string", "enum": list(CRM_SOURCES)}, {"type": "null"}]})]
_AnyName = Annotated[Any, WithJsonSchema({"anyOf": [{"type": "string", "maxLength": 255}, {"type": "null"}]})]


class ConsentStatus(str, Enum):
    """CRM-sourced marketing consent. Only ``opted_in`` is treated as
    consenting at audience-resolution time; ``pending`` and ``opted_out``
    are filtered out before any decisioning/rendering runs."""

    opted_in = "opted_in"
    opted_out = "opted_out"
    pending = "pending"


class RecipientAddress(BaseModel):
    """One contact point. `value` is the deliverable scalar for its channel —
    an address for email, a token for push — pulled out of the row's JSON by
    the channel's declared key."""
    channel: str
    value: str
    status: str
    # Which of a channel's addresses is used, and whether it was ever verified
    # (task-208). Neither is personal data; `value` beside them already is.
    is_primary: bool = False
    verified_at: datetime | None = None


class ConsentCell(BaseModel):
    """One cell of the (channel × purpose) grid, for the brand that asked.

    `status` is None when no event exists, which is **not** the same as a
    refusal even though both are non-consenting: the absence of a decision is
    not a decision, and only one of the two is fixable by asking.
    """
    channel: str
    purpose: str
    status: str | None = None
    consenting: bool = False


class Recipient(BaseModel):
    id: int
    external_id: str
    # The EMAIL-channel address, and "" when there is none — which is now an
    # ordinary state rather than a broken record: ADR-167 admits contacts whose
    # only contact point is a device token.
    email: str
    language: str | None = None
    attributes: dict[str, Any] | None = None
    gender: Gender | None = None
    first_name: str | None = None
    last_name: str | None = None
    status: str
    # **Renamed from `consent_status`, which was the defect.** It is the
    # (email, marketing) cell and always was — but called "the" consent status
    # it read as the whole answer, so a contact that accepted push and was
    # never asked about email projected as `pending`, which is true of email
    # and false of the person. The name now states its scope; `consent` below
    # is the whole picture.
    email_consent_status: ConsentStatus = ConsentStatus.pending
    addresses: list[RecipientAddress] = []
    consent: list[ConsentCell] = []
    created_at: datetime
    updated_at: datetime


class RecipientSaved(Recipient):
    """A recipient after a create or update, with what was left out of it."""

    #: Fields sent with a value the platform cannot use or must not store, by
    #: name ("gender", "attributes.phone") and never by value. Everything else
    #: in the call was saved; a named personal field is now empty.
    ignored_fields: list[str] = []


class RecipientCreate(BaseModel):
    # The brand a consent sent here is given to (source="import"), and the one
    # the answer is read for. Required like a CRM assertion's, for the same
    # reason: a consent record whose brand was assumed is one nobody gave.
    brand_id: int
    external_id: str
    # **`address` + `channel`, not `email`** — a breaking change to this
    # payload, made deliberately. ADR-167 settles that a push audience arrives
    # as ordinary contacts from the source system, so this route has to admit a
    # contact whose only contact point is a device token. An `email` alias was
    # rejected: this codebase is meant to be read, and an alias would teach the
    # shape the model no longer has. The route is part of the unauthenticated
    # JSON control plane gate 3 exists to close, so it has no external callers
    # by design.
    address: str = ""
    # What that address IS. Consent is recorded on this channel too, which is
    # the half that was silently wrong: a synced contact used to be granted
    # email consent whatever it had agreed to.
    channel: str = "email"
    language: str | None = None
    attributes: dict[str, Any] | None = None
    # What personalisation reads (task-365, ADR-199). Left out, a field keeps
    # what it holds, so a sync that does not know them never wipes them; sent
    # as null, it is cleared. A value that cannot be used is ignored, cleared
    # and named in the answer's `ignored_fields` (task-446).
    gender: _AnyGender = None
    first_name: _AnyName = None
    last_name: _AnyName = None
    status: str = "active"
    #: Left out or null, the person's consent stays as it is and no consent
    #: event is written; a new person then has none, which is not a grant
    #: (task-449). Sent, it needs `recipients.consent` as well.
    consent_status: ConsentStatus | None = None


class ConsentSyncRequest(BaseModel):
    """A consent assertion coming from the CRM for one recipient.

    **`brand_id` is required and has no default.** Consent is to a sender
    (ADR-163 addendum 2026-09-15), so an assertion that does not say which
    brand is not an assertion about consent — and defaulting it would land a
    grant nobody gave on whichever brand happens to be first. The CRM is the
    source of truth (ADR-120) and a company that has brands has the brand to
    send; a company with one brand has no brand field precisely because there
    is one brand, so it hardcodes the value — one constant in an integration it
    is writing anyway.

    **`purpose` is required too** (task-343, business baseline P2-E2). It
    defaulted to "marketing" until 2026-10-10, against the rule every internal
    consent function has kept since task-42: a silent default is how consent
    for one purpose gets recorded as another. Which purposes exist is task-134.

    `channel` still defaults to email. That was not decided with the purpose,
    and push exists now, so "the only cell that exists today" no longer holds
    for it; left for the purpose vocabulary work (task-134) to settle.
    """

    consent_status: ConsentStatus
    brand_id: int
    #: Where the CRM has it from. Only what a CRM can speak for: anything else,
    #: `provider` above all, is stored as `crm` and named in the answer's
    #: `ignored_fields` (task-454).
    source: _AnySource = "crm"
    channel: str = "email"
    purpose: str
    #: Why, on an opt-out: one of the fixed codes, no free text (ADR-163
    #: addendum 2026-12-25). An unknown one never stops the opt-out: it is
    #: stored as `other` and named in the answer's `ignored_fields` (task-246).
    reason: _AnyReason = None

    # A field this call does not have is not refused either, and is named.
    model_config = ConfigDict(extra="allow")


class ConsentSyncLog(BaseModel):
    """One conversation with the CRM — that it ran, whether it succeeded, how
    much it changed. It carries no consent values: those are consent events
    with a source the CRM may name (ADR-163 addendum 2026-09-12, point 2)."""

    id: int
    recipient_id: int | None = None
    external_id: str | None = None
    ok: bool
    changes_applied: int
    source: str
    synced_at: datetime


class ConsentDriftItem(BaseModel):
    """A `(recipient, channel, purpose)` cell where the platform's effective
    consent disagrees with the CRM's last assertion: the CRM has not been told
    (ADR-163 addendum 2026-12-25, point 2)."""

    recipient_id: int
    external_id: str
    email: str
    channel: str = "email"
    purpose: str = "marketing"
    platform_consent_status: ConsentStatus
    last_crm_consent_status: ConsentStatus
    last_synced_at: datetime
    # What produced the platform's current state — "provider" on a bounce or
    # complaint, "unsubscribe" for a link in a mail.
    platform_source: str | None = None


class RecipientSignal(BaseModel):
    # A computed operational signal per category (ADR-132), not a stored row —
    # so no id/source/created_at. `score` is the decay-weighted signal.
    # Named apart from `RecipientPreference` below (task-105): both were once
    # called that, the second silently replaced this one, and the two
    # /preferences routes that build this shape answered 500.
    recipient_id: int
    category_id: int
    score: float


class RecipientPreferenceCreate(BaseModel):
    recipient_id: int
    category_id: int
    score: float
    source: str = "manual"

class RecipientPreference(BaseModel):
    category_id: int
    category_name: str
    score: float


class RecipientDecision(BaseModel):
    id: int
    decision_slot_id: int
    content_record_id: int
    content_title: str
    content_version: int | None = None
    score: float | None = None
    reason: str | None = None
    created_at: datetime


class RecipientChoice(BaseModel):
    """One content the mail carried because it was picked for this person."""

    content_record_id: int
    content_title: str
    # Plain words from the strategy that picked it; None when they are not known.
    why: str | None = None


class RecipientDelivery(BaseModel):
    id: int
    send_instance_id: int
    send_instance_name: str
    status: str
    channel: str
    # The purpose it was sent for, and why it was NOT sent when it was not
    # (task-208): ADR-163 point 8's "why didn't this person get it".
    purpose: str | None = None
    exclusion_reason: str | None = None
    provider: str | None = None
    provider_message_id: str | None = None
    sent_at: datetime | None = None
    created_at: datetime
    # The group it was sent through. Which rule matched then is not recorded.
    audience_group_id: int | None = None
    audience_group_name: str | None = None
    choices: list[RecipientChoice] = []
    # Engagement on this delivery and what it taught (see /delivery/executions/{id}/trace).
    events: list[dict]


class RecipientConsentEvent(BaseModel):
    brand_id: int
    brand_name: str | None = None
    channel: str
    purpose: str
    status: str
    source: str | None = None
    # On an opt-out, a code from the fixed list (ADR-163 addendum 2026-12-25).
    reason: str | None = None
    created_at: datetime


class RecipientActivity(BaseModel):
    """One person seen from the working brand (task-50, B10): this brand's
    decisions and deliveries; the one profile; consent across brands, labelled."""

    recipient_id: int
    external_id: str
    addresses: list[RecipientAddress]
    language: str | None = None
    status: str
    preferences: list[RecipientPreference]
    decisions: list[RecipientDecision]
    deliveries: list[RecipientDelivery]
    consent_grid: list[dict]
    consent_history: list[RecipientConsentEvent]


class MembershipReason(BaseModel):
    """Why one person is in or out of a group (task-214): `rule` (an include
    rule that matches, `label` its name), `pinned` (added by hand), `excluded`
    (an exclude rule that removes them) or `not_agreed` (`label` the channel)."""

    kind: str
    label: str | None = None


class RecipientAudienceGroup(BaseModel):
    """One audience group as it stands for one person on one channel, as of
    now (task-214). `member` is exactly whether a send resolving the group now
    would include them."""

    group_id: int
    group_name: str
    member: bool
    reasons: list[MembershipReason]


# --- Web Push intake (ADR-205 points 1, 2 and 7; task-428) -----------------

class PushSubscriptionKeys(BaseModel):
    """The browser's `PushSubscription.toJSON().keys`, base64url as the
    browser gives them."""

    p256dh: str = Field(min_length=1, max_length=200)
    auth: str = Field(min_length=1, max_length=100)


class PushSubscriptionData(BaseModel):
    """What `PushSubscription.toJSON()` returns in the browser, passed on as is."""

    endpoint: str = Field(min_length=1, max_length=2048)
    keys: PushSubscriptionKeys


class PushSubscribeRequest(BaseModel):
    """A browser's subscription, for a person the platform already knows.

    Exactly one of `external_id` (the CRM's id) or `email` names the person.
    A visitor the platform does not know is refused for now: creating them in
    the CRM without an email is task-430's decision.
    """

    external_id: str | None = Field(default=None, max_length=255)
    email: str | None = Field(default=None, max_length=320)
    subscription: PushSubscriptionData
    #: Which version of the soft ask the visitor accepted before the browser's
    #: prompt — the consent proof ADR-205 point 7 keeps, with the time and the
    #: integration. The website names its own versions ("2026-12-v1").
    consent_wording: str = Field(min_length=1, max_length=200)
    #: When the visitor accepted that soft ask, with a time zone. Save it once,
    #: at the click, and send the same time on every repeat: after an
    #: unsubscribe only a later time opts the person in again (task-447), and
    #: only a later time moves a browser to this person or turns it back on
    #: (task-448).
    #: Without it a first sign-up works and an earlier unsubscribe stands.
    accepted_at: AwareDatetime | None = None


class PushUnsubscribeRequest(BaseModel):
    endpoint: str = Field(min_length=1, max_length=2048)


class PushSubscriptionResult(BaseModel):
    external_id: str
    address_id: int
    #: "active": this person gets pushes in this browser, given their consent.
    #: After a subscribe, "expired" means it was turned off after this yes, and
    #: "invalid" that somebody else said yes in it later (task-448).
    status: str
    #: False when the latest push opt-in for this brand was already a grant (a
    #: second device is a new address, not a new consent), and when an earlier
    #: unsubscribe stands. `consent_status` tells the two apart.
    consent_recorded: bool = False
    #: The person's push consent for this brand after a subscribe: only
    #: "opted_in" means they get pushes. Null on an unsubscribe, which changes
    #: an address and no consent.
    consent_status: str | None = None


class VapidPublicKey(BaseModel):
    public_key: str
