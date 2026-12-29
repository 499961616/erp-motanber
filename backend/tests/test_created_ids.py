from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session

from app.core.database import Base
from app.models.config_option import ConfigOption
from app.models.product_catalog import ProductCatalog
from app.schemas.factory_preorder import FactoryPreorderCreateRequest
from app.schemas.inventory import InventoryStockCreateRequest
from app.services.factory_preorder_service import create_factory_preorder
from app.services.inventory_service import create_inventory_stock


def test_created_ids_do_not_reload_expired_instances():
    engine = create_engine("sqlite://")
    # SQLite only generates primary keys for INTEGER, not BIGINT.
    engine.dialect.type_compiler_instance.visit_BIGINT = lambda *args, **kw: "INTEGER"
    Base.metadata.create_all(engine)
    with Session(engine, autoflush=False) as db:
        db.add(ProductCatalog(product_code="A", color="red", product_name="Bag", goods_name="Bag"))
        db.add(ConfigOption(config_type="warehouse_region", config_key="R", config_value="R", status=1))
        db.commit()
        sql = []
        event.listen(engine, "before_cursor_execute", lambda *args: sql.append(args[2]))
        stock = create_inventory_stock(db, operator_id=1, operator_name="Test", payload=InventoryStockCreateRequest(
            product_code="A", color="red", country="TH", warehouse_region="R", initial_qty=3,
        ))
        assert stock.id == 1 and stock.current_qty == 3
        stock_queries = [q for q in sql if q.startswith("SELECT")]
        sql.clear()
        preorder = create_factory_preorder(db, operator_id=1, operator_name="Test", payload=FactoryPreorderCreateRequest(
            supplier_name="Factory", preorder_date="2026-12-01",
            items=[dict(product_name="Bag", product_code="A", color="red", planned_qty=3)],
        ))
        assert preorder.id == 1 and preorder.items[0].planned_qty == 3
        preorder_queries = [q for q in sql if q.startswith("SELECT")]
        assert len(stock_queries) == 5
        assert len(preorder_queries) == 9
