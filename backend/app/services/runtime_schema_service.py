from sqlalchemy import inspect, text

from app.core.database import Base, engine
from app.models.factory_preorder import (
    FactoryPreorder,
    FactoryPreorderAllocation,
    FactoryPreorderItem,
    FactoryPreorderPayment,
    FactoryPreorderProduction,
    FactoryPreorderStop,
    FactoryPreorderShipment,
    FactoryPreorderShipmentItem,
)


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
    _ensure_order_factory_preorder_columns()
    _ensure_order_item_quantity_change_columns()
    _ensure_overseas_warehouse_confirmed_status()
    _ensure_inventory_claim_columns()
    _ensure_inventory_claim_table()
    _ensure_user_data_permission_table()
    _ensure_transit_sync_log_table()
    _ensure_factory_preorder_tables()
    _ensure_factory_preorder_country_column()
    _ensure_factory_preorder_release_column()
    _ensure_factory_preorder_stop_schema()
    _ensure_factory_preorder_auto_paid_columns()
    _ensure_factory_preorder_warehouse_receipt_columns()


def _ensure_factory_preorder_tables() -> None:
    Base.metadata.create_all(
        bind=engine,
        tables=[
            FactoryPreorder.__table__,
            FactoryPreorderItem.__table__,
            FactoryPreorderProduction.__table__,
            FactoryPreorderStop.__table__,
            FactoryPreorderPayment.__table__,
            FactoryPreorderAllocation.__table__,
            FactoryPreorderShipment.__table__,
            FactoryPreorderShipmentItem.__table__,
        ],
        checkfirst=True,
    )


def _ensure_factory_preorder_country_column() -> None:
    inspector = inspect(engine)
    columns = {column["name"] for column in inspector.get_columns("biz_factory_preorder")}
    if "country" in columns:
        return
    with engine.begin() as connection:
        connection.execute(
            text("ALTER TABLE biz_factory_preorder ADD COLUMN country VARCHAR(50) NULL AFTER supplier_name")
        )


def _ensure_factory_preorder_release_column() -> None:
    inspector = inspect(engine)
    columns = {column["name"] for column in inspector.get_columns("biz_factory_preorder_item")}
    if "released_qty" in columns:
        return
    with engine.begin() as connection:
        connection.execute(
            text("ALTER TABLE biz_factory_preorder_item ADD COLUMN released_qty INT NOT NULL DEFAULT 0 AFTER produced_qty")
        )
        connection.execute(
            text("UPDATE biz_factory_preorder_item SET released_qty = produced_qty WHERE released_qty = 0 AND produced_qty > 0")
        )


def _ensure_factory_preorder_stop_schema() -> None:
    inspector = inspect(engine)
    columns = {column["name"] for column in inspector.get_columns("biz_factory_preorder_item")}
    if "stopped_qty" not in columns:
        with engine.begin() as connection:
            connection.execute(
                text("ALTER TABLE biz_factory_preorder_item ADD COLUMN stopped_qty INT NOT NULL DEFAULT 0 AFTER produced_qty")
            )
    FactoryPreorderStop.__table__.create(bind=engine, checkfirst=True)


def _ensure_factory_preorder_auto_paid_columns() -> None:
    inspector = inspect(engine)
    columns = {column["name"] for column in inspector.get_columns("biz_factory_preorder")}
    statements = []
    if "auto_paid" not in columns:
        statements.append(
            "ALTER TABLE biz_factory_preorder ADD COLUMN auto_paid TINYINT NOT NULL DEFAULT 0 AFTER status"
        )
    if "auto_paid_at" not in columns:
        statements.append(
            "ALTER TABLE biz_factory_preorder ADD COLUMN auto_paid_at DATETIME NULL AFTER auto_paid"
        )
    with engine.begin() as connection:
        for statement in statements:
            connection.execute(text(statement))


