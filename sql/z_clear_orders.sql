USE logistics_system;

SET NAMES utf8mb4;

-- Clear order business data before deployment or when resetting an environment.
-- This keeps users, roles, config options, product catalog, warehouses, and API settings.
-- The z_ prefix makes Docker's MySQL entrypoint run this after init.sql, patches, and seed.sql.

SET FOREIGN_KEY_CHECKS = 0;

TRUNCATE TABLE biz_notify_record;
TRUNCATE TABLE biz_payment_record;
TRUNCATE TABLE biz_erp_sync_record;
TRUNCATE TABLE biz_order_tracking_log;
TRUNCATE TABLE biz_order_tracking_no;
TRUNCATE TABLE biz_order_status_log;
TRUNCATE TABLE biz_order_change_log;
TRUNCATE TABLE biz_order_item;
TRUNCATE TABLE biz_file_attachment;
TRUNCATE TABLE biz_order;

SET FOREIGN_KEY_CHECKS = 1;

SET @clear_transit_sync_log_sql = (
  SELECT IF(
    COUNT(*) > 0,
    'TRUNCATE TABLE biz_transit_sync_log',
    'SELECT ''biz_transit_sync_log does not exist, skipped'' AS message'
  )
  FROM information_schema.tables
  WHERE table_schema = DATABASE()
    AND table_name = 'biz_transit_sync_log'
);
PREPARE clear_transit_sync_log_stmt FROM @clear_transit_sync_log_sql;
EXECUTE clear_transit_sync_log_stmt;
DEALLOCATE PREPARE clear_transit_sync_log_stmt;
