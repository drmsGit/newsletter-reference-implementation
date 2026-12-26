import logging
import os

from sqlalchemy import func, or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.group_lookups import remembered
from app.campaigns.db_models import ModuleInstanceDB, DecisionResolutionDB
from app.content.db_models import (
    ContentRecordDB,
    CategoryDB,
    CategoryRelationDB,
    ContentCategoryAssignmentDB,
    ContentChannelReadinessDB,
    ContentVersionDB,
)
from app.content.models import ContentListItem, ContentRecord, Category, CategoryRelation, ContentVersion
from app.overrides.db_models import ContentOverrideDB


class ContentRecordHasHistoryError(Exception):
    """
    Hard block, never bypassable — the content record has real decision or
    override history. Hard-deleting it would corrupt that audit trail, so
    unlike the soft/reassignable relations below, no force flag overrides
    this (consistent with the "never hard-delete anything with historical
    usage" leaning in the still-open data-lifecycle Needs-ADR item).
    """


class HasRelationsError(Exception):
    """Soft block — reassignable relations exist; force=True bypasses."""

    def __init__(self, message: str, counts: dict[str, int]):
        self.counts = counts
        super().__init__(message)


def to_content_record(record: ContentRecordDB) -> ContentRecord:
    return ContentRecord(
        id=record.id,
        title=record.title,
        description=record.description,
        content=record.content or {},
        status=record.status,
        updated_at=record.updated_at,
        language=record.language,
    )


def publish_state(db: Session, record: ContentRecordDB) -> tuple[int | None, bool]:
    """`(latest version number, whether the live content differs from it)`
    (task-257). A send uses the latest version, so "differs" means the next
    send would not carry what the record says now. Nothing published counts as
    differing: a send would refuse it outright (`UnpublishedContentError`)."""
    latest = (
        db.query(ContentVersionDB)
        .filter(ContentVersionDB.content_record_id == record.id)
        .order_by(ContentVersionDB.version_number.desc())
        .first()
    )
    if latest is None:
        return None, True
    return latest.version_number, (latest.content or {}) != (record.content or {})


def get_content_record(
    db: Session, content_id: int, *, brand_id: int
) -> ContentRecordDB | None:
    """One content record, **selected** within a brand (ADR-172 points 4-6).

    The brand is part of the query rather than a check after it: a record
    belonging to another brand is not found, rather than found and then
    refused. There is no moment where the row is in hand and something still
    has to remember to say no.

    Keyword-only and without a default, because this function took no brand at
    all until 2026-09-19 and could not be scoped by its callers even when they
    wanted to. A positional would have let an existing argument slide into the
    slot; a default would have reintroduced the thing being removed.
    """
    return (
        db.query(ContentRecordDB)
        .filter(
            ContentRecordDB.id == content_id,
            ContentRecordDB.brand_id == brand_id,
        )
        .first()
    )


# **The category vocabulary is deliberately NOT brand-scoped, and this file is
# therefore deliberately swept in half.** ADR-150's 2026-09-15 addendum: the
# vocabulary is global, and `content_category_assignments` carries no
# `brand_id` because it hangs off `content_records` and is per-brand
# transitively. So `list_categories`, `create_category`, `delete_category` and
# the four relation functions take no brand and must not be "fixed" to take
# one — ADR-172 point 5 refuses new brand columns on exactly this reasoning.
#
# Said here because a sweep that changes ten functions in a file and leaves
# eight alone reads as an oversight to the next person, and the next person
# will be right to check.

# Content lifecycle statuses. Deliberately only two: deactivation exists to stop a
# record being *newly selected* without breaking anything that already references
# it. A richer vocabulary (e.g. "archived") belongs to the general data-lifecycle
# ADR rather than being invented here — see docs/backlog.md.
CONTENT_STATUSES = ("active", "inactive")


def content_field_groups() -> dict[str, tuple[str, ...]]:
    """The channel field groups a caller can claim authority over.

    **A caller may only clear what it was offering.** That is the whole rule,
    and it exists because an absent field and a cleared one are
    indistinguishable otherwise: a screen rendered with push switched off sends
    no push fields, and rebuilding `content` from what arrived would erase push
    copy on every edit made while push was off. The Jinja form carries the same
    signal as `channel_sections_present`; the JSON plane carries it as `groups`.

    **Derived, as of 2026-09-28 — this was a hardcoded table and the docstring
    said where it belonged.** It read: *"Declared here rather than derived from
    the channel manifests, which is where it belongs and is not cheap today …
    when that list exists, this table should read from it rather than repeat
    it."* [[ADR-177]] made that list, so it does.

    A field is a catalogue field when at least one `cms: true` module reads it —
    a definition nobody had written down until the collapse forced it. The
    grouping is by the field's **declared** channel, never by the directory its
    module sits in (ADR-177's 2026-09-28 addendum).

    The old table and this function returned identical results at the moment of
    the change, on both channels, and a test pins the values literally so a
    later edit to `storage/fields.json` cannot move them unnoticed.
    """
    from pathlib import Path

    from app.modules.registry import MODULES_DIR, list_manifests

    groups: dict[str, set[str]] = {}
    for channel_dir in sorted(p for p in Path(MODULES_DIR).iterdir() if p.is_dir()):
        for manifest in list_manifests(channel_dir.name):
            if not manifest.cms:
                continue
            for var in manifest.variables:
                # A field typed in the module is no catalogue field (ADR-179's
                # 2026-10-04 addendum): a record never carries it.
                if var.channel and var.source == "content":
                    groups.setdefault(var.channel, set()).add(var.name)
    return {channel: tuple(sorted(names)) for channel, names in groups.items()}


#: Groups where an EMPTY value means "remove the key", not "store an empty one".
#:
#: An absent push field means nothing was written for push; a stored `""`
#: would say somebody wrote push copy and left it blank — the difference
#: between "not prepared for push" and "prepared with nothing in it". The
#: Jinja record page reads exactly that ("Nothing written for this channel
#: yet" is key presence). It once also guarded readiness, when ADR-161 point
#: 7's rider defined that as "push fields not empty"; readiness is a person's
#: mark since ADR-174, so that reason is gone and this one stands. Email
#: carries no such distinction, so an empty string there is stored as written.
#:
#: This asymmetry is deliberate and was preserved rather than tidied when the
#: rule moved out of the router: unifying on "always remove" would be simpler
#: and would change what `create_content` and the render path see, which is a
#: separate decision from where the rule lives.
PRESENCE_SIGNIFICANT_GROUPS = frozenset({"push"})


