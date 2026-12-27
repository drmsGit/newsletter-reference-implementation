"""Runtime config layer (parametric settings).

Code holds the defaults; an `app_config` row overrides them. Typed accessors
merge the two so callers always get a complete config. Only *values* live here
— the decay model, scoring logic, and plugins stay in code (a different decay
*model* is a code/plugin change, not a setting).
"""
from sqlalchemy.orm import Session

from app.ai.adapters.factory import AVAILABLE_AI_PROVIDERS, DEFAULT_AI_PROVIDER
from app.settings.db_models import AppConfigDB
from app.insight.signals import CONTRIBUTION_WEIGHTS, HALF_LIFE_DAYS

# Config keys.
SIGNAL_WEIGHTS = "signal_weights"
HALF_LIFE_DAYS_KEY = "half_life_days"
MAX_SEND_RECIPIENTS_KEY = "max_send_recipients"
#: The highest speed of all sends together, in mails per hour (task-127.6).
SEND_SPEED_KEY = "send_speed_per_hour"
#: One mail a minute. Slower, a running send would look like one that stands still.
LOWEST_SEND_SPEED = 60
# The AI budget period (task-345; ADR-144 addenda 2026-10-09 and 2026-10-11):
# the cap refills at midnight UTC on the 1st of each period.
AI_BUDGET_PERIOD_KEY = "ai_budget_period"
AI_BUDGET_PERIODS = ("month", "quarter", "year", "lifetime")
DEFAULT_AI_BUDGET_PERIOD = "month"
# Session lengths (task-342; ADR-151's 2026-10-09 and 2026-10-11 addenda).
SESSION_ABSOLUTE_HOURS_KEY = "session_absolute_hours"
SESSION_IDLE_MINUTES_KEY = "session_idle_minutes"
#: The safe ranges. A value outside is refused when set, and a stored one
#: outside (written by hand) is clamped on read.
SESSION_ABSOLUTE_HOURS_RANGE = (1, 72)
SESSION_IDLE_MINUTES_RANGE = (5, 480)
AI_SPEND_CAP_KEY = "ai_spend_cap"
AI_PROVIDER_KEY = "ai_provider"
AI_TASK_MODELS_KEY = "ai_task_models"
CHANNEL_AVAILABILITY_KEY = "channel_availability"
#: ADR-191 point 4: whether the unsubscribe page offers "everything from the
#: company" beside the sending brand. Off by default, so a one-brand deployment
#: never shows a second option that implies brands the reader has not heard of.
UNSUBSCRIBE_OFFER_EVERYTHING_KEY = "unsubscribe_offer_everything"

# AI token budget (ADR-144 §5). Two numbers, not one: warn first, then hard stop.
# The buffer between them is the point — it is what lets the hard stop be a
# *pre-call* gate, refusing to start a task that would not fit rather than
# cutting one off mid-run. Configurable because the company sets its own limit.
DEFAULT_AI_WARN_TOKENS = 80_000
DEFAULT_AI_HARD_STOP_TOKENS = 100_000

# What the company actually topped up, in USD. Purely a reference point for the
# money readout — the *cap* is and stays the token pair above. A currency figure
# cannot be the gate: what a token costs depends on the input/output mix of a
# run that hasn't happened yet, so a dollar limit could only ever be enforced
# after the fact. 0 means "not stated", and the readout simply omits it.
DEFAULT_AI_BUDGET_USD = 0.0

# Safety cap on how many recipients one send may target — a guardrail against an
# accidental mass blast. A new installation starts with it on purpose (decided
# with the user 2026-12-27): while a company connects its CRM and tests, mailing
# everyone by mistake is most likely. `starting_limit_note` says so until an
# administrator has saved a limit.
DEFAULT_MAX_SEND_RECIPIENTS = 1000


def get_config(db: Session, key: str, default=None):
    row = db.query(AppConfigDB).filter(AppConfigDB.key == key).first()
    return row.value if row is not None else default


def set_config(db: Session, key: str, value) -> AppConfigDB:
    row = db.query(AppConfigDB).filter(AppConfigDB.key == key).first()
    if row is None:
        row = AppConfigDB(key=key, value=value)
        db.add(row)
    else:
        row.value = value
    db.commit()
    db.refresh(row)
    return row


