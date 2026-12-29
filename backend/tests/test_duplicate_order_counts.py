from datetime import datetime
from types import SimpleNamespace

import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session

from app.models.order import Order
from app.models.order_item import OrderItem
from app.services.order_service import find_duplicate_orders


@pytest.mark.parametrize("code, limit, ids, total, statements", [
    ("missing", 5, [], 0, 1),
    ("BAG", 5, [2, 1], 2, 2),
    ("BAG", 2, [2, 1], 2, 3),
    ("BAG", 1, [2], 2, 3),
])
def test_duplicate_order_counts(code, limit, ids, total, statements):
    engine = create_engine("sqlite://")
    Order.__table__.create(engine)
    OrderItem.__table__.create(engine)
    user = SimpleNamespace(user_roles=[SimpleNamespace(role=SimpleNamespace(role_code="admin"))])
    product = dict(product_code="BAG", product_name="Bag", goods_name="Bag", color="black", quantity=1)
    with Session(engine, autoflush=False) as db:
        for index in (1, 2, 3):
            db.add(Order(
                id=index, order_no=str(index), submit_user_id=1, submit_user_name="Buyer",
                order_date=datetime(2026, 1, 1), created_at=datetime(2026, 1, 1),
                country="TH", erp_warehouse_region="Bangkok", current_status="CREATED",
                is_cancelled=int(index == 3), **product,
            ))
            db.add(OrderItem(id=index, order_id=index, **product))
        db.add(OrderItem(id=4, order_id=1, **product))
        db.commit()
        sql = []
        event.listen(engine, "before_cursor_execute", lambda *args: sql.append(args[2]))
        rows, count = find_duplicate_orders(
            db, user=user, product_code=code, color="black", country="TH", limit=limit,
        )
        assert ([row.id for row in rows], count) == (ids, total)
        assert len(sql) == statements