def without_empty_presence_fields(content: dict | None) -> dict:
    """`content` with every empty presence-significant field removed (task-50, B18).

    The write-side half of `PRESENCE_SIGNIFICANT_GROUPS`. `merge_content_fields`
    holds the rule for a partial edit; this holds it for a record written
    whole — `create_content` and `update_content_record`, which `POST /content/`
    and `PUT /content/{id}` reach with the client's dict verbatim. Until
    2026-10-02 the rule was enforced only by the Jinja form's own loop, so a
    JSON client posting `"push_title": ""` stored blank push copy, and the
    Jinja UI's deletion would have taken the only enforcement with it.

    Values are stripped when kept, as the merge does. Keys in no group are
    untouched; the input is not mutated.
    """
    cleaned = dict(content or {})
    known = content_field_groups()
    for group in PRESENCE_SIGNIFICANT_GROUPS:
        for name in known.get(group, ()):
            if name not in cleaned:
                continue
            value = cleaned[name]
            text = value.strip() if isinstance(value, str) else value
            if not text:
                cleaned.pop(name)
            else:
                cleaned[name] = text
    return cleaned


def catalogue_fields() -> list[dict]:
    """Every field a content record can usefully carry, with its definition.

    **A subset of `storage/fields.json`, not all of it**, and the distinction
    matters: that file defines every variable any module names, including the
    `cms: false` ones — `subject`, `preheader`, `label`, `url`. A content record
    carrying those would be filling in copy nothing ever reads, because a static
    module takes its values from `module_data`. So the catalogue's fields are
    the ones at least one `cms: true` module reads, which is the same rule
    `content_field_groups()` applies and the same one the hardcoded table
    encoded before either existed.

    `required` is deliberately absent. It is a property of *(module, field)*
    ([[ADR-177]]) — one module demands `body_medium` and another never mentions
    it — so the catalogue has no single truth to report and the composer asks
    `GET /modules` instead.

    **In the modules' declared order, not by name** (task-276; the Manager
    Workflow interview, Q2: "fields appear in the manifest's declared order").
    Several modules declare their own order, so they are merged with
    `merge_declared_orders`, which keeps every module's order where they agree.
    """
    from pathlib import Path

    from app.modules.registry import MODULES_DIR, field_definitions, list_manifests

    sequences: list[list[str]] = []
    for channel_dir in sorted(p for p in Path(MODULES_DIR).iterdir() if p.is_dir()):
        for manifest in sorted(list_manifests(channel_dir.name), key=lambda m: m.name):
            if manifest.cms:
                sequences.append([v.name for v in manifest.variables if v.source == "content"])

    defined = field_definitions()
    return [{"name": name, **defined.get(name, {})} for name in merge_declared_orders(sequences)]


def merge_declared_orders(sequences: list[list[str]]) -> list[str]:
    """One order for fields that several modules each declare in their own
    order, keeping every module's order where they agree (decided with the user
    2026-10-05, task-276).

    The modules are taken in the order given — by channel, then module name.
    Each field the first time it is seen goes right after the field before it
    in its own module; if that one is not placed yet, before the next field of
    its module that is; failing both, at the end. So a field every module puts
    last ("Button link") stays last, and where two modules disagree the one
    taken first wins.
    """
    merged: list[str] = []
    for sequence in sequences:
        for index, name in enumerate(sequence):
            if name in merged:
                continue
            previous = sequence[index - 1] if index else None
            if previous in merged:
                merged.insert(merged.index(previous) + 1, name)
                continue
            following = next((later for later in sequence[index + 1:] if later in merged), None)
            if following is not None:
                merged.insert(merged.index(following), name)
            else:
                merged.append(name)
    return merged


def merge_content_fields(
    existing: dict | None, incoming: dict, *, groups: list[str],
) -> dict:
    """Merge submitted fields onto stored content, honouring what was offered.

    `groups` names the field groups the caller is authoritative for. A key in a
    group that was not offered is left exactly as it was found; a key in an
    offered group is written, or removed when the group is presence-significant
    and the value is empty. Keys in no group at all are always preserved —
    content is an open dict and a merge must not be a silent schema.

    Pure: takes dicts and returns a new one, so the rule can be tested without
    a database or a request. It was reachable only through a form until
    2026-09-20, which is why a JSON client could not have honoured it.
    """
    merged = dict(existing or {})
    for group in groups:
        known = content_field_groups()
        fields = known.get(group)
        if fields is None:
            raise ValueError(
                f"'{group}' is not a content field group. Known groups: "
                f"{', '.join(sorted(known))}."
            )
        presence_significant = group in PRESENCE_SIGNIFICANT_GROUPS
        for name in fields:
            if name not in incoming:
                continue
            value = incoming[name]
            if not presence_significant:
                # Stored as written. **Not stripped**, because it was not
                # stripped before this rule moved out of the router and moving
                # a rule is not the moment to change it. Whether email copy
                # should be trimmed is a real question and a separate one.
                merged[name] = value
                continue
            text = value.strip() if isinstance(value, str) else value
            if not text:
                merged.pop(name, None)
            else:
                merged[name] = text
    return merged


class ContentImageInvalid(ValueError):
    """An image field holding something that is not a library image of this
    brand or an https address (ADR-197 point 7)."""


def refuse_bad_images(db: Session, content: dict, brand_id: int, previous: dict | None = None) -> None:
    """Raise ContentImageInvalid naming every image field that may not hold
    its value. **Only a value that changes is judged**: a record stored before
    this rule (the seed's relative addresses) must stay editable in its other
    fields, and its image renders as it always did."""
    from app.assets.resolve import check, content_image_fields

    previous = previous or {}
    problems = [f"{name}: {problem}" for name in content_image_fields()
                if (content or {}).get(name) != previous.get(name)
                and (problem := check(db, (content or {}).get(name), brand_id))]
    if problems:
        raise ContentImageInvalid("; ".join(problems))


class ContentTextInvalid(ContentImageInvalid):
    """A text naming an entry the brand's dictionary lacks, or one in a link
    (ADR-199). A subclass so it is answered where an image refusal is: both are
    a field that may not hold what it was given (422)."""


