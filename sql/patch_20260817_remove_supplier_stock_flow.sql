DROP TABLE IF EXISTS biz_order_supplier_stock_deduction;
DROP TABLE IF EXISTS biz_supplier_stock_txn;
DROP TABLE IF EXISTS biz_supplier_stock;

ALTER TABLE biz_order_item
  DROP COLUMN supplier_stock_id;
