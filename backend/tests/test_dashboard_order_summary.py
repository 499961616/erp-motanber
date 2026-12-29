from datetime import datetime

from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session

from app.services.dashboard_service import _build_summary


def test_dashboard_summary_counts_share_one_round_trip():
    engine = create_engine("sqlite://")
    with Session(engine) as db:
        conn = db.connection()
        conn.exec_driver_sql(
            "CREATE TABLE biz_order (id INTEGER PRIMARY KEY, submit_user_id INTEGER, "
            "created_at DATETIME, current_status TEXT, purchase_confirm_status INTEGER)"
        )
        conn.exec_driver_sql("INSERT INTO biz_order VALUES (?, ?, ?, ?, ?)", [
            (1, 8, "2026-01-01 00:00:00.000000", "CREATED", 0),
            (2, 8, "2026-01-02 00:00:00.000000", "CREATED", 1),
            (3, 9, "2026-01-02 09:00:00.000000", "CANCELLED", 0),
        ])
        statements = []
        event.listen(conn, "before_cursor_execute", lambda *args: statements.append(args[2]))
        for user, expected in [(None, (2, 2, 1)), (8, (1, 2, 1)), (9, (1, 0, 0)), (10, (0, 0, 0))]:
            statements.clear()
            result = _build_summary(db, start_of_today=datetime(2026, 1, 2), low_stock_count=7, submit_user_id=user)
            assert (result.today_order_count, result.in_progress_order_count,
                    result.pending_admin_confirm_order_count) == expected
            assert result.low_stock_count == 7
            assert len(statements) == 1