def refuse_bad_texts(db: Session, content: dict, brand_id: int, previous: dict | None = None) -> None:
    from app.expressions.checks import content_kinds, text_problems

    kinds, alts = content_kinds()
    problems = text_problems(db, brand_id, content, kinds, alts=alts, previous=previous)
    if problems:
        raise ContentTextInvalid("; ".join(f"{field}: {why}" for field, why in problems))


def update_content_record(
    db: Session,
    content_id: int,
    title: str,
    content: dict,
    description: str | None = None,
    *,
    brand_id: int,
    expected_updated_at=None,
) -> ContentRecord | None:
    # `status` is intentionally not updatable here — editing a record must not be
    # able to silently reactivate it. Use set_content_status().
    from app.campaigns.service import refuse_stale

    record = get_content_record(db, content_id, brand_id=brand_id)
    if record is None:
        return None
    # The variant editor saves catalogue fields on blur (task-257): a stale
    # write is refused rather than overwriting somebody else's newer edit.
    refuse_stale(db, record, expected_updated_at, "content record")
    refuse_bad_images(db, content, brand_id, record.content)
    refuse_bad_texts(db, content, brand_id, record.content)
    record.title = title
    record.description = description
    record.content = without_empty_presence_fields(content)
    db.commit()
    db.refresh(record)
    return to_content_record(record)


def set_content_status(
    db: Session,
    content_id: int,
    status: str,
    *,
    brand_id: int,
) -> ContentRecord | None:
    """Activate or deactivate a content record.

    Deactivating is the safe alternative to deleting: the record keeps its id, so
    module instances, decision resolutions and snapshots that already point at it
    still render, while the decision strategies (which filter on
    `status == "active"`) stop resolving to it and the module content picker stops
    offering it.
    """
    if status not in CONTENT_STATUSES:
        raise ValueError(
            f"Unknown content status '{status}'. "
            f"Expected one of: {', '.join(CONTENT_STATUSES)}"
        )
    record = get_content_record(db, content_id, brand_id=brand_id)
    if record is None:
        return None
    record.status = status
    db.commit()
    db.refresh(record)
    return to_content_record(record)


def page_content_records(
    db: Session, params, *, brand_id: int, q: str | None = None, status: str | None = None,
    category_id: int | None = None, ready_for: str | None = None,
):
    """One ADR-185 page of the brand's content records, narrowed by title or
    description (part, any case), status, category and the channel a record is
    marked ready for (task-283) — the same filters for rows and total.

    A category means a direct assignment, the meaning a decision slot's
    `candidate_query` gives it: no expansion to child categories (ADR-175
    addendum 2026-10-04, point 4). With one, rows come by the record's score in
    it, highest first, then newest (point 5); without, newest first."""
    from app.pagination import page_of_query

    # The latest published version per record, in one grouped subquery for the
    # whole page rather than a query per row (task-268).
    latest = (
        db.query(
            ContentVersionDB.content_record_id.label("content_id"),
            func.max(ContentVersionDB.version_number).label("number"),
        )
        .group_by(ContentVersionDB.content_record_id)
        .subquery()
    )
    query = (
        db.query(ContentRecordDB, latest.c.number)
        .outerjoin(latest, latest.c.content_id == ContentRecordDB.id)
        .filter(ContentRecordDB.brand_id == brand_id)
    )
    if (q or "").strip():
        term = q.strip()
        query = query.filter(or_(
            ContentRecordDB.title.icontains(term, autoescape=True),
            ContentRecordDB.description.icontains(term, autoescape=True),
        ))
    if status:
        query = query.filter(ContentRecordDB.status == status)
    if ready_for:
        query = query.filter(
            db.query(ContentChannelReadinessDB.id)
            .filter(ContentChannelReadinessDB.content_id == ContentRecordDB.id,
                    ContentChannelReadinessDB.channel == ready_for)
            .exists()
        )
    # Ids rise with creation (the table records no creation time), so newest
    # first is id descending, which is also the tie-breaker (ADR-185 point 4).
    order = [ContentRecordDB.id.desc()]
    if category_id is not None:
        # One row per record: (content, category) is unique. The vocabulary is
        # global and the brand filter above keeps the rows the brand's own
        # (ADR-150 addendum 2026-09-15).
        query = query.join(
            ContentCategoryAssignmentDB,
            ContentCategoryAssignmentDB.content_id == ContentRecordDB.id,
        ).filter(ContentCategoryAssignmentDB.category_id == category_id)
        order.insert(0, ContentCategoryAssignmentDB.score.desc())

    def convert_all(rows) -> list[ContentListItem]:
        # Which channels each record on the page is ready for, in one query
        # for the page rather than one per row.
        ready: dict[int, list[str]] = {}
        ids = [record.id for record, _ in rows]
        if ids:
            for content_id, channel in (
                db.query(ContentChannelReadinessDB.content_id, ContentChannelReadinessDB.channel)
                .filter(ContentChannelReadinessDB.content_id.in_(ids))
                .order_by(ContentChannelReadinessDB.channel)
            ):
                ready.setdefault(content_id, []).append(channel)
        return [
            ContentListItem(**to_content_record(record).model_dump(), latest_version_number=number,
                            ready_for=ready.get(record.id, []))
            for record, number in rows
        ]

    return page_of_query(query, params, *order, convert_all=convert_all)


def list_all_content_records(db: Session) -> list[ContentRecord]:
    """Every content record, across every brand.

    The escape hatch ADR-172 point 4 owes to the callers that legitimately have
    no working brand: a platform-wide count, a migration, a seed, a test.
    Deliberately ugly to reach for, and counted — `test_brand_boundary.py`
    asserts the set of `list_all_*` functions exactly, so a fourth is an edit
    somebody has to justify rather than a convenience that arrives while
    somebody was fixing something else.

    **Not for routes.** Every request has a working brand (point 1), so a
    router calling this is not a caller that spans brands; it is one that had a
    brand and did not use it. A test asserts no router mentions it.
    """
    return [to_content_record(record) for record in db.query(ContentRecordDB).all()]


def list_categories(db: Session) -> list[Category]:
    records = db.query(CategoryDB).all()

    return [
        Category(
            id=record.id,
            name=record.name,
            type=record.type,
        )
        for record in records
    ]


