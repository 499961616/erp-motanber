from datetime import datetime
from types import SimpleNamespace

import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session

from app.models.notify_record import NotifyRecord
from app.services.notification_service import list_user_notifications


@pytest.mark.parametrize("user_id,page,ids,total,unread", [
    (1, 1, [5, 4], 4, 2),
    (1, 2, [3, 2], 4, 2),
    (1, 3, [], 4, 2),
    (3, 1, [], 0, 0),
])
def test_notification_counts(user_id, page, ids, total, unread):
    engine = create_engine("sqlite://")
    NotifyRecord.__table__.create(engine)
    with Session(engine) as db:
        for key, order, read, receiver, channel in [
            (1, 10, 0, 1, "INTERNAL"),
            (2, 10, 1, 1, "INTERNAL"),
            (3, 11, 0, 1, "INTERNAL"),
            (4, None, 2, 1, "INTERNAL"),
            (5, None, 1, 1, "INTERNAL"),
            (6, 11, 1, 2, "INTERNAL"),
            (7, 11, 1, 1, "EMAIL"),
        ]:
            db.add(NotifyRecord(
                id=key, order_id=order, is_read=read, receiver_user_id=receiver,
                notify_channel=channel, notify_type="TEST", notify_title="Test",
                send_status="SENT", created_at=datetime(2026, 1, 1),
            ))
        db.flush()
        statements = []
        event.listen(engine, "before_cursor_execute", lambda *args: statements.append(args[2]))
        items, count, unread_count = list_user_notifications(
            db, user=SimpleNamespace(id=user_id), page=page, page_size=2,
        )
        assert ([item.id for item in items], count, unread_count) == (ids, total, unread)
        assert len(statements) == 2
