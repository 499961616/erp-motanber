from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session

from app.models.order_change_log import OrderChangeLog
from app.models.order_status_log import OrderStatusLog
from app.models.order_tracking_log import OrderTrackingLog
from app.services.order_service import get_order_logs


def test_log_totals_and_query_counts():
    engine = create_engine("sqlite://")
    for model in (OrderStatusLog, OrderChangeLog, OrderTrackingLog):
        model.__table__.create(engine)
    with Session(engine) as db:
        for i in range(1, 10):
            order = 1 if i <= 7 else 2
            db.add_all([
                OrderStatusLog(id=i, order_id=order, to_status="TEST", trigger_type="TEST"),
                OrderChangeLog(id=i, order_id=order, field_name="test", field_label="Test"),
                OrderTrackingLog(id=i, order_id=order, tracking_id=i, action_type="TEST"),
            ])
        db.flush()
        statements = []
        event.listen(db.connection(), "before_cursor_execute", lambda *args: statements.append(args[2]))
        for order, page, ids, total, queries in [
            (1, 1, [7, 6, 5, 4, 3], 7, 6),
            (1, 2, [2, 1], 7, 3),
            (1, 3, [], 7, 6),
            (2, 1, [9, 8], 2, 3),
            (3, 1, [], 0, 3),
        ]:
            statements.clear()
            logs = get_order_logs(db, order, status_page=page, change_page=page, tracking_page=page)
            for rows, count in logs:
                assert ([row.id for row in rows], count) == (ids, total)
            assert len(statements) == queries