def list_categories_for_content(
    db: Session, content_id: int, *, brand_id: int
) -> list[Category]:
    """The categories assigned to one record, within a brand.

    The assignment row carries no `brand_id` and does not need one — ADR-150's
    2026-09-15 addendum: it hangs off `content_records`, so which content is
    Beach is already per-brand transitively. ADR-172 point 5 is that principle
    turned into a join: the chain `assignment -> content_record -> brand` is
    walked in the selecting query, so a record in another brand yields an empty
    list exactly as a record with no categories does.
    """
    category_records = (
        db.query(CategoryDB)
        .join(
            ContentCategoryAssignmentDB,
            CategoryDB.id == ContentCategoryAssignmentDB.category_id,
        )
        .join(
            ContentRecordDB,
            ContentRecordDB.id == ContentCategoryAssignmentDB.content_id,
        )
        .filter(
            ContentCategoryAssignmentDB.content_id == content_id,
            ContentRecordDB.brand_id == brand_id,
        )
        .all()
    )

    return [
        Category(
            id=category.id,
            name=category.name,
            type=category.type,
        )
        for category in category_records
    ]


logger = logging.getLogger(__name__)

#: Values that switch the first-start demo records off (task-347.2).
_OFF = {"0", "false", "no", "off"}
_ON = {"", "1", "true", "yes", "on"}


def seed_demo_content_on_start(db: Session) -> None:
    """At startup: the two demo records, unless `SEED_DEMO_CONTENT` is off.

    Unset keeps today's behaviour, so development and the tests do not change;
    the own install's compose file sets it off, so a real installation starts
    with only its first administrator and default brand (Own Install final
    design pass, decision 3). A value it does not recognise keeps the records
    and warns, so a typo cannot change behaviour without a trace. Logged by
    name, never more (ADR-152 point 5).
    """
    value = (os.environ.get("SEED_DEMO_CONTENT") or "").strip().lower()
    if value in _OFF:
        logger.info("startup: SEED_DEMO_CONTENT is off, no demo content seeded")
        return
    if value not in _ON:
        logger.warning("startup: SEED_DEMO_CONTENT has a value that is neither on nor off; demo content stays on")
    create_demo_content_if_empty(db)


def create_demo_content_if_empty(db: Session) -> None:
    existing_count = db.query(ContentRecordDB).count()

    if existing_count > 0:
        return

    # Content carries a NOT NULL brand since ADR-150 point 2, so the default
    # brand must already exist. `main.py` calls `bootstrap_auth` before this
    # for that reason — the reverse order was harmless until 2026-09-15 and is
    # now a crash on first boot against an empty database.
    from app.auth.service import ensure_default_brand

    brand_id = ensure_default_brand(db).id

    mallorca = ContentRecordDB(
        title="Mallorca Beach Walk",
        description="A reusable content record about beach walks in Mallorca.",
        content={
            "headline_medium": "Mallorca Beach Walk",
            "body_medium": "A reusable content record about beach walks in Mallorca.",
            "button_label": "Read more",
        },
        status="active",
        brand_id=brand_id,
    )
    rome = ContentRecordDB(
        title="Rome City Weekend",
        description="A reusable content record about a cultural weekend in Rome.",
        content={
            "headline_medium": "Rome City Weekend",
            "body_medium": "A reusable content record about a cultural weekend in Rome.",
            "button_label": "Read more",
        },
        status="active",
        brand_id=brand_id,
    )
    tenerife = ContentRecordDB(
        title="Tenerife Nature Escape",
        description="A reusable content record about nature experiences on Tenerife.",
        content={
            "headline_medium": "Tenerife Nature Escape",
            "body_medium": "A reusable content record about nature experiences on Tenerife.",
            "button_label": "Read more",
        },
        status="active",
        brand_id=brand_id,
    )

    beach = CategoryDB(name="Beach", type="main")
    city = CategoryDB(name="City", type="main")
    nature = CategoryDB(name="Nature", type="main")

    db.add_all([mallorca, rome, tenerife, beach, city, nature])
    db.commit()

    assignments = [
        ContentCategoryAssignmentDB(content_id=mallorca.id, category_id=beach.id, score=10),
        ContentCategoryAssignmentDB(content_id=rome.id, category_id=city.id, score=10),
        ContentCategoryAssignmentDB(content_id=tenerife.id, category_id=nature.id, score=10),
        ContentCategoryAssignmentDB(content_id=tenerife.id, category_id=beach.id, score=5),
    ]

    db.add_all(assignments)
    db.commit()

def create_content(
    db: Session,
    title: str,
    content: dict,
    brand_id: int,
    description: str | None = None,
) -> ContentRecord:
    refuse_bad_images(db, content, brand_id)
    refuse_bad_texts(db, content, brand_id)

    record = ContentRecordDB(
        title=title,
        description=description,
        content=without_empty_presence_fields(content),
        status="active",
        brand_id=brand_id,
    )

    db.add(record)
    db.commit()
    db.refresh(record)

    return to_content_record(record)

#: What a category is: a main one, or a sub one that sits under others.
CATEGORY_TYPES = ("main", "sub")


def _category_name(name) -> str:
    name = (name or "").strip() if isinstance(name, str) else ""
    if not name or len(name) > 255:
        raise ValueError("A category needs a name of up to 255 characters.")
    return name


def _category_type(type) -> str:
    if type not in CATEGORY_TYPES:
        raise ValueError(f"A category is {' or '.join(CATEGORY_TYPES)}.")
    return type


def create_category(
    db: Session,
    name: str,
    type: str = "main",
) -> Category:
    category = CategoryDB(
        name=_category_name(name),
        type=_category_type(type),
    )

    db.add(category)
    db.commit()
    db.refresh(category)

    return Category(
        id=category.id,
        name=category.name,
        type=category.type,
    )


def to_category_relation(record: CategoryRelationDB) -> CategoryRelation:
    return CategoryRelation(
        id=record.id,
        parent_category_id=record.parent_category_id,
        child_category_id=record.child_category_id,
        relation_type=record.relation_type,
        created_at=record.created_at,
    )


