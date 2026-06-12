ALTER TABLE biz_order_tracking_no
ADD COLUMN shipping_company VARCHAR(100) DEFAULT NULL COMMENT '快递公司' AFTER tracking_no;