def get_signal_weights(db: Session) -> dict[str, float]:
    """Contribution base weights, code defaults overridden by any config row."""
    overrides = get_config(db, SIGNAL_WEIGHTS, {}) or {}
    return {**CONTRIBUTION_WEIGHTS, **{k: float(v) for k, v in overrides.items()}}


def get_half_lives(db: Session) -> dict[str, float]:
    """Decay half-lives (days), code defaults overridden by any config row."""
    overrides = get_config(db, HALF_LIFE_DAYS_KEY, {}) or {}
    return {**HALF_LIFE_DAYS, **{k: float(v) for k, v in overrides.items()}}


def get_ai_provider_name(db: Session) -> str:
    """Which model the AI layer calls — mock unless a deployment opts in.

    A setting rather than an env var because ADR-140 makes model enablement a
    governed, visible choice: a manager should be able to see that real calls
    are switched on, and switch them off again, without a redeploy. The key
    itself stays in the environment (see the Claude adapter) — the same split
    as sends, where the provider is chosen in the UI and RESEND_API_KEY is not.

    An unrecognised stored value falls back to the safe default instead of
    breaking every run; the form is what refuses to write one.
    """
    name = get_config(db, AI_PROVIDER_KEY, None)
    if isinstance(name, str) and name in AVAILABLE_AI_PROVIDERS:
        return name
    return DEFAULT_AI_PROVIDER


def get_ai_spend_cap(db: Session) -> dict:
    """AI token cap: warn threshold and hard stop, code defaults overridden by config.

    Also carries `budget_usd` — the company's stated top-up, reported next to
    the token figures but never enforced (see DEFAULT_AI_BUDGET_USD).
    """
    overrides = get_config(db, AI_SPEND_CAP_KEY, {}) or {}
    defaults = {
        "warn_tokens": DEFAULT_AI_WARN_TOKENS,
        "hard_stop_tokens": DEFAULT_AI_HARD_STOP_TOKENS,
    }
    merged = {**defaults}
    for key in defaults:
        try:
            value = int(overrides[key])
            if value > 0:
                merged[key] = value
        except (KeyError, TypeError, ValueError):
            pass
    # A warn threshold above the hard stop would never fire; clamp rather than
    # silently keeping a setting that cannot do its job.
    if merged["warn_tokens"] > merged["hard_stop_tokens"]:
        merged["warn_tokens"] = merged["hard_stop_tokens"]

    merged["budget_usd"] = DEFAULT_AI_BUDGET_USD
    try:
        budget = float(overrides["budget_usd"])
        if budget > 0:
            merged["budget_usd"] = budget
    except (KeyError, TypeError, ValueError):
        pass

    return merged


def get_max_send_recipients(db: Session) -> int:
    """Recipient cap for a single send, code default overridden by config."""
    value = get_config(db, MAX_SEND_RECIPIENTS_KEY, None)
    try:
        return int(value) if value is not None else DEFAULT_MAX_SEND_RECIPIENTS
    except (TypeError, ValueError):
        return DEFAULT_MAX_SEND_RECIPIENTS


def starting_limit_note(db: Session) -> str | None:
    """What to say about the limit while nobody has set one, else None."""
    if get_config(db, MAX_SEND_RECIPIENTS_KEY, None) is not None:
        return None
    return (f"This is the safety limit a new installation starts with ({DEFAULT_MAX_SEND_RECIPIENTS} people). "
            "Once your setup is tested, an administrator raises it in Settings.")


def get_send_speed(db: Session) -> int | None:
    """The highest speed in mails per hour, or None: as fast as it goes."""
    value = get_config(db, SEND_SPEED_KEY, None)
    usable = isinstance(value, int) and not isinstance(value, bool) and value >= LOWEST_SEND_SPEED
    return value if usable else None


def get_unsubscribe_offer_everything(db: Session) -> bool:
    """Whether the unsubscribe page offers opting out of everything (ADR-191)."""
    return bool(get_config(db, UNSUBSCRIBE_OFFER_EVERYTHING_KEY, False))