def _would_create_cycle(db: Session, parent_category_id: int, child_category_id: int) -> bool:
    """
    True if adding parent_category_id -> child_category_id would close a
    direct or transitive parent_child loop — i.e. parent_category_id is
    already reachable by walking down existing child edges starting at
    child_category_id. Multi-parent taxonomies stay fully allowed; only an
    actual cycle is rejected.
    """
    if parent_category_id == child_category_id:
        return True

    visited: set[int] = set()
    stack = [child_category_id]

    while stack:
        current = stack.pop()
        if current == parent_category_id:
            return True
        if current in visited:
            continue
        visited.add(current)

        children = (
            db.query(CategoryRelationDB.child_category_id)
            .filter(CategoryRelationDB.parent_category_id == current)
            .all()
        )
        stack.extend(row[0] for row in children)

    return False


def change_category(db: Session, category_id: int, *, name: str | None = None,
                    type: str | None = None) -> tuple[Category, dict] | None:
    """Rename a category or change its type (task-359). The taxonomy is shared
    by every brand (ADR-150), so a change reaches all of them, as a delete
    always has. Returns the category and what changed, or None."""
    category = db.get(CategoryDB, category_id)
    if category is None:
        return None
    changed = {}
    if name is not None and (new := _category_name(name)) != category.name:
        changed["name"] = {"from": category.name, "to": new}
        category.name = new
    if type is not None and (new := _category_type(type)) != category.type:
        changed["type"] = {"from": category.type, "to": new}
        category.type = new
    db.commit()
    db.refresh(category)
    return Category(id=category.id, name=category.name, type=category.type), changed


def create_category_relation(
    db: Session,
    parent_category_id: int,
    child_category_id: int,
    relation_type: str = "parent_child",
) -> CategoryRelation:
    if relation_type == "parent_child" and _would_create_cycle(db, parent_category_id, child_category_id):
        raise ValueError(
            f"Relating category {parent_category_id} as parent of {child_category_id} "
            "would create a parent_child cycle"
        )

    relation = CategoryRelationDB(
        parent_category_id=parent_category_id,
        child_category_id=child_category_id,
        relation_type=relation_type,
    )

    db.add(relation)
    db.commit()
    db.refresh(relation)

    return to_category_relation(relation)


def list_category_relations(db: Session) -> list[CategoryRelation]:
    records = db.query(CategoryRelationDB).all()

    return [to_category_relation(record) for record in records]


def list_parent_relations_for_category(
    db: Session,
    child_category_id: int,
) -> list[CategoryRelation]:
    records = (
        db.query(CategoryRelationDB)
        .filter(CategoryRelationDB.child_category_id == child_category_id)
        .all()
    )

    return [to_category_relation(record) for record in records]


def list_child_relations_for_category(
    db: Session,
    parent_category_id: int,
) -> list[CategoryRelation]:
    records = (
        db.query(CategoryRelationDB)
        .filter(CategoryRelationDB.parent_category_id == parent_category_id)
        .all()
    )

    return [to_category_relation(record) for record in records]


def delete_category_relation(db: Session, relation_id: int) -> bool:
    relation = db.query(CategoryRelationDB).filter(CategoryRelationDB.id == relation_id).first()
    if relation is None:
        return False
    db.delete(relation)
    db.commit()
    return True


def delete_category_assignment(
    db: Session, content_id: int, assignment_id: int, *, brand_id: int,
) -> dict | None:
    """Remove one category from one content record — selected through the
    record, within the brand (task-241, ADR-172 points 4-6). Returns what was
    removed, score included, for the audit entry (task-275), or None.

    It took only the assignment id until 2026-10-02, so anyone with
    `content.manage` in any brand could delete any brand's assignment by
    guessing an integer. An assignment on another record, or a record in
    another brand, is not found.
    """
    assignment = (
        db.query(ContentCategoryAssignmentDB)
        .join(ContentRecordDB, ContentRecordDB.id == ContentCategoryAssignmentDB.content_id)
        .filter(
            ContentCategoryAssignmentDB.id == assignment_id,
            ContentCategoryAssignmentDB.content_id == content_id,
            ContentRecordDB.brand_id == brand_id,
        )
        .first()
    )
    if assignment is None:
        return None
    removed = assignment_summary(db, assignment)
    db.delete(assignment)
    db.commit()
    return removed


# --- readiness per channel, and machine ready (task-283) -----------------------
# ADR-174 and ADR-179, their addenda of 2026-10-05.

def _channel_or_refuse(channel: str):
    from app.channels.registry import get_channel

    manifest = get_channel(channel)
    if manifest is None:
        raise LookupError(f"No channel '{channel}'")
    return manifest


def fields_a_record_must_fill(manifest, hidden=()) -> list[str]:
    """The fields a content record must fill for `manifest`'s module to render:
    required when shown (ADR-187 point 6, `required_when_shown`), sourced from
    content, not envelope. One definition for the readiness warning and slot
    candidacy (`decision.strategies.base.candidate_query`), so the two never
    disagree about what "required" means. `hidden` is the module's hidden list;
    the readiness warning has no module, so it passes none."""
    from app.modules.registry import required_when_shown

    required = set(required_when_shown(manifest, hidden))
    return [v.name for v in manifest.variables if v.name in required and v.source == "content" and not v.envelope]


def readiness_warning(content: dict | None, channel: str) -> str | None:
    """Why a mark for `channel` is doubtful, or None (ADR-174 addendum point 4).

    It warns when the record can fill **no** module of the channel — every
    catalogue module of it lacks a field it requires — and says what each kind
    of module needs. `required` belongs to a module (ADR-177 point 4), so a gap
    for one specific module is the picker's fit note's job, not this. A
    channel with no catalogue module never warns.
    """
    from app.modules.registry import field_definitions, list_manifests

    content = content or {}
    labels = {name: spec.get("label") or name for name, spec in field_definitions().items()}

    def filled(name: str) -> bool:
        value = content.get(name)
        return value is not None and not (isinstance(value, str) and not value.strip())

    modules = sorted((m for m in list_manifests(channel) if m.cms), key=lambda m: m.name)
    needs = [(m, fields_a_record_must_fill(m)) for m in modules]
    if not needs or any(all(filled(name) for name in required) for _, required in needs):
        return None
    _channel_or_refuse(channel)
    # Named as the record page heads its channel sections ("Push", "Email"),
    # not by the channel manifest's longer label ("Push notification").
    title = channel.capitalize()
    if len(needs) == 1:
        missing = [labels[name] for name in needs[0][1] if not filled(name)]
        return f"Marked ready for {title}, but {_and(missing)} {'is' if len(missing) == 1 else 'are'} empty"
    by_requirement: dict[tuple[str, ...], list[str]] = {}
    for module, required in needs:
        by_requirement.setdefault(tuple(n for n in required if not filled(n)), []).append(module.label)
    parts = [
        f"{_and(names)} {'needs' if len(names) == 1 else 'need'} {_and([labels[n] for n in missing])}"
        for missing, names in by_requirement.items()
    ]
    return f"Marked ready for {title}, but no {title} module can use it: {'; '.join(parts)}"


