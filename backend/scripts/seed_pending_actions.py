"""Seed the approval inbox with demo requests, so the screen can be looked at.

Run from `backend/`:

    venv/bin/python scripts/seed_pending_actions.py          # add demo rows
    venv/bin/python scripts/seed_pending_actions.py --clear  # remove them again

**Every row goes through the real service**, so the audit trail behind each one
is genuine and the detail page's History panel shows what actually happened.
Nothing here writes a status directly: a seeded "rejected" request was really
rejected, and a seeded "expired" one really lapsed. Fabricating those states
would make the one screen whose job is to show what happened show something
that did not.

**Re-run this after a mutation-testing session.** A mutation that disables a
guard does not merely fail a test — it performs the action the guard was
preventing, and that write is committed. Removing the deadline filter from the
expiry sweep expired every demo request in the database, including ones whose
deadline was a day away. The test caught the mutation; the data did not survive
it.

Two consequences worth knowing before clicking:

  * **Approving a seeded request really fires that send.** The demo instances
    below use the mock provider, so nothing leaves the building — but the send
    instance's status does change, and that is the point.
  * **The actors are real** (2026-10-03). Requests come from a named demo
    integration, "Acme Agency (demo)", created through the integrations
    service and holding `sends.execute` on the brand — the grant a real
    integration needs before it may even ask for a held send (launch gate 3).
    It is given no key. The rejection is decided by a real person, the first
    active admin. Until then every request read `integration #0` (a stand-in
    from before machine principals existed) and the rejection "decided by:
    user", with nobody behind it.
"""

import sys
from datetime import timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.approvals import service as approvals  # noqa: E402
from app.approvals.actions.send_fire import summarise  # noqa: E402
from app.approvals.db_models import PendingActionDB  # noqa: E402
from app.audit.db_models import AuditEventDB  # noqa: E402
from app.auth.service import ensure_default_brand  # noqa: E402
from app.database import SessionLocal  # noqa: E402
from app.delivery.db_models import SendInstanceDB  # noqa: E402

ACTION = "send.fire_send_instance"
SEED_MARK = "seed"
DEMO_INTEGRATION = "Acme Agency (demo)"


def _demo_integration(db, brand_id: int):
    """The named integration the demo requests come from, made once."""
    from app.auth import integrations as ints
    from app.auth.db_models import IntegrationDB
    from app.auth.permissions import SENDS_EXECUTE

    integration = db.query(IntegrationDB).filter(IntegrationDB.name == DEMO_INTEGRATION).first()
    if integration is None:
        integration = ints.create_integration(
            db, DEMO_INTEGRATION,
            description="Raises the approval inbox's demo requests (seed_pending_actions.py).",
        )
    ints.grant(db, integration.id, SENDS_EXECUTE, brand_id)
    return integration


def _deciding_person(db):
    """A real person to decide with: the first active admin, or None."""
    from app.auth.db_models import RoleAssignmentDB, RoleDB, UserDB
    from app.auth.permissions import ADMIN

    return (
        db.query(UserDB)
        .join(RoleAssignmentDB, RoleAssignmentDB.user_id == UserDB.id)
        .join(RoleDB, RoleDB.id == RoleAssignmentDB.role_id)
        .filter(RoleDB.key == ADMIN, UserDB.is_active.is_(True))
        .order_by(UserDB.id.asc())
        .first()
    )


def _seed_ids(db) -> list[int]:
    """This seed's rows: requested by the demo integration — or, from before
    2026-10-03, by the `integration #0` stand-in, so old rows clear too."""
    from app.auth.db_models import IntegrationDB

    demo = db.query(IntegrationDB.id).filter(IntegrationDB.name == DEMO_INTEGRATION).scalar()
    requesters = [0] + ([demo] if demo is not None else [])
    return [
        row.id for row in db.query(PendingActionDB.id).filter(
            PendingActionDB.action_key == ACTION,
            PendingActionDB.requested_by_type == "integration",
            PendingActionDB.requested_by_id.in_(requesters),
        )
    ]


def clear(db) -> int:
    ids = _seed_ids(db)
    if ids:
        db.query(AuditEventDB).filter(
            AuditEventDB.subject_type == approvals.SUBJECT,
            AuditEventDB.subject_id.in_(ids),
        ).delete(synchronize_session=False)
        db.query(PendingActionDB).filter(
            PendingActionDB.id.in_(ids)
        ).delete(synchronize_session=False)
        db.commit()
    return len(ids)


def _request(db, send_instance, brand_id, requester_id: int, ttl_seconds=None):
    return approvals.request_approval(
        db, ACTION,
        payload={"send_instance_id": send_instance.id},
        # `summarise` has taken the brand since ADR-172; this call missed it,
        # so the seed raised TypeError before writing anything (found 2026-10-03).
        summary=summarise(db, send_instance.id, brand_id=brand_id),
        requested_by_type="integration",
        requested_by_id=requester_id,
        brand_id=brand_id,
        subject_id=send_instance.id,
        ttl_seconds=ttl_seconds,
    )


def seed(db) -> None:
    brand_id = ensure_default_brand(db).id
    instances = (
        db.query(SendInstanceDB)
        .filter(SendInstanceDB.brand_id == brand_id)
        .order_by(SendInstanceDB.id.desc())
        .all()
    )
    if not instances:
        print("No send instances in this brand — nothing to raise requests about.")
        return

    # Prefer a draft instance for the approvable example, so approving it does
    # something rather than being refused as already sent.
    drafts = [i for i in instances if i.status == "draft"]
    others = [i for i in instances if i.status != "draft"]

    made: list[tuple[str, PendingActionDB]] = []
    requester = _demo_integration(db, brand_id)
    person = _deciding_person(db)

    # 1. Waiting, and genuinely approvable.
    if drafts:
        made.append(("waiting (approvable)", _request(db, drafts[0], brand_id, requester.id)))

    # 2. Waiting, but the send has already gone out — the case where `describe()`
    #    warns you and approving would be refused. Worth seeing on the screen.
    if others:
        made.append(("waiting (already sent — shows a warning)",
                     _request(db, others[0], brand_id, requester.id)))

    # 3. Rejected, through the real path so the history reads correctly.
    if len(others) > 1:
        rejected = _request(db, others[1], brand_id, requester.id)
        approvals.reject(
            db, rejected.id, approver_type="user",
            approver_id=person.id if person else None,
            reason="Not this week — the offer changed.",
        )
        made.append(("rejected", rejected))

    # 4. Expired, also for real: requested with a one-second life, then swept.
    if len(others) > 2:
        lapsed = _request(db, others[2], brand_id, requester.id, ttl_seconds=1)
        lapsed.expires_at = approvals.now() - timedelta(minutes=5)
        db.commit()
        approvals.expire_due_pending_actions(db)
        made.append(("expired", lapsed))

    for label, row in made:
        print(f"  #{row.id:<5} {label:<40} {row.summary}")
    print(f"\n{len(made)} request(s) seeded in brand {brand_id}.")
    print("Open Approvals in the manager (/manager/approvals): 'Waiting for a decision' "
          "lists them, 'Decision history' the decided ones.")
    if not drafts:
        print("\nNote: no draft send instance exists, so nothing here is "
              "approvable without being refused. Create a send in the UI first "
              "and re-run to get one you can actually approve.")


if __name__ == "__main__":
    session = SessionLocal()
    try:
        if "--clear" in sys.argv:
            print(f"Removed {clear(session)} seeded request(s).")
        else:
            clear(session)
            seed(session)
    finally:
        session.close()
