"""A demo reset may delete only images belonging to its database (task-423)."""

def test_demo_reset_preserves_another_databases_image_for_the_same_brand(
    db, default_brand, tmp_path, monkeypatch
):
    from app.assets.db_models import AssetDB
    from app.assets.store import LocalAssetStore
    from app.database import SessionLocal, engine
    from app.demo.reset import empty, remove_image_files

    monkeypatch.setenv("ASSETS_DIR", str(tmp_path / "assets"))
    store = LocalAssetStore()
    brand_id, brand_key = default_brand.id, default_brand.key
    db.rollback()
    own_token = "DemoAssetToken"
    other_token = "OtherDatabaseAssetToken"
    own_image = b"demo image"
    other_image = b"image referenced by another database"
    store.put(brand_key, own_token, own_image)
    store.put(brand_key, other_token, other_image)

    with engine.connect() as connection:
        transaction = connection.begin()
        try:
            # The reset commits as it goes. Keep those commits inside the
            # test transaction so the rest of the suite keeps its seed data.
            with SessionLocal(bind=connection, join_transaction_mode="create_savepoint") as session:
                session.add(AssetDB(
                    brand_id=brand_id,
                    token=own_token,
                    name="demo-image",
                    label="Demo image",
                    sequence=1,
                    media_type="image/png",
                    size_bytes=len(own_image),
                    width=1,
                    height=1,
                ))
                session.commit()

                remove_image_files(empty(session))
                assert session.query(AssetDB).filter_by(token=own_token).one_or_none() is None
                assert store.get(brand_key, own_token) is None
                assert store.get(brand_key, other_token) == other_image
        finally:
            transaction.rollback()