def _and(items: list[str]) -> str:
    return items[0] if len(items) == 1 else f"{', '.join(items[:-1])} and {items[-1]}"


def readiness_of(db: Session, record: ContentRecordDB) -> list[dict]:
    """The channels `record` is marked ready for, each with who, when and its warning."""
    rows = (
        db.query(ContentChannelReadinessDB)
        .filter(ContentChannelReadinessDB.content_id == record.id)
        .order_by(ContentChannelReadinessDB.channel)
        .all()
    )
    return [
        {"channel": row.channel, "marked_by": row.marked_by, "marked_at": row.marked_at,
         "warning": readiness_warning(record.content, row.channel)}
        for row in rows
    ]


def mark_ready(db: Session, content_id: int, channel: str, *, marked_by: str, brand_id: int):
    """Mark a record ready for a channel (ADR-174 point 1). Marking again keeps
    the first mark's who and when. Returns (row, created), or None if the
    record is not the brand's. An unknown channel raises LookupError."""
    _channel_or_refuse(channel)
    if get_content_record(db, content_id, brand_id=brand_id) is None:
        return None
    existing = (
        db.query(ContentChannelReadinessDB)
        .filter(ContentChannelReadinessDB.content_id == content_id,
                ContentChannelReadinessDB.channel == channel)
        .first()
    )
    if existing is not None:
        return existing, False
    row = ContentChannelReadinessDB(content_id=content_id, channel=channel, marked_by=marked_by)
    db.add(row)
    try:
        db.commit()
    except IntegrityError:
        # A concurrent mark won the race; the unique constraint caught it.
        db.rollback()
        return mark_ready(db, content_id, channel, marked_by=marked_by, brand_id=brand_id)
    db.refresh(row)
    return row, True


def unmark_ready(db: Session, content_id: int, channel: str, *, brand_id: int) -> dict | None:
    """Remove a channel mark. Returns the mark as it was (for the audit entry),
    or None if there was none or the record is not the brand's."""
    _channel_or_refuse(channel)
    if get_content_record(db, content_id, brand_id=brand_id) is None:
        return None
    row = (
        db.query(ContentChannelReadinessDB)
        .filter(ContentChannelReadinessDB.content_id == content_id,
                ContentChannelReadinessDB.channel == channel)
        .first()
    )
    if row is None:
        return None
    # Not `marked_by`: it is a person's label, an email address, and the audit
    # log holds internal identifiers only (task-52). Who marked it is the
    # actor of the `content.ready_marked` entry before this one.
    was = {"channel": row.channel, "marked_at": row.marked_at.isoformat() if row.marked_at else None}
    db.delete(row)
    db.commit()
    return was


def set_machine_ready(db: Session, content_id: int, value: bool, *, brand_id: int):
    """Turn machine ready on or off (ADR-179 point 2). Returns (record, previous)
    or None. Who may call this is the route's question: people only."""
    record = get_content_record(db, content_id, brand_id=brand_id)
    if record is None:
        return None
    previous = bool(record.machine_ready)
    record.machine_ready = value
    db.commit()
    db.refresh(record)
    return record, previous


def check_score(score) -> None:
    """Refuse a category score outside 1-10 (ADR-080's 2026-10-04 addendum).
    Zero is refused with the rest: "no relevance" is no assignment at all."""
    from app.content.models import SCORE_MAX, SCORE_MIN

    if not isinstance(score, int) or isinstance(score, bool) or not SCORE_MIN <= score <= SCORE_MAX:
        raise ValueError(
            f"A category score is a whole number from {SCORE_MIN} to {SCORE_MAX}, not {score!r}"
        )


def set_assignment_score(
    db: Session, content_id: int, assignment_id: int, score: int, *, brand_id: int,
) -> tuple[dict, dict] | None:
    """Change one assignment's score in place (task-278), selected through the
    record within the brand, as `delete_category_assignment` is. Returns the
    assignment before and after, for the audit entry, or None if not found."""
    check_score(score)
    assignment = (
        db.query(ContentCategoryAssignmentDB)
        .join(ContentRecordDB, ContentRecordDB.id == ContentCategoryAssignmentDB.content_id)
        .filter(
            ContentCategoryAssignmentDB.id == assignment_id,
            ContentCategoryAssignmentDB.content_id == content_id,
            ContentRecordDB.brand_id == brand_id,
        )
        .first()
    )
    if assignment is None:
        return None
    before = assignment_summary(db, assignment)
    assignment.score = score
    db.commit()
    db.refresh(assignment)
    return before, assignment_summary(db, assignment)


def assignment_summary(db: Session, assignment: ContentCategoryAssignmentDB) -> dict:
    """An assignment as the audit log records it: which category, by name as
    well as id (a renamed or deleted category must still read), and the score."""
    category = db.get(CategoryDB, assignment.category_id)
    return {
        "category_id": assignment.category_id,
        "category": category.name if category else None,
        "score": assignment.score,
    }


def edited_fields(before: dict, record) -> list[str]:
    """Which fields an edit actually changed: `title`, `description` and the
    content keys whose value differs, added or removed (task-275).

    The audit entry used to list either every key sent (the API, so an
    unchanged field read as edited) or every key on the record (the Jinja form,
    which lists fields nobody touched). `before` is a snapshot taken before the
    write — `title`, `description` and a copy of `content` — because the ORM
    object the caller loaded is the same one the update mutates.

    **An empty value and an absent one are the same here.** The Jinja form posts
    every email field, empty ones as `""`, and the merge stores `""` where there
    was no key — nobody edited those fields. (Push never stores an empty value at
    all: `without_empty_presence_fields`.)"""
    def same(a, b) -> bool:
        return (a if a not in ("", None) else None) == (b if b not in ("", None) else None)

    changed = [name for name in ("title", "description")
               if not same(before.get(name), getattr(record, name))]
    old, new = before.get("content") or {}, record.content or {}
    changed += sorted(key for key in set(old) | set(new) if not same(old.get(key), new.get(key)))
    return changed


