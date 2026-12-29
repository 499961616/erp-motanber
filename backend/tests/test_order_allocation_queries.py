from datetime import datetime

from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session

from app.models.factory_preorder import FactoryPreorder, FactoryPreorderAllocation
from app.models.order import Order
from app.services.factory_preorder_service import list_order_factory_preorder_allocations


def test_allocations_reuse_loaded_order():
    engine = create_engine("sqlite://")
    for model in (Order, FactoryPreorder, FactoryPreorderAllocation):
        model.__table__.create(engine)
    now = datetime(2026, 1, 1)
    with Session(engine) as db:
        order = Order(id=1, order_no="N1", submit_user_id=1, submit_user_name="Buyer",
                      order_date=now, country="TH", erp_warehouse_region="Bangkok",
                      current_status="CREATED", product_code="A", product_name="Bag",
                      goods_name="Bag", color="red", quantity=2)
        db.add(order)
        db.add(FactoryPreorder(id=1, preorder_no="P1", supplier_name="Factory", preorder_date=now))
        db.flush()
        sql = []
        event.listen(engine, "before_cursor_execute", lambda *args: sql.append(args[2]))
        assert list_order_factory_preorder_allocations(db, order) == []
        assert len(sql) == 1
        for i in (2, 1):
            db.add(FactoryPreorderAllocation(
                id=i, order_id=1, order_item_id=i, preorder_id=1, preorder_item_id=i,
                allocated_qty=1, product_code="A", color="red", created_at=now, updated_at=now,
            ))
        db.flush()
        sql.clear()
        rows = list_order_factory_preorder_allocations(db, order)
        assert [(r.id, r.order_no, r.preorder_no) for r in rows] == [(1, "N1", "P1"), (2, "N1", "P1")]
        assert len(sql) == 2
