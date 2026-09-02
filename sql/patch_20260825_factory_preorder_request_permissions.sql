SET @schema_name = DATABASE();

SET @sql = IF(
  EXISTS(
    SELECT 1 FROM information_schema.columns
    WHERE table_schema = @schema_name
      AND table_name = 'biz_order'
      AND column_name = 'requested_factory_preorder_id'
  ),
  'SELECT 1',
  'ALTER TABLE biz_order ADD COLUMN requested_factory_preorder_id BIGINT NULL AFTER supplier_name'
);
PREPARE stmt FROM @sql;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

SET @sql = IF(
  EXISTS(
    SELECT 1 FROM information_schema.statistics
    WHERE table_schema = @schema_name
      AND table_name = 'biz_order'
      AND index_name = 'idx_order_requested_factory_preorder'
  ),
  'SELECT 1',
  'ALTER TABLE biz_order ADD KEY idx_order_requested_factory_preorder (requested_factory_preorder_id)'
);
PREPARE stmt FROM @sql;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;