def edit_snapshot(record) -> dict:
    """The `before` that `edited_fields` compares against."""
    return {"title": record.title, "description": record.description, "content": dict(record.content or {})}


def assign_category_to_content(
    db: Session,
    content_id: int,
    category_id: int,
    score: int = 10,
    *,
    brand_id: int,
) -> ContentCategoryAssignmentDB | None:
    """Assign a category to a content record.

    **The category is not brand-owned and the record is.** The vocabulary is
    global by ADR-150's 2026-09-15 addendum, so `category_id` is checked
    against nothing here; `content_id` is the brand-owned half and is resolved
    through the scoped getter.
    """
    # 1 to 10, refused not clamped (ADR-080's 2026-10-04 addendum, task-278).
    # **Checked here, before the insert, not left to the database's CHECK:**
    # the IntegrityError handler below answers "already assigned", so a bad
    # score reaching the insert would be reported as a duplicate.
    check_score(score)

    if get_content_record(db, content_id, brand_id=brand_id) is None:
        return None

    existing = (
        db.query(ContentCategoryAssignmentDB)
        .filter(
            ContentCategoryAssignmentDB.content_id == content_id,
            ContentCategoryAssignmentDB.category_id == category_id,
        )
        .first()
    )
    if existing is not None:
        return None

    assignment = ContentCategoryAssignmentDB(
        content_id=content_id,
        category_id=category_id,
        score=score,
    )

    db.add(assignment)
    try:
        db.commit()
    except IntegrityError:
        # A concurrent call won the TOCTOU race between the SELECT above and
        # this insert — the unique constraint caught it. Answer exactly as the
        # fast path does, so a caller cannot tell whether it lost a race or
        # simply asked for an assignment that already existed. Same shape as
        # `add_member` in audience/service.py.
        db.rollback()
        return None
    db.refresh(assignment)

    return assignment


def to_content_version(record: ContentVersionDB) -> ContentVersion:
    return ContentVersion(
        id=record.id,
        content_record_id=record.content_record_id,
        version_number=record.version_number,
        content=record.content,
        created_by=record.created_by,
        created_at=record.created_at,
    )


def create_content_version(
    db: Session,
    content_record_id: int,
    created_by: str | None = None,
    *,
    brand_id: int,
) -> ContentVersion | None:
    """Freezes the record's current `content` into an immutable version (ADR-128)."""
    record = get_content_record(db, content_record_id, brand_id=brand_id)
    if record is None:
        return None

    # Read-then-insert, so two concurrent publishes can compute the same next
    # number. The unique constraint now refuses the second rather than storing
    # a duplicate — retry, because the conflict means somebody else published
    # while we were deciding, and their version is simply the earlier one.
    #
    # Bounded rather than a `while True`: a retry that never terminates turns a
    # constraint violation into a hung request. Three attempts is far beyond
    # what a manual publish click can contend with, and if it is ever exceeded
    # the IntegrityError surfaces — which is the honest outcome, because at that
    # point something other than ordinary contention is wrong.
    for attempt in range(3):
        latest_version = (
            db.query(ContentVersionDB)
            .filter(ContentVersionDB.content_record_id == content_record_id)
            .order_by(ContentVersionDB.version_number.desc())
            .first()
        )

        next_version_number = (
            latest_version.version_number + 1
            if latest_version
            else 1
        )

        version = ContentVersionDB(
            content_record_id=content_record_id,
            version_number=next_version_number,
            content=record.content or {},
            created_by=created_by,
        )

        db.add(version)
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            if attempt == 2:
                raise
            continue
        db.refresh(version)
        return to_content_version(version)


def list_versions_for_content(
    db: Session,
    content_record_id: int,
    *,
    brand_id: int,
) -> list[ContentVersion]:
    records = (
        db.query(ContentVersionDB)
        .join(
            ContentRecordDB,
            ContentRecordDB.id == ContentVersionDB.content_record_id,
        )
        .filter(
            ContentVersionDB.content_record_id == content_record_id,
            ContentRecordDB.brand_id == brand_id,
        )
        .order_by(ContentVersionDB.version_number.desc())
        .all()
    )

    return [to_content_version(record) for record in records]


def get_latest_version_for_content(
    db: Session,
    content_record_id: int,
    *,
    brand_id: int,
) -> ContentVersion | None:
    record = remembered(db, ("latest_version", content_record_id, brand_id), lambda: (
        db.query(ContentVersionDB)
        .join(
            ContentRecordDB,
            ContentRecordDB.id == ContentVersionDB.content_record_id,
        )
        .filter(
            ContentVersionDB.content_record_id == content_record_id,
            ContentRecordDB.brand_id == brand_id,
        )
        .order_by(ContentVersionDB.version_number.desc())
        .first()
    ))

    if record is None:
        return None

    return to_content_version(record)


