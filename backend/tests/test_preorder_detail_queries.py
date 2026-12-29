from datetime import datetime

from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session

from app.core.database import Base
from app.models.factory_preorder import FactoryPreorder, FactoryPreorderAllocation
from app.models.order import Order
from app.services.factory_preorder_service import get_factory_preorder_detail


def test_preorder_detail_reuses_children_for_allocations():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    now = datetime(2026, 1, 1)
    with Session(engine) as db:
        db.add(FactoryPreorder(id=1, preorder_no="P1", supplier_name="Factory", preorder_date=now))
        db.add(Order(id=1, order_no="N1", submit_user_id=1, submit_user_name="Buyer",
                     order_date=now, country="TH", erp_warehouse_region="Bangkok",
                     current_status="CREATED", product_code="A", product_name="Bag",
                     goods_name="Bag", color="red", quantity=2))
        for i in (1, 2):
            db.add(FactoryPreorderAllocation(
                id=i, order_id=i, order_item_id=i, preorder_id=1, preorder_item_id=i,
                allocated_qty=1, product_code="A", color="red", created_at=now, updated_at=now,
            ))
        db.flush()
        sql = []
        event.listen(engine, "before_cursor_execute", lambda *args: sql.append(args[2]))
        result = get_factory_preorder_detail(db, 1)
        assert [(r.id, r.order_no, r.preorder_no) for r in result.allocations] == [
            (2, None, "P1"), (1, "N1", "P1"),
        ]
        assert [child["id"] for child in result.child_orders] == [1]
        assert not any("WHERE biz_factory_preorder.id IN" in q or "WHERE biz_order.id IN" in q for q in sql)