def set_unsubscribe_offer_everything(db: Session, offered: bool) -> bool:
    set_config(db, UNSUBSCRIBE_OFFER_EVERYTHING_KEY, bool(offered))
    return get_unsubscribe_offer_everything(db)


# --- channel availability (ADR-160 point 8) --------------------------------
# **Registration is a file; availability is a row.** A deployment not licensed
# for a channel — no paid-social ad account, no letter-shop contract — still
# has the manifest and provider files on disk, because deleting them is not how
# anyone manages a contract they do not hold. Code and manifests describe what
# the platform *can* do; this describes what *this deployment* has turned on,
# the same idiom already trusted for the AI kill switch and the governed model
# list.
#
# Stored as {channel name: bool}, and **absent means on**. That direction is
# ADR-160 point 6's criterion applied honestly: *time-to-first-output beats
# completeness* — a channel whose two files someone just dropped in should work
# without a second configuration step, and a company that lacks the contract
# turns it off. Default-off would mean every adopter debugging an empty dropdown
# on day one.


def channel_availability(db: Session) -> dict[str, bool]:
    """The stored overrides only — not the answer. Use `available_channels`."""
    stored = get_config(db, CHANNEL_AVAILABILITY_KEY, None)
    return stored if isinstance(stored, dict) else {}


def available_channels(db: Session):
    """Registered channels this deployment may select, in manifest order."""
    from app.channels.registry import list_channels

    overrides = channel_availability(db)
    return [c for c in list_channels() if overrides.get(c.name, True)]


def channel_available(db: Session, name: str) -> bool:
    """Whether a variant may be created on this channel.

    Two gates, and both matter: the channel must exist on disk at all, and this
    deployment must not have switched it off. An unregistered name answers
    False rather than raising — the caller refuses it, which is ADR-160 point
    8's "refused server-side if requested directly".
    """
    from app.channels.registry import is_registered

    return is_registered(name) and channel_availability(db).get(name, True)


def set_channel_available(db: Session, name: str, enabled: bool) -> dict[str, bool]:
    overrides = channel_availability(db)
    overrides[name] = bool(enabled)
    set_config(db, CHANNEL_AVAILABILITY_KEY, overrides)
    return overrides


# --- per-task model choice (ADR-144 §2) ------------------------------------
# §2 records per-task model selection as the documented direction, with the POC
# shipping one model plus a guide. This is that build, and the argument for it
# is arithmetic rather than taste: tasks sit at very different points on the
# cost/capability curve, and one global setting forces them all to the most
# expensive one.
#
# **A choice within a governed list, never free text** (ADR-140). The list is
# `MODEL_PRICING` — a model the platform cannot price is one whose spend cap
# cannot be enforced before the call, which is the whole basis of ADR-144 §5's
# pre-call gate.


def governed_models() -> list[str]:
    """Models a task may be pointed at, in the order they are priced.

    Excludes the mock adapter's pseudo-model: it exists in the rate table so a
    zero reads as deliberate, not as a model somebody forgot, and it is not
    something a manager selects.
    """
    from app.ai.pricing import MODEL_PRICING

    return [name for name in MODEL_PRICING if not name.startswith("mock")]


def task_models(db: Session) -> dict[str, str]:
    stored = get_config(db, AI_TASK_MODELS_KEY, None)
    return stored if isinstance(stored, dict) else {}


def get_task_model(db: Session, task_key: str) -> str | None:
    """The model this task is pointed at, or None for the deployment default.

    None is a real answer rather than a missing one: a deployment that has
    never thought about per-task models keeps behaving exactly as it did, with
    the adapter's own default. Returning a concrete model here instead would
    freeze today's default into every task the first time anyone opened
    Settings.
    """
    chosen = task_models(db).get(task_key)
    return chosen if chosen in governed_models() else None


def set_task_model(db: Session, task_key: str, model: str | None) -> dict[str, str]:
    """Point a task at a model, or clear it back to the deployment default.

    An unknown model clears rather than stores. The list is governed, so a
    value that is not in it is either a typo or a stale option from a page
    loaded before a model was withdrawn — and storing it would mean a task
    silently pinned to something the platform cannot price.
    """
    chosen = task_models(db)
    if model and model in governed_models():
        chosen[task_key] = model
    else:
        chosen.pop(task_key, None)
    set_config(db, AI_TASK_MODELS_KEY, chosen)
    return chosen


