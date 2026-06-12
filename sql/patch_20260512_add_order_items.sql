CREATE TABLE IF NOT EXISTS biz_order_item (
  id BIGINT PRIMARY KEY AUTO_INCREMENT COMMENT '主键ID',
  order_id BIGINT NOT NULL COMMENT '订单ID',
  product_name VARCHAR(100) NOT NULL COMMENT '产品名称',
  product_code VARCHAR(100) NOT NULL COMMENT '商品编码',
  goods_name VARCHAR(200) NOT NULL COMMENT '商品名称',
  quantity INT NOT NULL COMMENT '数量',
  color VARCHAR(50) NOT NULL COMMENT '颜色',
  order_amount DECIMAL(12,2) DEFAULT NULL COMMENT '商品订单金额',
  remark VARCHAR(500) DEFAULT NULL COMMENT '商品备注',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  KEY idx_order_id (order_id),
  KEY idx_product_code (product_code),
  KEY idx_color (color),
  CONSTRAINT fk_order_item_order FOREIGN KEY (order_id) REFERENCES biz_order (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='订单商品明细表';

INSERT INTO biz_order_item (
  order_id,
  product_name,
  product_code,
  goods_name,
  quantity,
  color,
  order_amount,
  remark,
  created_at,
  updated_at
)
SELECT
  o.id,
  o.product_name,
  o.product_code,
  o.goods_name,
  o.quantity,
  o.color,
  o.order_amount,
  o.remark,
  o.created_at,
  o.updated_at
FROM biz_order o
LEFT JOIN biz_order_item oi ON oi.order_id = o.id
WHERE oi.id IS NULL;
