from datetime import datetime
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.api.v1.notifications import get_current_user, get_db, router
from app.models.notify_record import NotifyRecord


@pytest.mark.parametrize("user_id,expected", [(1, 2), (2, 0), (3, 0)])
def test_badge_matches_list_in_one_query(user_id, expected):
    engine = create_engine("sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False})
    NotifyRecord.__table__.create(engine)
    with Session(engine) as db:
        db.connection().exec_driver_sql("CREATE TABLE biz_order (id INTEGER PRIMARY KEY, order_no TEXT)")
        db.connection().exec_driver_sql("INSERT INTO biz_order VALUES (11, 'N11')")
        for key, order, read, receiver, channel in [
            (1, 10, 0, 1, "INTERNAL"),
            (2, 10, 1, 1, "INTERNAL"),
            (3, None, 2, 1, "INTERNAL"),
            (4, 11, 0, 1, "INTERNAL"),
            (5, 11, 1, 2, "INTERNAL"),
            (6, 11, 1, 1, "EMAIL"),
        ]:
            db.add(NotifyRecord(
                id=key, order_id=order, is_read=read, receiver_user_id=receiver,
                notify_channel=channel, notify_type="TEST", notify_title="Test",
                send_status="SENT", created_at=datetime(2026, 1, 1),
            ))
        db.flush()
        app = FastAPI()
        app.include_router(router, prefix="/notifications")
        app.dependency_overrides[get_db] = lambda: db
        app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(id=user_id)
        sql = []
        event.listen(db.connection(), "before_cursor_execute", lambda *args: sql.append(args[2]))
        with TestClient(app) as client:
            page = client.get("/notifications?page=1&page_size=1")
            before = len(sql)
            sql.clear()
            badge = client.get("/notifications?page=1&page_size=1&count_only=true")
            assert badge.status_code == page.status_code == 200
            assert badge.json() == {**page.json(), "items": []}
            assert len(page.json()["items"]) == int(user_id != 3)
            assert page.json()["unread_total"] == expected
            assert len(sql) == 1
            assert len(badge.content) <= len(page.content)
            print(user_id, "SQL", before, len(sql), "bytes", len(page.content), len(badge.content))
