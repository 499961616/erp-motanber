import unittest
from types import SimpleNamespace

from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session

from app.api.v1.notifications import get_notifications
from app.models.notify_record import NotifyRecord


class NotificationOrderNumbersTests(unittest.TestCase):
    def setUp(self):
        engine = create_engine("sqlite://")
        self.addCleanup(engine.dispose)
        NotifyRecord.__table__.create(engine)
        self.db = Session(engine)
        self.addCleanup(self.db.close)
        conn = self.db.connection()
        conn.exec_driver_sql("CREATE TABLE biz_order (id INTEGER PRIMARY KEY, order_no TEXT)")
        conn.exec_driver_sql("INSERT INTO biz_order VALUES (?, ?)", [(i, f"N{i}") for i in range(101)])
        for index, order_id in enumerate([1, None, 0, 999, *range(1, 101)], 1):
            self.db.add(NotifyRecord(
                id=index, order_id=order_id, receiver_user_id=1, notify_type="ORDER",
                notify_channel="INTERNAL", notify_title="Test", send_status="SENT",
            ))
        self.db.flush()
        self.statements = []
        event.listen(conn, "before_cursor_execute", lambda c, cur, sql, *args: self.statements.append(sql))

    def test_order_queries_are_limited_to_page(self):
        for page, size, expected, queries in [
            (1, 100, [f"N{i}" for i in range(100, 0, -1)], 1),
            (2, 100, [None, None, None], 1),
            (103, 1, [None], 0),
            (104, 1, [], 0),
        ]:
            with self.subTest(page=page, size=size):
                self.statements.clear()
                result = get_notifications(page, size, self.db, SimpleNamespace(id=1))
                self.assertEqual([item.order_no for item in result.items], expected)
                self.assertEqual(sum("FROM biz_order" in sql for sql in self.statements), queries)
