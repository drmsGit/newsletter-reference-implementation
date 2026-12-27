"""Drift compares against the last CRM assertion for the consent cell (ADR-163)."""
import pytest

from app.pagination import PageParams
from app.recipients.service import page_consent_drift, suppress_recipient
from tests import test_consent_reasons as fixtures

db, person = fixtures.db, fixtures.person


def _drift(db, brand_id, recipient_id):
    page = page_consent_drift(db, PageParams(limit=200, offset=0), brand_id=brand_id)
    return [item for item in page.items if item.recipient_id == recipient_id]


@pytest.mark.parametrize("source", ["form", "import", "manual"])
def test_a_crm_opt_out_replaces_the_prior_crm_baseline(db, person, source):
    response, _ = fixtures._sync(db, person, consent_status="opted_in", source="crm")
    assert response.status_code == 200, response.text
    response, events = fixtures._sync(db, person, source=source)
    assert response.status_code == 200, response.text
    assert {event.source for event in events} == {"crm", source}

    brand_id = events[0].brand_id
    assert not _drift(db, brand_id, person.id)


@pytest.mark.parametrize("source", ["form", "import", "manual"])
def test_a_provider_opt_out_is_reported_against_a_crm_opt_in(db, person, source):
    response, events = fixtures._sync(db, person, consent_status="opted_in", source=source)
    assert response.status_code == 200, response.text
    [assertion] = events
    assert assertion.source == source
    brand_id = assertion.brand_id
    # An event's time is when its transaction began. The fixture's was opened
    # before the CRM's request, so end it, as a later bounce's would be.
    db.commit()

    assert suppress_recipient(db, person.id, brand_id, "bounce", purpose="marketing")

    [item] = _drift(db, brand_id, person.id)
    assert (item.channel, item.purpose) == ("email", "marketing")
    assert (item.platform_consent_status, item.last_crm_consent_status) == ("opted_out", "opted_in")
