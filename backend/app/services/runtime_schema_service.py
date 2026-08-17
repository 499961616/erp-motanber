from sqlalchemy import inspect, text

from app.core.database import engine


def ensure_runtime_schema() -> None:
    """
    开发环境自动补全缺失列/表，确保应用启动时数据库结构与模型一致。

    建议：新增 schema 变更时，优先使用 Alembic 生成迁移脚本（运行后运行
    `alembic revision --autogenerate -m "描述"` 然后 `alembic upgrade head`）。
    本模块仅保留历史遗留的自动补全逻辑作为开发环境的安全网。
    """
    _ensure_order_tracking_transit_warehouse_column()
    _ensure_system_api_config_warehouse_region_column()
    _ensure_config_option_warehouse_address_column()
    _ensure_config_option_warehouse_extra_columns()
    _ensure_order_warehouse_address_column()
    _ensure_order_first_leg_fee_amount_column()
    _ensure_inventory_claim_columns()
    _ensure_inventory_claim_table()
    _ensure_user_data_permission_table()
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


def _ensure_config_option_warehouse_address_column() -> None:
    inspector = inspect(engine)
    columns = {column["name"]: column for column in inspector.get_columns("biz_config_option")}
    if "warehouse_address" in columns:
        warehouse_address_column = columns["warehouse_address"]
        warehouse_address_length = getattr(warehouse_address_column["type"], "length", None)
        if warehouse_address_length is None or warehouse_address_length >= 1000:
            return
        with engine.begin() as connection:
            connection.execute(text("ALTER TABLE biz_config_option MODIFY COLUMN warehouse_address VARCHAR(1000) NULL"))
        return
    with engine.begin() as connection:
        connection.execute(text("ALTER TABLE biz_config_option ADD COLUMN warehouse_address VARCHAR(1000) NULL"))


def _ensure_config_option_warehouse_extra_columns() -> None:
    inspector = inspect(engine)
    columns = {column["name"]: column for column in inspector.get_columns("biz_config_option")}
    definitions = {
        "warehouse_name": "VARCHAR(120) NULL",
        "receiver_address": "VARCHAR(1000) NULL",
        "return_address": "VARCHAR(1000) NULL",
        "erp_name": "VARCHAR(100) NULL",
        "erp_url": "VARCHAR(500) NULL",
    }
    with engine.begin() as connection:
        for column_name, definition in definitions.items():
            if column_name not in columns:
                connection.execute(text(f"ALTER TABLE biz_config_option ADD COLUMN {column_name} {definition}"))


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


def _ensure_user_data_permission_table() -> None:
    inspector = inspect(engine)
    table_names = set(inspector.get_table_names())
    if "sys_user_data_permission" in table_names:
        with engine.begin() as connection:
            connection.execute(text("ALTER TABLE sys_user_data_permission CONVERT TO CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci"))
        return
    with engine.begin() as connection:
        connection.execute(
            text(
                """
                CREATE TABLE sys_user_data_permission (
                    id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,
                    user_id BIGINT NOT NULL,
                    country VARCHAR(50) NULL,
                    erp_warehouse_region VARCHAR(100) NULL,
                    erp_warehouse_address VARCHAR(120) NULL,
                    product_code VARCHAR(100) NULL,
                    color VARCHAR(50) NULL,
                    status INT NOT NULL DEFAULT 1,
                    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                    KEY idx_user_data_permission_user (user_id),
                    KEY idx_user_data_permission_scope (
                        country,
                        erp_warehouse_region,
                        erp_warehouse_address,
                        product_code,
                        color
                    ),
                    CONSTRAINT fk_user_data_permission_user FOREIGN KEY (user_id) REFERENCES sys_user (id)
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci
                """
            )
        )


def _ensure_order_warehouse_address_column() -> None:
    inspector = inspect(engine)
    columns = {column["name"]: column for column in inspector.get_columns("biz_order")}
    if "erp_warehouse_address" in columns:
        column = columns["erp_warehouse_address"]
        length = getattr(column["type"], "length", None)
        if length is None or length >= 120:
            return
        with engine.begin() as connection:
            connection.execute(text("ALTER TABLE biz_order MODIFY COLUMN erp_warehouse_address VARCHAR(120) NULL"))
        return
    with engine.begin() as connection:
        connection.execute(text("ALTER TABLE biz_order ADD COLUMN erp_warehouse_address VARCHAR(120) NULL AFTER erp_warehouse_region"))



def _ensure_order_first_leg_fee_amount_column() -> None:
    inspector = inspect(engine)
    columns = {column["name"] for column in inspector.get_columns("biz_order")}
    if "first_leg_fee_amount" in columns:
        return
    with engine.begin() as connection:
        connection.execute(text("ALTER TABLE biz_order ADD COLUMN first_leg_fee_amount DECIMAL(12,2) NULL AFTER order_amount"))


def _ensure_inventory_claim_columns() -> None:
    inspector = inspect(engine)
    columns = {column["name"] for column in inspector.get_columns("biz_inventory_stock")}
    statements = []
    if "claimed_by_id" not in columns:
        statements.append("ALTER TABLE biz_inventory_stock ADD COLUMN claimed_by_id BIGINT NULL AFTER in_transit_qty")
    if "claimed_by_name" not in columns:
        statements.append("ALTER TABLE biz_inventory_stock ADD COLUMN claimed_by_name VARCHAR(50) NULL AFTER claimed_by_id")
    if "claimed_at" not in columns:
        statements.append("ALTER TABLE biz_inventory_stock ADD COLUMN claimed_at DATETIME NULL AFTER claimed_by_name")
    if "dashboard_visible" not in columns:
        statements.append(
            "ALTER TABLE biz_inventory_stock ADD COLUMN dashboard_visible TINYINT NOT NULL DEFAULT 1 AFTER claimed_at"
        )
    if not statements:
        return
    with engine.begin() as connection:
        for statement in statements:
            connection.execute(text(statement))


def _ensure_inventory_claim_table() -> None:
    inspector = inspect(engine)
    table_names = set(inspector.get_table_names())
    if "biz_inventory_claim" not in table_names:
        with engine.begin() as connection:
            connection.execute(
                text(
                    """
                    CREATE TABLE biz_inventory_claim (
                        id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,
                        stock_id BIGINT NOT NULL,
                        operator_id BIGINT NOT NULL,
                        operator_name VARCHAR(50) NULL,
                        dashboard_visible TINYINT NOT NULL DEFAULT 1,
                        claimed_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
                        created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
                        updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                        UNIQUE KEY uk_inventory_claim_stock_operator (stock_id, operator_id),
                        KEY idx_inventory_claim_operator (operator_id),
                        KEY idx_inventory_claim_stock (stock_id)
                    )
                    """
                )
            )

    with engine.begin() as connection:
        connection.execute(
            text(
                """
                INSERT IGNORE INTO biz_inventory_claim (
                    stock_id,
                    operator_id,
                    operator_name,
                    dashboard_visible,
                    claimed_at,
                    created_at,
                    updated_at
                )
                SELECT
                    id,
                    claimed_by_id,
                    claimed_by_name,
                    COALESCE(dashboard_visible, 1),
                    COALESCE(claimed_at, CURRENT_TIMESTAMP),
                    CURRENT_TIMESTAMP,
                    CURRENT_TIMESTAMP
                FROM biz_inventory_stock
                WHERE claimed_by_id IS NOT NULL
                """
            )
        )