# --- per-task approval mode (ADR-141 §4, playbook 2026-07-31) ---------------
#
# `playbook-strategy.md:120`: "direct write by default — reversible + audited +
# a human can interfere — NOT 'everything is a pending proposal'. Approval is
# instead a **per-task setting** (auto-apply vs require-approval), enabling
# graduated trust."
#
# **A config row rather than a field on `TaskMeta`.** `TaskMeta` is the
# developer-owned scaffold that ships with the task; which tasks a company
# trusts is a manager's decision and changes as trust is earned. The same split
# the permission vocabulary draws — keys are code, composition is data.
AI_TASK_APPROVAL_KEY = "ai_task_approval_modes"

AUTO_APPLY = "auto_apply"
REQUIRE_APPROVAL = "require_approval"
APPROVAL_MODES = (AUTO_APPLY, REQUIRE_APPROVAL)


def task_approval_modes(db: Session) -> dict[str, str]:
    stored = get_config(db, AI_TASK_APPROVAL_KEY, {}) or {}
    return {k: v for k, v in stored.items() if v in APPROVAL_MODES}


def get_task_approval_mode(db: Session, task_key: str) -> str:
    """Whether this task's output is applied directly or held for review.

    **Defaults to `auto_apply`**, and that default is the decision rather than
    a convenience. ADR-140's Context rejects routing every AI action through an
    approval layer because it "buries managers in approvals", and ADR-141 §5's
    guard against the "80 records to approve" problem only holds if the normal
    path does not queue. A company that wants a second pair of eyes on one task
    turns it on for that task.
    """
    return task_approval_modes(db).get(task_key, AUTO_APPLY)


def set_task_approval_mode(db: Session, task_key: str, mode: str | None) -> dict[str, str]:
    """An unrecognised mode clears back to the default rather than storing.

    Same rule as `set_task_model`: a value outside the vocabulary is a typo or a
    stale form, and storing it would leave a task in a state no code branches
    on — which reads as `auto_apply` anyway, but silently and by accident
    rather than by decision.
    """
    modes = task_approval_modes(db)
    if mode == REQUIRE_APPROVAL:
        modes[task_key] = REQUIRE_APPROVAL
    else:
        modes.pop(task_key, None)
    set_config(db, AI_TASK_APPROVAL_KEY, modes)
    return modes


# --- validated writes, for every plane (task-50 B5–B8, C2) -------------------
#
# The rules below lived only in `frontend/router.py`'s form handlers, which
# the SPA is meant to replace (task-50). They move here so the JSON settings API and the
# Jinja page refuse the same things. Parsing a form string stays with the form;
# what a value is *allowed to be* is decided here.


class SettingsInvalid(ValueError):
    """A settings value this deployment must not store. The message says why."""


def known_contribution_types() -> set[str]:
    return set(CONTRIBUTION_WEIGHTS) | set(HALF_LIFE_DAYS)


def save_signal_tuning(
    db: Session, weights: dict[str, float], half_lives: dict[str, float],
) -> None:
    """Replace the weight and half-life overrides (ADR-132's tunable values).

    **Replaces, as the form always did**: a type not named falls back to its
    code default. A type outside the known contribution types is refused — it
    would be stored and read by nothing. A half-life must be positive: decay
    divides by it, so 0 would fail the next affinity computation and a negative
    one would make old signals grow.
    """
    unknown = sorted((set(weights) | set(half_lives)) - known_contribution_types())
    if unknown:
        raise SettingsInvalid(f"Unknown contribution type(s): {', '.join(unknown)}.")
    bad = sorted(t for t, days in half_lives.items() if not days > 0)
    if bad:
        raise SettingsInvalid(f"A half-life must be more than 0 days ({', '.join(bad)}).")
    # **A value equal to its code default is not an override** (2026-10-03).
    # Storing it would pin the default: a later change to the code default
    # would never reach this deployment, and nothing would say so. Both
    # screens send their whole table, so without this every save pinned all.
    set_config(db, SIGNAL_WEIGHTS, {
        t: float(w) for t, w in weights.items() if float(w) != CONTRIBUTION_WEIGHTS.get(t)})
    set_config(db, HALF_LIFE_DAYS_KEY, {
        t: float(d) for t, d in half_lives.items() if float(d) != HALF_LIFE_DAYS.get(t)})


