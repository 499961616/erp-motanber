ALTER TABLE biz_factory_preorder_item
ADD COLUMN IF NOT EXISTS stopped_qty INT NOT NULL DEFAULT 0 AFTER produced_qty;

CREATE TABLE IF NOT EXISTS biz_factory_preorder_stop (
  id BIGINT PRIMARY KEY AUTO_INCREMENT,
  preorder_id BIGINT NOT NULL,
  preorder_item_id BIGINT NOT NULL,
  quantity INT NOT NULL,
  reason VARCHAR(100) NOT NULL,
  remark VARCHAR(500) DEFAULT NULL,
  operator_id BIGINT DEFAULT NULL,
  operator_name VARCHAR(50) DEFAULT NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  KEY idx_factory_stop_preorder (preorder_id),
  KEY idx_factory_stop_item (preorder_item_id),
  CONSTRAINT fk_factory_stop_header FOREIGN KEY (preorder_id) REFERENCES biz_factory_preorder (id),
  CONSTRAINT fk_factory_stop_item FOREIGN KEY (preorder_item_id) REFERENCES biz_factory_preorder_item (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
