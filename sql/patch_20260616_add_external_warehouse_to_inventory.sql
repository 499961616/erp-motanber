ALTER TABLE biz_inventory_stock
ADD COLUMN external_warehouse_name VARCHAR(120) NOT NULL DEFAULT '' COMMENT '外部仓区' AFTER warehouse_region;

ALTER TABLE biz_inventory_txn
ADD COLUMN external_warehouse_name VARCHAR(120) NOT NULL DEFAULT '' COMMENT '外部仓区' AFTER warehouse_region;

ALTER TABLE biz_inventory_stock
DROP INDEX uk_inventory_stock_sku_warehouse,
ADD UNIQUE KEY uk_inventory_stock_sku_warehouse (
  product_code,
  color,
  country,
  warehouse_region,
  external_warehouse_name
);

ALTER TABLE biz_inventory_stock
ADD KEY idx_inventory_stock_external_warehouse_name (external_warehouse_name);