def get_session_lengths(db: Session) -> tuple[int, int]:
    """`(absolute_hours, idle_minutes)`: the company's session lengths, or the
    code defaults (12 hours, 60 minutes), within the safe ranges. One query,
    because the session check asks on every request."""
    from app.auth.service import SESSION_ABSOLUTE_HOURS, SESSION_IDLE_MINUTES

    rows = dict(db.query(AppConfigDB.key, AppConfigDB.value).filter(
        AppConfigDB.key.in_((SESSION_ABSOLUTE_HOURS_KEY, SESSION_IDLE_MINUTES_KEY))).all())

    def within(value, default, bounds):
        try:
            number = int(value) if value is not None else default
        except (TypeError, ValueError):
            number = default
        return max(bounds[0], min(bounds[1], number))

    hours = within(rows.get(SESSION_ABSOLUTE_HOURS_KEY), SESSION_ABSOLUTE_HOURS, SESSION_ABSOLUTE_HOURS_RANGE)
    minutes = within(rows.get(SESSION_IDLE_MINUTES_KEY), SESSION_IDLE_MINUTES, SESSION_IDLE_MINUTES_RANGE)
    return hours, min(minutes, hours * 60)


def save_session_lengths(db: Session, absolute_hours: int, idle_minutes: int) -> None:
    """Set both lengths (ADR-151 addendum 2026-10-11). Refused outside the
    safe ranges, and when the idle timeout is longer than the lifetime."""
    low_h, high_h = SESSION_ABSOLUTE_HOURS_RANGE
    low_m, high_m = SESSION_IDLE_MINUTES_RANGE
    if not low_h <= absolute_hours <= high_h:
        raise SettingsInvalid(f"A session lasts between {low_h} and {high_h} hours.")
    if not low_m <= idle_minutes <= high_m:
        raise SettingsInvalid(f"The idle timeout is between {low_m} and {high_m} minutes.")
    if idle_minutes > absolute_hours * 60:
        raise SettingsInvalid("The idle timeout cannot be longer than the session itself.")
    set_config(db, SESSION_ABSOLUTE_HOURS_KEY, int(absolute_hours))
    set_config(db, SESSION_IDLE_MINUTES_KEY, int(idle_minutes))


def save_max_send_recipients(db: Session, cap: int) -> None:
    if cap <= 0:
        raise SettingsInvalid("The send cap must be at least 1 recipient.")
    set_config(db, MAX_SEND_RECIPIENTS_KEY, int(cap))


def save_send_speed(db: Session, per_hour: int | None) -> None:
    if per_hour is not None and per_hour < LOWEST_SEND_SPEED:
        raise SettingsInvalid(f"The highest speed is at least {LOWEST_SEND_SPEED} mails per hour, or empty for none.")
    set_config(db, SEND_SPEED_KEY, per_hour)


def save_ai_spend_cap(
    db: Session, *, warn_tokens: int | None = None, hard_stop_tokens: int | None = None,
    budget_usd: float | None = None,
) -> dict:
    """Change any of the three; None keeps the current value.

    Token figures must be positive, the budget zero or more (zero is
    meaningful: it removes the money denominator). **A warn threshold above the
    hard stop is refused** rather than stored and clamped on read, which is
    what happened before: a value that cannot do its job should be said no to,
    not quietly rewritten.
    """
    values = dict(get_ai_spend_cap(db))
    for key, value in (("warn_tokens", warn_tokens), ("hard_stop_tokens", hard_stop_tokens)):
        if value is not None:
            if value <= 0:
                raise SettingsInvalid(f"{key} must be more than 0.")
            values[key] = int(value)
    if budget_usd is not None:
        if budget_usd < 0:
            raise SettingsInvalid("The budget cannot be negative.")
        values["budget_usd"] = float(budget_usd)
    if values["warn_tokens"] > values["hard_stop_tokens"]:
        raise SettingsInvalid("The warning threshold cannot be above the hard stop.")
    set_config(db, AI_SPEND_CAP_KEY, values)
    return get_ai_spend_cap(db)


