"""A surviving suggested rule follows its variant's current language (ADR-188)."""
from uuid import uuid4

from app.audience import service as audience
from app.audience.db_models import AudienceGroupDB, AudienceRuleBlockDB
from app.brand_profiles.db_models import BrandProfileDB
from app.brand_profiles.service import create_profile, update_profile
from app.campaigns.db_models import CampaignDB, VariantDB
from app.content.db_models import CategoryDB


def test_recalculate_refreshes_language_on_a_surviving_topic(db, default_brand, monkeypatch):
    tag = uuid4().hex
    profile = create_profile(db, default_brand.id, name=f"Recalculate {tag}", language="en")
    campaign = CampaignDB(brand_id=default_brand.id, name=f"Recalculate {tag}")
    category = CategoryDB(name=f"Recalculate {tag}")
    db.add_all([campaign, category])
    db.flush()
    variant = VariantDB(campaign_id=campaign.id, channel="email", name="Newsletter",
                        status="draft", brand_profile_id=profile.id)
    db.add(variant)
    db.commit()
    campaign_id, category_id, profile_id = campaign.id, category.id, profile.id
    monkeypatch.setattr(audience, "content_category_scores", lambda _db, _ids: [
        {"category_id": category_id, "category_name": category.name, "content_score": 9},
    ])
    try:
        group = audience.create_suggested_group_for_variant(db, variant.id, brand_id=default_brand.id)
        original = db.query(AudienceRuleBlockDB).filter_by(group_id=group.id).one()
        assert original.criteria["language"] == ["en"]
        original_categories = original.criteria["categories"]

        update_profile(db, profile_id, default_brand.id, name=profile.name, language="de",
                       field_values=profile.field_values)
        audience.recalculate_suggested_blocks(db, group.id, brand_id=default_brand.id)
        db.expire_all()
        rules = db.query(AudienceRuleBlockDB).filter_by(group_id=group.id).all()
        assert [rule.criteria for rule in rules] == [
            {"categories": original_categories, "language": ["de"]},
        ]
    finally:
        db.rollback()
        groups = [row.id for row in db.query(AudienceGroupDB).filter_by(source_campaign_id=campaign_id)]
        db.query(AudienceRuleBlockDB).filter(AudienceRuleBlockDB.group_id.in_(groups)).delete(synchronize_session=False)
        db.query(AudienceGroupDB).filter(AudienceGroupDB.id.in_(groups)).delete(synchronize_session=False)
        db.query(VariantDB).filter_by(campaign_id=campaign_id).delete(synchronize_session=False)
        db.query(CampaignDB).filter_by(id=campaign_id).delete(synchronize_session=False)
        db.query(BrandProfileDB).filter_by(id=profile_id).delete(synchronize_session=False)
        db.query(CategoryDB).filter_by(id=category_id).delete(synchronize_session=False)
        db.commit()


# --- the 2026-12-13 decisions (task-425): what else Recalculate does with language


def _variant_with_two_topics(db, brand, monkeypatch, language="en"):
    """A variant on a profile in `language`, its content about two categories.
    Returns (ids, cleanup)."""
    tag = uuid4().hex
    profile = create_profile(db, brand.id, name=f"Recalculate {tag}", language=language)
    campaign = CampaignDB(brand_id=brand.id, name=f"Recalculate {tag}")
    first, second = CategoryDB(name=f"First {tag}"), CategoryDB(name=f"Second {tag}")
    db.add_all([campaign, first, second])
    db.flush()
    variant = VariantDB(campaign_id=campaign.id, channel="email", name="Newsletter",
                        status="draft", brand_profile_id=profile.id)
    db.add(variant)
    db.commit()
    ids = {"campaign": campaign.id, "variant": variant.id, "profile": profile.id,
           "first": first.id, "second": second.id, "profile_name": profile.name,
           "field_values": profile.field_values}
    monkeypatch.setattr(audience, "content_category_scores", lambda _db, _ids: [
        {"category_id": ids["first"], "category_name": "First", "content_score": 9},
        {"category_id": ids["second"], "category_name": "Second", "content_score": 8},
    ])

    def cleanup():
        db.rollback()
        groups = [row.id for row in db.query(AudienceGroupDB).filter_by(source_campaign_id=ids["campaign"])]
        db.query(AudienceRuleBlockDB).filter(AudienceRuleBlockDB.group_id.in_(groups)).delete(synchronize_session=False)
        db.query(AudienceGroupDB).filter(AudienceGroupDB.id.in_(groups)).delete(synchronize_session=False)
        db.query(VariantDB).filter_by(campaign_id=ids["campaign"]).delete(synchronize_session=False)
        db.query(CampaignDB).filter_by(id=ids["campaign"]).delete(synchronize_session=False)
        db.query(BrandProfileDB).filter_by(id=ids["profile"]).delete(synchronize_session=False)
        db.query(CategoryDB).filter(CategoryDB.id.in_([ids["first"], ids["second"]])).delete(synchronize_session=False)
        db.commit()

    return ids, cleanup


