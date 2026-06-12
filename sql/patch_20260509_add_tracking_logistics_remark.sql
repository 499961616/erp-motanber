ALTER TABLE biz_order_tracking_no
ADD COLUMN logistics_remark VARCHAR(255) DEFAULT NULL COMMENT 'manual logistics remark' AFTER tracking_remark;
