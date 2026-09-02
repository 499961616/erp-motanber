SET @has_received_qty = (
  SELECT COUNT(*)
  FROM information_schema.columns
  WHERE table_schema = DATABASE()
    AND table_name = 'biz_order_item'
    AND column_name = 'overseas_warehouse_received_qty'
);
SET @received_qty_sql = IF(
  @has_received_qty = 0,
  'ALTER TABLE biz_order_item ADD COLUMN overseas_warehouse_received_qty INT NULL AFTER quantity',
  'SELECT 1'
);
PREPARE received_qty_stmt FROM @received_qty_sql;
EXECUTE received_qty_stmt;
DEALLOCATE PREPARE received_qty_stmt;

SET @has_receipt_previous_qty = (
  SELECT COUNT(*)
  FROM information_schema.columns
  WHERE table_schema = DATABASE()
    AND table_name = 'biz_order_item'
    AND column_name = 'warehouse_receipt_previous_qty'
);
SET @receipt_previous_qty_sql = IF(
  @has_receipt_previous_qty = 0,
  'ALTER TABLE biz_order_item ADD COLUMN warehouse_receipt_previous_qty INT NULL AFTER overseas_warehouse_received_qty',
  'SELECT 1'
);
PREPARE receipt_previous_qty_stmt FROM @receipt_previous_qty_sql;
EXECUTE receipt_previous_qty_stmt;
DEALLOCATE PREPARE receipt_previous_qty_stmt;

SET @has_preorder_item_received_qty = (
  SELECT COUNT(*) FROM information_schema.columns
  WHERE table_schema = DATABASE()
    AND table_name = 'biz_factory_preorder_item'
    AND column_name = 'warehouse_received_qty'
);
SET @preorder_item_received_qty_sql = IF(
  @has_preorder_item_received_qty = 0,
  'ALTER TABLE biz_factory_preorder_item ADD COLUMN warehouse_received_qty INT NOT NULL DEFAULT 0 AFTER shipped_qty',
  'SELECT 1'
);
PREPARE preorder_item_received_qty_stmt FROM @preorder_item_received_qty_sql;
EXECUTE preorder_item_received_qty_stmt;
DEALLOCATE PREPARE preorder_item_received_qty_stmt;

SET @has_allocation_received_qty = (
  SELECT COUNT(*) FROM information_schema.columns
  WHERE table_schema = DATABASE()
    AND table_name = 'biz_factory_preorder_allocation'
    AND column_name = 'warehouse_received_qty'
);
SET @allocation_received_qty_sql = IF(
  @has_allocation_received_qty = 0,
  'ALTER TABLE biz_factory_preorder_allocation ADD COLUMN warehouse_received_qty INT NULL AFTER shipped_qty',
  'SELECT 1'
);
PREPARE allocation_received_qty_stmt FROM @allocation_received_qty_sql;
EXECUTE allocation_received_qty_stmt;
DEALLOCATE PREPARE allocation_received_qty_stmt;

UPDATE biz_order_item
SET order_amount = CASE
      WHEN order_amount IS NULL THEN NULL
      WHEN quantity > 0 THEN ROUND(order_amount / quantity * overseas_warehouse_received_qty, 2)
      ELSE order_amount
    END,
    warehouse_receipt_previous_qty = quantity,
    quantity = overseas_warehouse_received_qty
WHERE overseas_warehouse_received_qty IS NOT NULL
  AND warehouse_receipt_previous_qty IS NULL;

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
  );

UPDATE biz_factory_preorder_allocation AS allocation
JOIN biz_order_item AS order_item ON order_item.id = allocation.order_item_id
SET allocation.warehouse_received_qty = ROUND(
  order_item.overseas_warehouse_received_qty * allocation.allocated_qty
  / order_item.warehouse_receipt_previous_qty
)
WHERE allocation.warehouse_received_qty IS NULL
  AND allocation.status <> 'RELEASED'
  AND order_item.overseas_warehouse_received_qty IS NOT NULL
  AND order_item.warehouse_receipt_previous_qty > 0;

UPDATE biz_factory_preorder_item AS preorder_item
LEFT JOIN (
  SELECT preorder_item_id, SUM(COALESCE(warehouse_received_qty, 0)) AS received_qty
  FROM biz_factory_preorder_allocation
  WHERE status <> 'RELEASED'
  GROUP BY preorder_item_id
) AS receipt_summary ON receipt_summary.preorder_item_id = preorder_item.id
SET preorder_item.warehouse_received_qty = COALESCE(receipt_summary.received_qty, 0)
WHERE preorder_item.warehouse_received_qty <> COALESCE(receipt_summary.received_qty, 0);

UPDATE biz_config_option
SET config_value = '海外仓入仓已确认',
    sort_no = 10,
    status = 1,
    remark = '订单状态枚举'
WHERE config_type = 'order_status'
  AND config_key = 'OVERSEAS_WAREHOUSE_CONFIRMED';

INSERT INTO biz_config_option (
  config_type, config_key, config_value, sort_no, status, remark
)
SELECT 'order_status', 'OVERSEAS_WAREHOUSE_CONFIRMED', '海外仓入仓已确认', 10, 1, '订单状态枚举'
WHERE NOT EXISTS (
  SELECT 1
  FROM biz_config_option
  WHERE config_type = 'order_status'
    AND config_key = 'OVERSEAS_WAREHOUSE_CONFIRMED'
);

UPDATE biz_config_option
SET sort_no = CASE config_key
  WHEN 'DOMESTIC_FINISHED' THEN 11
  WHEN 'CANCELLED' THEN 12
  WHEN 'VOID_REQUESTED' THEN 13
  WHEN 'VOIDED' THEN 14
  ELSE sort_no
END
WHERE config_type = 'order_status'
  AND config_key IN ('DOMESTIC_FINISHED', 'CANCELLED', 'VOID_REQUESTED', 'VOIDED');