def delete_content_record(
    db: Session, content_id: int, force: bool = False, *, brand_id: int
) -> dict | None:
    """What was deleted, for the audit entry (task-275), or None if the record
    is not found. A forced delete names what it took with it — the assignment
    and version counts, and which modules lost their record — the way a module
    delete names the overrides it erased (campaign write surface pass, D2).


    Deleting a content record that still has relations must not silently
    cascade. Decision-resolution / override history is a hard block (never
    force-deletable — that data stays put, per the data-lifecycle Needs-ADR
    leaning). Category assignments, versions, and module instances are
    reassignable relations: without force, this raises HasRelationsError
    with counts so a manager can re-parent/re-assign first; with force=True,
    assignments and versions are cascade-deleted and any module instance
    pointing at this record has content_record_id cleared (the module slot
    survives as empty rather than campaign structure being destroyed).
    """
    record = get_content_record(db, content_id, brand_id=brand_id)
    if record is None:
        return False

    resolution_count = (
        db.query(DecisionResolutionDB)
        .filter(DecisionResolutionDB.content_record_id == content_id)
        .count()
    )
    override_count = (
        db.query(ContentOverrideDB)
        .filter(ContentOverrideDB.system_content_record_id == content_id)
        .count()
    )
    if resolution_count or override_count:
        raise ContentRecordHasHistoryError(
            f"Content record {content_id} has real history — "
            f"{resolution_count} decision resolution(s), {override_count} content override(s) "
            "— and can never be deleted, only its future use prevented."
        )

    assignment_count = (
        db.query(ContentCategoryAssignmentDB)
        .filter(ContentCategoryAssignmentDB.content_id == content_id)
        .count()
    )
    version_count = (
        db.query(ContentVersionDB)
        .filter(ContentVersionDB.content_record_id == content_id)
        .count()
    )
    module_count = (
        db.query(ModuleInstanceDB)
        .filter(ModuleInstanceDB.content_record_id == content_id)
        .count()
    )

    if (assignment_count or version_count or module_count) and not force:
        raise HasRelationsError(
            f"Content record {content_id} is related to {assignment_count} category "
            f"assignment(s), {version_count} version(s), and used by {module_count} "
            "module instance(s) — delete anyway?",
            counts={
                "category_assignments": assignment_count,
                "versions": version_count,
                "module_instances": module_count,
            },
        )

    unbound = [
        module_id for (module_id,) in db.query(ModuleInstanceDB.id)
        .filter(ModuleInstanceDB.content_record_id == content_id)
        .order_by(ModuleInstanceDB.id)
    ]
    summary = {
        "title": record.title,
        "category_assignments": assignment_count,
        "versions": version_count,
        "modules_unbound": unbound,
    }

    db.query(ContentCategoryAssignmentDB).filter(
        ContentCategoryAssignmentDB.content_id == content_id
    ).delete()
    db.query(ContentVersionDB).filter(
        ContentVersionDB.content_record_id == content_id
    ).delete()
    db.query(ModuleInstanceDB).filter(
        ModuleInstanceDB.content_record_id == content_id
    ).update({ModuleInstanceDB.content_record_id: None})
    # A readiness mark is a claim about this record, not a relation anyone
    # would re-parent, so it goes with the record without asking (task-283).
    summary["readiness_marks"] = (
        db.query(ContentChannelReadinessDB)
        .filter(ContentChannelReadinessDB.content_id == content_id)
        .delete()
    )

    db.delete(record)
    db.commit()
    return summary


def delete_category(db: Session, category_id: int, force: bool = False) -> bool:
    """
    Same confirmation-guard shape as delete_content_record, scoped to a
    category's relations: content assignments and parent/child hierarchy
    edges. Categories have no direct decision/override history of their own
    (that history references content records, not categories), so there's
    no hard-block case here — force=True always suffices.
    """
    category = db.query(CategoryDB).filter(CategoryDB.id == category_id).first()
    if category is None:
        return False

    assignment_count = (
        db.query(ContentCategoryAssignmentDB)
        .filter(ContentCategoryAssignmentDB.category_id == category_id)
        .count()
    )
    relation_count = (
        db.query(CategoryRelationDB)
        .filter(
            (CategoryRelationDB.parent_category_id == category_id)
            | (CategoryRelationDB.child_category_id == category_id)
        )
        .count()
    )

    if (assignment_count or relation_count) and not force:
        raise HasRelationsError(
            f"Category {category_id} is related to {assignment_count} content "
            f"assignment(s) and {relation_count} parent/child relation(s) — delete anyway?",
            counts={
                "content_assignments": assignment_count,
                "category_relations": relation_count,
            },
        )

    db.query(ContentCategoryAssignmentDB).filter(
        ContentCategoryAssignmentDB.category_id == category_id
    ).delete()
    db.query(CategoryRelationDB).filter(
        (CategoryRelationDB.parent_category_id == category_id)
        | (CategoryRelationDB.child_category_id == category_id)
    ).delete()

    db.delete(category)
    db.commit()
    return True

# --- content detail read models (task-50, B17) --------------------------------

def content_assignments(db: Session, content_id: int, *, brand_id: int) -> list[dict] | None:
    """The record's categories with their assignment id and score — what a
    client needs to show them and to remove one (C5). None when the record is
    not in this brand."""
    if get_content_record(db, content_id, brand_id=brand_id) is None:
        return None
    rows = (
        db.query(ContentCategoryAssignmentDB.id, CategoryDB.id, CategoryDB.name, CategoryDB.type,
                 ContentCategoryAssignmentDB.score)
        .join(CategoryDB, ContentCategoryAssignmentDB.category_id == CategoryDB.id)
        .filter(ContentCategoryAssignmentDB.content_id == content_id)
        .order_by(CategoryDB.name.asc())
        .all()
    )
    return [
        {"assignment_id": aid, "category_id": cid, "name": name, "type": ctype, "score": score}
        for aid, cid, name, ctype, score in rows
    ]


def content_usage(db: Session, content_id: int, *, brand_id: int, limit: int = 20) -> dict | None:
    """Where this record has been used and what it taught: its latest decision
    picks, and the signal contributions from engagement events that named it.

    **Filtered in SQL.** The Jinja page took the newest 100 contributions on the
    whole platform and filtered them in Python, so a record whose signals were
    older than the last 100 anywhere showed none. None when the record is not
    in this brand.
    """
    from app.insight.db_models import EngagementEventDB
    from app.recipients.db_models import SignalContributionDB

    if get_content_record(db, content_id, brand_id=brand_id) is None:
        return None
    resolutions = (
        db.query(DecisionResolutionDB)
        .filter(DecisionResolutionDB.content_record_id == content_id)
        .order_by(DecisionResolutionDB.created_at.desc())
        .limit(limit)
        .all()
    )
    signals = (
        db.query(SignalContributionDB, CategoryDB.name)
        .join(CategoryDB, SignalContributionDB.category_id == CategoryDB.id)
        .join(EngagementEventDB, SignalContributionDB.event_id == EngagementEventDB.id)
        .filter(EngagementEventDB.event_data["content_record_id"].as_integer() == content_id)
        .order_by(SignalContributionDB.created_at.desc())
        .limit(100)
        .all()
    )
    return {
        "resolutions": [
            {"id": r.id, "decision_slot_id": r.decision_slot_id, "recipient_id": r.recipient_id,
             "content_version_id": r.content_version_id, "score": r.score, "reason": r.reason,
             "created_at": r.created_at}
            for r in resolutions
        ],
        "signals": [
            {"recipient_id": c.recipient_id, "category_id": c.category_id, "category_name": name,
             "base_weight": c.base_weight, "contribution_type": c.contribution_type,
             "created_at": c.created_at}
            for c, name in signals
        ],
    }
