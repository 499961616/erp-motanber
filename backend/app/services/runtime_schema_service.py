from sqlalchemy import inspect, text

from app.core.database import engine


def ensure_runtime_schema() -> None:
    _ensure_order_tracking_transit_warehouse_column()
    _ensure_system_api_config_warehouse_region_column()
    _ensure_transit_sync_log_table()


def _ensure_order_tracking_transit_warehouse_column() -> None:
    inspector = inspect(engine)
    column_names = {column["name"] for column in inspector.get_columns("biz_order_tracking_no")}
    if "transit_warehouse_code" in column_names:
        return
    with engine.begin() as connection:
        connection.execute(text("ALTER TABLE biz_order_tracking_no ADD COLUMN transit_warehouse_code VARCHAR(50) NULL"))


def _ensure_system_api_config_warehouse_region_column() -> None:
    inspector = inspect(engine)
    columns = {column["name"]: column for column in inspector.get_columns("sys_api_config")}
    if "warehouse_region" in columns:
        region_column = columns["warehouse_region"]
        region_length = getattr(region_column["type"], "length", None)
        if region_length is None or region_length >= 500:
            return
        with engine.begin() as connection:
            connection.execute(text("ALTER TABLE sys_api_config MODIFY COLUMN warehouse_region VARCHAR(500) NULL"))
        return
    with engine.begin() as connection:
        connection.execute(text("ALTER TABLE sys_api_config ADD COLUMN warehouse_region VARCHAR(500) NULL"))


def _ensure_transit_sync_log_table() -> None:
    inspector = inspect(engine)
    table_names = set(inspector.get_table_names())
    if "biz_transit_sync_log" in table_names:
        return
    with engine.begin() as connection:
        connection.execute(
            text(
                """
                CREATE TABLE biz_transit_sync_log (
                    id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,
                    config_id BIGINT NULL,
                    order_id BIGINT NULL,
                    order_no VARCHAR(50) NULL,
                    provider_code VARCHAR(50) NULL,
                    provider_name VARCHAR(100) NULL,
                    warehouse_region VARCHAR(100) NULL,
                    tracking_no VARCHAR(100) NULL,
                    erp_shipping_no VARCHAR(100) NULL,
                    trigger_type VARCHAR(50) NOT NULL,
                    sync_status VARCHAR(50) NOT NULL,
                    message VARCHAR(500) NULL,
                    source_payload TEXT NULL,
                    operator_id BIGINT NULL,
                    operator_name VARCHAR(50) NULL,
                    started_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    finished_at DATETIME NULL,
                    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
        )
