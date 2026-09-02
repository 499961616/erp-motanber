-- Procurement explicitly releases produced quantity to operations.
SET @release_column_exists = (
  SELECT COUNT(*) FROM information_schema.columns
  WHERE table_schema = DATABASE() AND table_name = 'biz_factory_preorder_item' AND column_name = 'released_qty'
);
SET @release_column_sql = IF(
  @release_column_exists = 0,
  'ALTER TABLE biz_factory_preorder_item ADD COLUMN released_qty INT NOT NULL DEFAULT 0 AFTER produced_qty',
  'SELECT 1'
);
PREPARE release_column_stmt FROM @release_column_sql;
EXECUTE release_column_stmt;
DEALLOCATE PREPARE release_column_stmt;

UPDATE biz_factory_preorder_item SET released_qty = produced_qty WHERE released_qty = 0 AND produced_qty > 0;

SET @original_qty_exists = (
  SELECT COUNT(*) FROM information_schema.columns
  WHERE table_schema = DATABASE() AND table_name = 'biz_order_item' AND column_name = 'original_quantity'
);
SET @original_qty_sql = IF(@original_qty_exists = 0,
  'ALTER TABLE biz_order_item ADD COLUMN original_quantity INT NULL AFTER quantity', 'SELECT 1');
PREPARE original_qty_stmt FROM @original_qty_sql;
EXECUTE original_qty_stmt;
DEALLOCATE PREPARE original_qty_stmt;

SET @quantity_reason_exists = (
  SELECT COUNT(*) FROM information_schema.columns
  WHERE table_schema = DATABASE() AND table_name = 'biz_order_item' AND column_name = 'quantity_change_reason'
);
SET @quantity_reason_sql = IF(@quantity_reason_exists = 0,
  'ALTER TABLE biz_order_item ADD COLUMN quantity_change_reason VARCHAR(500) NULL AFTER original_quantity', 'SELECT 1');
PREPARE quantity_reason_stmt FROM @quantity_reason_sql;
EXECUTE quantity_reason_stmt;
DEALLOCATE PREPARE quantity_reason_stmt;

SET @quantity_changed_by_exists = (
  SELECT COUNT(*) FROM information_schema.columns
  WHERE table_schema = DATABASE() AND table_name = 'biz_order_item' AND column_name = 'quantity_changed_by'
);
SET @quantity_changed_by_sql = IF(@quantity_changed_by_exists = 0,
  'ALTER TABLE biz_order_item ADD COLUMN quantity_changed_by BIGINT NULL AFTER quantity_change_reason', 'SELECT 1');
PREPARE quantity_changed_by_stmt FROM @quantity_changed_by_sql;
EXECUTE quantity_changed_by_stmt;
DEALLOCATE PREPARE quantity_changed_by_stmt;

SET @quantity_changed_by_name_exists = (
  SELECT COUNT(*) FROM information_schema.columns
  WHERE table_schema = DATABASE() AND table_name = 'biz_order_item' AND column_name = 'quantity_changed_by_name'
);
SET @quantity_changed_by_name_sql = IF(@quantity_changed_by_name_exists = 0,
  'ALTER TABLE biz_order_item ADD COLUMN quantity_changed_by_name VARCHAR(50) NULL AFTER quantity_changed_by', 'SELECT 1');
PREPARE quantity_changed_by_name_stmt FROM @quantity_changed_by_name_sql;
EXECUTE quantity_changed_by_name_stmt;
DEALLOCATE PREPARE quantity_changed_by_name_stmt;

SET @quantity_changed_at_exists = (
  SELECT COUNT(*) FROM information_schema.columns
  WHERE table_schema = DATABASE() AND table_name = 'biz_order_item' AND column_name = 'quantity_changed_at'
);
SET @quantity_changed_at_sql = IF(@quantity_changed_at_exists = 0,
  'ALTER TABLE biz_order_item ADD COLUMN quantity_changed_at DATETIME NULL AFTER quantity_changed_by_name', 'SELECT 1');
PREPARE quantity_changed_at_stmt FROM @quantity_changed_at_sql;
EXECUTE quantity_changed_at_stmt;
DEALLOCATE PREPARE quantity_changed_at_stmt;
