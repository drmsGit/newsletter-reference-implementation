"""A provider opt-out is timed when recorded, within its consent cell (ADR-163)."""
from sqlalchemy import text

from app.database import SessionLocal
from app.pagination import PageParams
from app.recipients.db_models import ConsentEventDB
from app.recipients.service import page_consent_drift, suppress_recipient
from tests import test_consent_reasons as fixtures

db, person = fixtures.db, fixtures.person


def test_a_provider_opt_out_recorded_after_the_crm_sync_appears_in_drift(db, person):
    recipient_id = person.id
    with SessionLocal() as provider:
        # The webhook transaction can already be working when the CRM commits.
        provider.execute(text("SELECT CURRENT_TIMESTAMP"))
        response, events = fixtures._sync(db, person, consent_status="opted_in")
        assert response.status_code == 200, response.text
        [crm] = events
        brand_id = crm.brand_id

        assert suppress_recipient(provider, recipient_id, brand_id, "bounce", purpose="marketing")

    page = page_consent_drift(db, PageParams(limit=200, offset=0), brand_id=brand_id)
    matches = [item for item in page.items if item.recipient_id == recipient_id]
    timestamps = db.query(ConsentEventDB.source, ConsentEventDB.created_at).filter_by(
        recipient_id=recipient_id,
    ).order_by(ConsentEventDB.id).all()
    assert len(matches) == 1, timestamps
    [item] = matches
    assert (item.platform_source, item.channel, item.purpose) == ("provider", "email", "marketing")
    assert (item.platform_consent_status, item.last_crm_consent_status) == ("opted_out", "opted_in")
