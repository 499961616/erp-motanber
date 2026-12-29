from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session

from app.models.system_api_config import SystemApiConfig
from app.services.system_settings_service import list_transit_warehouse_configs


def test_config_page_counts_and_order():
    engine = create_engine("sqlite://")
    SystemApiConfig.__table__.create(engine)
    with Session(engine) as db:
        for key in range(1, 5):
            db.add(SystemApiConfig(
                id=key, config_type="transit_warehouse" if key < 4 else "express_api",
                provider_code=str(key), provider_name=f"Depot {key}", status=int(key != 1),
            ))
        db.flush()
        sql = []
        event.listen(db.connection(), "before_cursor_execute", lambda *args: sql.append(args[2]))
        for page, size, keyword, ids, total, statements in [
            (1, 200, None, [2, 3, 1], 3, 1),
            (1, 200, "missing", [], 0, 1),
            (1, 200, " Depot 1 ", [1], 1, 1),
            (1, 3, None, [2, 3, 1], 3, 2),
            (1, 2, None, [2, 3], 3, 2),
            (2, 2, None, [1], 3, 2),
            (3, 2, None, [], 3, 2),
        ]:
            sql.clear()
            rows, count = list_transit_warehouse_configs(db, page=page, page_size=size, keyword=keyword)
            assert ([row.id for row in rows], count, len(sql)) == (ids, total, statements)