def save_ai_provider(db: Session, name: str) -> None:
    """A governed choice, never free text (ADR-140). Refused rather than
    silently ignored, which is what the form did."""
    if name not in AVAILABLE_AI_PROVIDERS:
        raise SettingsInvalid(
            f"{name!r} is not an AI provider. Choose one of: {', '.join(AVAILABLE_AI_PROVIDERS)}."
        )
    set_config(db, AI_PROVIDER_KEY, name)


def require_known_task(task_key: str):
    """The task's metadata, or SettingsInvalid. A prompt, model or approval
    mode stored for a task that does not exist is configuration for nothing."""
    from app.ai.tasks.registry import get_task

    meta = get_task(task_key)
    if meta is None:
        raise SettingsInvalid(f"There is no AI task {task_key!r}.")
    return meta


def publish_task_prompt(db: Session, task_key: str, body: str):
    """A new, immutable prompt version (ADR-140 §3), for a task that exists."""
    from app.ai.service import publish_prompt

    meta = require_known_task(task_key)
    text = (body or "").strip()
    if not text:
        raise SettingsInvalid("A prompt cannot be empty.")
    missing = [p for p in meta.placeholders if p not in text]
    if missing:
        raise SettingsInvalid(
            f"The prompt must keep {' and '.join(missing)}: that is where the platform puts "
            "what the AI works with. Without it, the AI would answer without having seen it.")
    return publish_prompt(db, task_key, text)


def choose_task_model(db: Session, task_key: str, model: str | None) -> None:
    """Point a task at a governed model, or None for the deployment default.

    `set_task_model` clears an unknown model; a caller that names one is told
    instead, so a typo is not silently a reset.
    """
    require_known_task(task_key)
    if model is not None and model not in governed_models():
        raise SettingsInvalid(
            f"{model!r} is not a governed model. Choose one of: {', '.join(governed_models())}."
        )
    set_task_model(db, task_key, model)


class NoHeldForm(SettingsInvalid):
    """This task's output cannot be held for approval (ADR-140 addendum 2026-10-16)."""


def choose_task_approval_mode(db: Session, task_key: str, mode: str) -> None:
    meta = require_known_task(task_key)
    if mode not in APPROVAL_MODES:
        raise SettingsInvalid(f"{mode!r} is not an approval mode: {', '.join(APPROVAL_MODES)}.")
    if mode == REQUIRE_APPROVAL and not meta.held_form:
        raise NoHeldForm(
            f"{meta.label} has no approval step: its output only appears where a person "
            "takes it themselves, so there is nothing to hold."
        )
    set_task_approval_mode(db, task_key, mode)


def get_ai_budget_period(db: Session) -> str:
    value = get_config(db, AI_BUDGET_PERIOD_KEY, None)
    return value if value in AI_BUDGET_PERIODS else DEFAULT_AI_BUDGET_PERIOD


def save_ai_budget_period(db: Session, period: str) -> None:
    """How often the AI cap refills: month, quarter, year, or lifetime (never)."""
    if period not in AI_BUDGET_PERIODS:
        raise SettingsInvalid(f"The AI budget period is one of: {', '.join(AI_BUDGET_PERIODS)}.")
    set_config(db, AI_BUDGET_PERIOD_KEY, period)


def ai_budget_status(db: Session) -> dict:
    """The cap and where spend stands against it — computed once, for every
    screen, so no client re-derives "remaining" or "over the warning"."""
    from app.ai.service import period_start, spend_to_date, tokens_used

    cap = get_ai_spend_cap(db)
    used = tokens_used(db)
    return {
        # The period the figures cover (task-345): they refill at its start.
        "period": get_ai_budget_period(db),
        "period_start": period_start(db),
        "cap": cap,
        "tokens_used": used,
        "spend": spend_to_date(db),
        "tokens_remaining": max(0, cap["hard_stop_tokens"] - used),
        "used_pct": min(100, round(used / max(1, cap["hard_stop_tokens"]) * 100)),
        "over_warn": used >= cap["warn_tokens"],
    }
