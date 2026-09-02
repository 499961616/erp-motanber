SET @parent_column_exists = (
  SELECT COUNT(*) FROM information_schema.columns
  WHERE table_schema = DATABASE()
    AND table_name = 'biz_order'
    AND column_name = 'factory_preorder_id'
);
SET @parent_column_sql = IF(
  @parent_column_exists = 0,
  'ALTER TABLE biz_order ADD COLUMN factory_preorder_id BIGINT NULL AFTER supplier_name',
  'SELECT 1'
);
PREPARE parent_column_stmt FROM @parent_column_sql;
EXECUTE parent_column_stmt;
DEALLOCATE PREPARE parent_column_stmt;

SET @source_column_exists = (
  SELECT COUNT(*) FROM information_schema.columns
  WHERE table_schema = DATABASE()
    AND table_name = 'biz_order'
    AND column_name = 'purchase_source'
);
SET @source_column_sql = IF(
  @source_column_exists = 0,
  'ALTER TABLE biz_order ADD COLUMN purchase_source VARCHAR(30) NULL AFTER factory_preorder_id',
  'SELECT 1'
);
PREPARE source_column_stmt FROM @source_column_sql;
EXECUTE source_column_stmt;
DEALLOCATE PREPARE source_column_stmt;

SET @idx_parent_exists = (
  SELECT COUNT(*) FROM information_schema.statistics
  WHERE table_schema = DATABASE()
    AND table_name = 'biz_order'
    AND index_name = 'idx_order_factory_preorder'
);
SET @idx_parent_sql = IF(
  @idx_parent_exists = 0,
  'ALTER TABLE biz_order ADD KEY idx_order_factory_preorder (factory_preorder_id)',
  'SELECT 1'
);
PREPARE idx_parent_stmt FROM @idx_parent_sql;
EXECUTE idx_parent_stmt;
DEALLOCATE PREPARE idx_parent_stmt;

SET @idx_source_exists = (
  SELECT COUNT(*) FROM information_schema.statistics
  WHERE table_schema = DATABASE()
    AND table_name = 'biz_order'
    AND index_name = 'idx_order_purchase_source'
);
SET @idx_source_sql = IF(
  @idx_source_exists = 0,
  'ALTER TABLE biz_order ADD KEY idx_order_purchase_source (purchase_source)',
  'SELECT 1'
);
PREPARE idx_source_stmt FROM @idx_source_sql;
EXECUTE idx_source_stmt;
DEALLOCATE PREPARE idx_source_stmt;

SET @fk_parent_exists = (
  SELECT COUNT(*) FROM information_schema.table_constraints
  WHERE constraint_schema = DATABASE()
    AND table_name = 'biz_order'
    AND constraint_name = 'fk_order_factory_preorder'
    AND constraint_type = 'FOREIGN KEY'
);
SET @fk_parent_sql = IF(
  @fk_parent_exists = 0,
  'ALTER TABLE biz_order ADD CONSTRAINT fk_order_factory_preorder FOREIGN KEY (factory_preorder_id) REFERENCES biz_factory_preorder (id)',
  'SELECT 1'
);
PREPARE fk_parent_stmt FROM @fk_parent_sql;
EXECUTE fk_parent_stmt;
DEALLOCATE PREPARE fk_parent_stmt;
