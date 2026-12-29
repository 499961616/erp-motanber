from types import SimpleNamespace
from unittest.mock import patch

from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session
from sqlalchemy.schema import CreateTable

from app.api.v1 import configs
from app.models.config_option import ConfigOption


def test_order_form_options():
    engine = create_engine("sqlite://")
    with Session(engine) as db:
        ddl = str(CreateTable(ConfigOption.__table__).compile(engine))
        db.connection().exec_driver_sql(ddl.replace("config_type VARCHAR(50)", "config_type VARCHAR(50) COLLATE NOCASE"))
        for key, kind, value, position, status in [
            (1, "COUNTRY_TYPE", "MY", 0, 1),
            (2, "country_type", "VN", 0, 1),
            (3, "warehouse_region", "West", 0, 1),
            (4, "product_line", "A", 1, 1),
            (5, "product_line", "B", 1, 1),
            (6, "product_line", "C", 0, 1),
            (7, "supplier", "Inactive", 0, 0),
            (8, "other", "Hidden", 0, 1),
        ]:
            db.add(ConfigOption(id=key, config_type=kind, config_key=str(key), config_value=value,
                                country_value="MY", warehouse_address="X,Y", sort_no=position, status=status))
        db.flush()
        statements = []
        event.listen(db.connection(), "before_cursor_execute", lambda *args: statements.append(args[2]))
        scope = SimpleNamespace(country="MY", erp_warehouse_region="West", erp_warehouse_address="Y")
        with patch.multiple(
            configs,
            list_product_catalog_items=lambda db: [],
            list_active_shipping_companies=lambda db: [],
            list_active_transit_warehouse_configs=lambda db: [],
            list_user_data_permissions=lambda db, uid: [scope],
        ):
            result = configs.get_order_form_options(db, SimpleNamespace(id=1, user_roles=[]))
        assert [item.id for item in result.local_countries] == [1]
        assert [item.warehouse_address for item in result.warehouse_regions] == ["Y"]
        assert [item.id for item in result.product_lines] == [6, 4, 5]
        assert result.suppliers == []
        assert len(statements) == 1