def _rules(db, group_id):
    db.expire_all()
    return sorted(db.query(AudienceRuleBlockDB).filter_by(group_id=group_id).all(), key=lambda r: r.id)


def test_recalculate_keeps_a_tuned_threshold_and_moves_the_label_to_the_new_language(
        db, default_brand, monkeypatch):
    ids, cleanup = _variant_with_two_topics(db, default_brand, monkeypatch)
    try:
        group = audience.create_suggested_group_for_variant(db, ids["variant"], brand_id=default_brand.id)
        tuned = _rules(db, group.id)[0]
        tuned_terms = [{"category_id": cid, "min_score": 7.5} for cid, _ in audience.category_terms(tuned.criteria)]
        audience.update_block(db, tuned.id, criteria={**tuned.criteria, "categories": tuned_terms},
                              brand_id=default_brand.id)
        assert all(r.label.endswith(" · en") for r in _rules(db, group.id))

        update_profile(db, ids["profile"], default_brand.id, name=ids["profile_name"], language="de",
                       field_values=ids["field_values"])
        audience.recalculate_suggested_blocks(db, group.id, brand_id=default_brand.id)

        rules = _rules(db, group.id)
        assert [r.criteria["language"] for r in rules] == [["de"], ["de"]]
        assert all(r.label.endswith(" · de") for r in rules)
        assert audience.category_terms(rules[0].criteria) == [(tuned_terms[0]["category_id"], 7.5)]
    finally:
        cleanup()


def test_recalculate_leaves_a_widened_suggested_rule_on_its_own_language(db, default_brand, monkeypatch):
    ids, cleanup = _variant_with_two_topics(db, default_brand, monkeypatch)
    try:
        group = audience.create_suggested_group_for_variant(db, ids["variant"], brand_id=default_brand.id)
        first, second = _rules(db, group.id)
        widened = {**first.criteria, "categories": [{"category_id": ids["first"], "min_score": 5}, {"category_id": ids["second"], "min_score": 5}]}
        audience.update_block(db, first.id, criteria=widened, brand_id=default_brand.id)
        audience.delete_block(db, second.id, brand_id=default_brand.id)

        update_profile(db, ids["profile"], default_brand.id, name=ids["profile_name"], language="de",
                       field_values=ids["field_values"])
        audience.recalculate_suggested_blocks(db, group.id, brand_id=default_brand.id)

        rules = _rules(db, group.id)
        assert [r.criteria["language"] for r in rules] == [["en"]]
        assert len(audience.category_terms(rules[0].criteria)) == 2
    finally:
        cleanup()


def test_recalculate_keeps_the_language_when_the_variant_has_none(db, default_brand, monkeypatch):
    ids, cleanup = _variant_with_two_topics(db, default_brand, monkeypatch)
    try:
        group = audience.create_suggested_group_for_variant(db, ids["variant"], brand_id=default_brand.id)
        monkeypatch.setattr(audience, "_variant_language", lambda *_a, **_k: None)
        audience.recalculate_suggested_blocks(db, group.id, brand_id=default_brand.id)

        assert [r.criteria["language"] for r in _rules(db, group.id)] == [["en"], ["en"]]
    finally:
        cleanup()
