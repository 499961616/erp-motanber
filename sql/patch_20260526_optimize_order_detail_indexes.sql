SET @schema_name := DATABASE();

SET @index_exists := (
  SELECT COUNT(1)
  FROM information_schema.statistics
  WHERE table_schema = @schema_name
    AND table_name = 'biz_order_item'
    AND index_name = 'idx_order_id_id'
);
SET @sql := IF(
  @index_exists = 0,
  'ALTER TABLE biz_order_item ADD INDEX idx_order_id_id (order_id, id)',
  'SELECT 1'
);
PREPARE stmt FROM @sql;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

SET @index_exists := (
  SELECT COUNT(1)
  FROM information_schema.statistics
  WHERE table_schema = @schema_name
    AND table_name = 'biz_order_tracking_no'
    AND index_name = 'idx_order_id_deleted_created_at'
);
SET @sql := IF(
  @index_exists = 0,
  'ALTER TABLE biz_order_tracking_no ADD INDEX idx_order_id_deleted_created_at (order_id, is_deleted, created_at, id)',
  'SELECT 1'
);
PREPARE stmt FROM @sql;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

SET @index_exists := (
  SELECT COUNT(1)
  FROM information_schema.statistics
  WHERE table_schema = @schema_name
    AND table_name = 'biz_order_tracking_log'
    AND index_name = 'idx_order_id_created_at'
);
SET @sql := IF(
  @index_exists = 0,
  'ALTER TABLE biz_order_tracking_log ADD INDEX idx_order_id_created_at (order_id, created_at, id)',
  'SELECT 1'
);
PREPARE stmt FROM @sql;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

SET @index_exists := (
  SELECT COUNT(1)
  FROM information_schema.statistics
  WHERE table_schema = @schema_name
    AND table_name = 'biz_order_status_log'
    AND index_name = 'idx_order_id_created_at'
);
SET @sql := IF(
  @index_exists = 0,
  'ALTER TABLE biz_order_status_log ADD INDEX idx_order_id_created_at (order_id, created_at, id)',
  'SELECT 1'
);
PREPARE stmt FROM @sql;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

SET @index_exists := (
  SELECT COUNT(1)
  FROM information_schema.statistics
  WHERE table_schema = @schema_name
    AND table_name = 'biz_order_change_log'
    AND index_name = 'idx_order_id_created_at'
);
SET @sql := IF(
  @index_exists = 0,
  'ALTER TABLE biz_order_change_log ADD INDEX idx_order_id_created_at (order_id, created_at, id)',
  'SELECT 1'
);
PREPARE stmt FROM @sql;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

SET @index_exists := (
  SELECT COUNT(1)
  FROM information_schema.statistics
  WHERE table_schema = @schema_name
    AND table_name = 'biz_file_attachment'
    AND index_name = 'idx_business_file_created_at'
);
SET @sql := IF(
  @index_exists = 0,
  'ALTER TABLE biz_file_attachment ADD INDEX idx_business_file_created_at (business_type, business_id, file_type, created_at, id)',
  'SELECT 1'
);
PREPARE stmt FROM @sql;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;
