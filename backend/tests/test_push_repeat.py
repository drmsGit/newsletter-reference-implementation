"""A push sign-up that was already recorded never lifts a refusal, also when
the website's clock is ahead (task-464, ADR-205 addendum 2026-12-27)."""
from datetime import datetime, timedelta, timezone

import pytest

from app.auth.db_models import BrandDB
from app.auth.permissions import RECIPIENTS_PUSH_SUBSCRIBE
from app.auth.service import ensure_default_brand
from app.recipients.consent import record_consent
from app.recipients.db_models import AddressabilityDB, ConsentEventDB
from tests import test_push_intake as intake
from tests.machine import machine

db = intake.db


@pytest.fixture
def website():
    """`website(person, browser, seconds)`: signs up with a yes that many
    seconds from the start, on a clock 40 seconds ahead."""
    ahead = datetime.now(timezone.utc) + timedelta(seconds=40)
    with machine([RECIPIENTS_PUSH_SUBSCRIBE]) as headers:
        def sign_up(person, browser, seconds=0):
            answer = intake._subscribe(headers, external_id=person.external_id, subscription=browser,
                                       accepted_at=(ahead + timedelta(seconds=seconds)).isoformat())
            assert answer.status_code == 200, answer.text
            return answer.json()
        sign_up.at = ahead
        yield sign_up


def test_the_repeat_of_the_only_device(db, website):
    person, browser = intake._person(db), intake._subscription()
    website(person, browser)
    intake._refuse(db, person)
    renewed = intake._subscription(browser["endpoint"])
    again = website(person, renewed)
    assert (again["consent_recorded"], again["consent_status"]) == (False, "opted_out")
    assert intake._statuses(db, person) == ["opted_in", "opted_out"]
    [row] = intake._push_rows(db, person)
    assert row.value["p256dh"] == renewed["keys"]["p256dh"], "the keys are updated anyway"


def test_the_repeat_of_a_second_device(db, website):
    """Its yes wrote no consent: the person had already agreed."""
    person, laptop, phone = intake._person(db), intake._subscription(), intake._subscription()
    website(person, laptop)
    assert website(person, phone, 1)["consent_recorded"] is False
    intake._refuse(db, person)
    assert website(person, phone, 1)["consent_status"] == "opted_out"
    assert website(person, laptop)["consent_status"] == "opted_out"


def test_the_repeat_of_an_earlier_yes_in_the_same_browser(db, website):
    """The address keeps only the last one, so an earlier one is not new either."""
    person, laptop, phone = intake._person(db), intake._subscription(), intake._subscription()
    website(person, laptop)
    website(person, phone, 1)
    website(person, phone, 2)
    intake._refuse(db, person)
    assert website(person, phone, 1)["consent_status"] == "opted_out"


def test_a_repeat_after_the_address_is_gone(db, website):
    """The consent event still knows the time."""
    person, browser = intake._person(db), intake._subscription()
    website(person, browser)
    intake._refuse(db, person)
    db.query(AddressabilityDB).filter_by(recipient_id=person.id, channel="push").delete()
    db.commit()
    assert website(person, browser)["consent_status"] == "opted_out"


@pytest.mark.parametrize("same_browser", [True, False])
def test_a_new_yes_seconds_later_opts_in_again(db, website, same_browser):
    person, browser = intake._person(db), intake._subscription()
    website(person, browser)
    intake._refuse(db, person)
    answer = website(person, browser if same_browser else intake._subscription(), 5)
    assert (answer["consent_recorded"], answer["consent_status"]) == (True, "opted_in")


def test_a_yes_on_another_device_may_be_earlier_than_a_known_one(db, website):
    """Only the same browser puts them in order; elsewhere another clock may run."""
    person = intake._person(db)
    website(person, intake._subscription(), 10)
    intake._refuse(db, person)
    assert website(person, intake._subscription(), 5)["consent_status"] == "opted_in"


def test_another_persons_yes_at_the_same_time_is_not_a_repeat(db, website):
    anna, ben = intake._person(db), intake._person(db)
    website(anna, intake._subscription())
    intake._refuse(db, ben)
    assert website(ben, intake._subscription())["consent_status"] == "opted_in"


def test_a_yes_recorded_for_another_brand_or_channel_is_not_this_one(db, website):
    person, own = intake._person(db), ensure_default_brand(db)
    other = BrandDB(key=intake.TAG, name=intake.TAG)
    db.add(other)
    db.commit()
    for brand, channel in ((other, "push"), (own, "email")):
        record_consent(db, person.id, "opted_in", brand.id, source="test", channel=channel, purpose="marketing",
                       wording="w", wording_accepted_at=website.at)
    intake._refuse(db, person)
    answer = website(person, intake._subscription())
    db.query(ConsentEventDB).filter_by(brand_id=other.id).delete()
    db.delete(other)
    db.commit()
    assert answer["consent_status"] == "opted_in"
