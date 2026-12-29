import pytest
from fastapi import HTTPException
from sqlalchemy import Integer, MetaData, create_engine, event
from sqlalchemy.orm import Session

from app.api.v1 import settings
from app.models.product_catalog import ProductCatalog
from app.schemas.settings import ProductCatalogManagePayload


def test_save_returns_refreshed_catalog_item_without_listing_catalog():
    engine = create_engine("sqlite://")
    table = ProductCatalog.__table__.to_metadata(MetaData())
    table.c.id.type = Integer()  # SQLite auto-increment requires INTEGER.
    table.create(engine)
    payload = ProductCatalogManagePayload(
        product_name=" Bag ", product_code=" A ", color=" Blue ", image_url="/bag.jpg",
        sort_no=9, remark="test",
    )
    with Session(engine) as db:
        selects = []
        event.listen(engine, "before_cursor_execute", lambda *args: selects.append(args[2]) if args[2].startswith("SELECT") else None)
        created = settings.create_manage_product_catalog(payload, db)
        assert created.model_dump() == {
            **payload.model_dump(), "id": 1, "product_name": "Bag", "product_code": "A", "color": "Blue",
        }
        assert len(selects) == 1
        selects.clear()
        edited = ProductCatalogManagePayload(product_name="Shoe", product_code="B", color="Red", status=0)
        updated = settings.update_manage_product_catalog(created.id, edited, db)
        assert updated.model_dump() == {"id": 1, **edited.model_dump()}
        assert len(selects) == 2
        with pytest.raises(HTTPException) as missing:
            settings.update_manage_product_catalog(99, edited, db)
        assert missing.value.status_code == 404