def _ensure_factory_preorder_warehouse_receipt_columns() -> None:
    inspector = inspect(engine)
    item_columns = {column["name"] for column in inspector.get_columns("biz_factory_preorder_item")}
    allocation_columns = {
        column["name"] for column in inspector.get_columns("biz_factory_preorder_allocation")
    }
    statements = []
    if "warehouse_received_qty" not in item_columns:
        statements.append(
            "ALTER TABLE biz_factory_preorder_item ADD COLUMN warehouse_received_qty INT NOT NULL DEFAULT 0 AFTER shipped_qty"
        )
    if "warehouse_received_qty" not in allocation_columns:
        statements.append(
            "ALTER TABLE biz_factory_preorder_allocation ADD COLUMN warehouse_received_qty INT NULL AFTER shipped_qty"
        )
    with engine.begin() as connection:
        for statement in statements:
            connection.execute(text(statement))
        connection.execute(
            text(
                """
                UPDATE biz_factory_preorder_allocation AS allocation
                JOIN biz_order_item AS order_item ON order_item.id = allocation.order_item_id
                SET allocation.warehouse_received_qty = ROUND(
                    order_item.overseas_warehouse_received_qty * allocation.allocated_qty
                    / order_item.warehouse_receipt_previous_qty
                )
                WHERE allocation.warehouse_received_qty IS NULL
                  AND allocation.status <> 'RELEASED'
                  AND order_item.overseas_warehouse_received_qty IS NOT NULL
                  AND order_item.warehouse_receipt_previous_qty > 0
                """
            )
        )
        connection.execute(
            text(
                """
                UPDATE biz_factory_preorder_item AS preorder_item
                LEFT JOIN (
                    SELECT preorder_item_id, SUM(COALESCE(warehouse_received_qty, 0)) AS received_qty
                    FROM biz_factory_preorder_allocation
                    WHERE status <> 'RELEASED'
                    GROUP BY preorder_item_id
                ) AS receipt_summary ON receipt_summary.preorder_item_id = preorder_item.id
                SET preorder_item.warehouse_received_qty = COALESCE(receipt_summary.received_qty, 0)
                WHERE preorder_item.warehouse_received_qty <> COALESCE(receipt_summary.received_qty, 0)
                """
            )
        )


def _ensure_order_item_quantity_change_columns() -> None:
    inspector = inspect(engine)
    columns = {column["name"] for column in inspector.get_columns("biz_order_item")}
    statements = []
    if "overseas_warehouse_received_qty" not in columns:
        statements.append(
            "ALTER TABLE biz_order_item ADD COLUMN overseas_warehouse_received_qty INT NULL AFTER quantity"
        )
    if "warehouse_receipt_previous_qty" not in columns:
        statements.append(
            "ALTER TABLE biz_order_item ADD COLUMN warehouse_receipt_previous_qty INT NULL AFTER overseas_warehouse_received_qty"
        )
    if "original_quantity" not in columns:
        statements.append("ALTER TABLE biz_order_item ADD COLUMN original_quantity INT NULL AFTER quantity")
    if "quantity_change_reason" not in columns:
        statements.append("ALTER TABLE biz_order_item ADD COLUMN quantity_change_reason VARCHAR(500) NULL AFTER original_quantity")
    if "quantity_changed_by" not in columns:
        statements.append("ALTER TABLE biz_order_item ADD COLUMN quantity_changed_by BIGINT NULL AFTER quantity_change_reason")
    if "quantity_changed_by_name" not in columns:
        statements.append("ALTER TABLE biz_order_item ADD COLUMN quantity_changed_by_name VARCHAR(50) NULL AFTER quantity_changed_by")
    if "quantity_changed_at" not in columns:
        statements.append("ALTER TABLE biz_order_item ADD COLUMN quantity_changed_at DATETIME NULL AFTER quantity_changed_by_name")
    with engine.begin() as connection:
        for statement in statements:
            connection.execute(text(statement))
        connection.execute(
            text(
                """
                UPDATE biz_order_item
                SET order_amount = CASE
                        WHEN order_amount IS NULL THEN NULL
                        WHEN quantity > 0 THEN ROUND(order_amount / quantity * overseas_warehouse_received_qty, 2)
                        ELSE order_amount
                    END,
                    warehouse_receipt_previous_qty = quantity,
                    quantity = overseas_warehouse_received_qty
                WHERE overseas_warehouse_received_qty IS NOT NULL
                  AND warehouse_receipt_previous_qty IS NULL
                """
            )
        )
        connection.execute(
            text(
                """
                UPDATE biz_order AS orders
                JOIN (
                    SELECT order_id,
                           SUM(quantity) AS total_quantity,
                           SUM(CASE WHEN order_amount IS NOT NULL THEN 1 ELSE 0 END) AS amount_count,
                           SUM(COALESCE(order_amount, 0)) AS total_amount
                    FROM biz_order_item
                    GROUP BY order_id
                ) AS item_summary ON item_summary.order_id = orders.id
                SET orders.quantity = item_summary.total_quantity,
                    orders.order_amount = CASE
                        WHEN item_summary.amount_count > 0 THEN item_summary.total_amount
                        ELSE orders.order_amount
                    END
                WHERE EXISTS (
                    SELECT 1
                    FROM biz_order_item AS received_item
                    WHERE received_item.order_id = orders.id
                      AND received_item.overseas_warehouse_received_qty IS NOT NULL
                )
                  AND (
                    orders.quantity <> item_summary.total_quantity
                    OR (
                        item_summary.amount_count > 0
                        AND (orders.order_amount IS NULL OR orders.order_amount <> item_summary.total_amount)
                    )
                  )
                """
            )
        )


