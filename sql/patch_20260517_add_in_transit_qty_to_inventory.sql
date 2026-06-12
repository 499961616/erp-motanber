ALTER TABLE biz_inventory_stock
ADD COLUMN in_transit_qty INT NOT NULL DEFAULT 0 COMMENT 'in transit quantity' AFTER current_qty;