def _ensure_overseas_warehouse_confirmed_status() -> None:
    with engine.begin() as connection:
        connection.execute(
            text(
                """
                UPDATE biz_config_option
                SET config_value = '海外仓入仓已确认',
                    sort_no = 10,
                    status = 1,
                    remark = '订单状态枚举'
                WHERE config_type = 'order_status'
                  AND config_key = 'OVERSEAS_WAREHOUSE_CONFIRMED'
                """
            )
        )
        connection.execute(
            text(
                """
                INSERT INTO biz_config_option (
                    config_type, config_key, config_value, sort_no, status, remark
                )
                SELECT 'order_status', 'OVERSEAS_WAREHOUSE_CONFIRMED', '海外仓入仓已确认', 10, 1, '订单状态枚举'
                WHERE NOT EXISTS (
                    SELECT 1
                    FROM biz_config_option
                    WHERE config_type = 'order_status'
                      AND config_key = 'OVERSEAS_WAREHOUSE_CONFIRMED'
                )
                """
            )
        )
        connection.execute(
            text(
                """
                UPDATE biz_config_option
                SET sort_no = CASE config_key
                    WHEN 'DOMESTIC_FINISHED' THEN 11
                    WHEN 'CANCELLED' THEN 12
                    WHEN 'VOID_REQUESTED' THEN 13
                    WHEN 'VOIDED' THEN 14
                    ELSE sort_no
                END
                WHERE config_type = 'order_status'
                  AND config_key IN ('DOMESTIC_FINISHED', 'CANCELLED', 'VOID_REQUESTED', 'VOIDED')
                """
            )
        )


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


def _ensure_order_factory_preorder_columns() -> None:
    inspector = inspect(engine)
    columns = {column["name"] for column in inspector.get_columns("biz_order")}
    with engine.begin() as connection:
        if "requested_factory_preorder_id" not in columns:
            connection.execute(
                text("ALTER TABLE biz_order ADD COLUMN requested_factory_preorder_id BIGINT NULL AFTER supplier_name")
            )
        if "factory_preorder_id" not in columns:
            connection.execute(
                text("ALTER TABLE biz_order ADD COLUMN factory_preorder_id BIGINT NULL AFTER requested_factory_preorder_id")
            )
        if "purchase_source" not in columns:
            connection.execute(
                text("ALTER TABLE biz_order ADD COLUMN purchase_source VARCHAR(30) NULL AFTER factory_preorder_id")
            )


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
