CREATE TABLE IF NOT EXISTS biz_inventory_stock (
  id BIGINT PRIMARY KEY AUTO_INCREMENT COMMENT '主键ID',
  product_code VARCHAR(100) NOT NULL COMMENT 'SKU编码',
  color VARCHAR(50) NOT NULL COMMENT '颜色',
  country VARCHAR(50) NOT NULL COMMENT '国家',
  warehouse_region VARCHAR(100) NOT NULL COMMENT 'ERP仓库地区',
  current_qty INT NOT NULL DEFAULT 0 COMMENT '当前库存',
  remark VARCHAR(255) DEFAULT NULL COMMENT '备注',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  UNIQUE KEY uk_inventory_stock_sku_warehouse (product_code, color, country, warehouse_region),
  KEY idx_inventory_stock_country (country),
  KEY idx_inventory_stock_warehouse_region (warehouse_region),
  KEY idx_inventory_stock_product_code (product_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='库存主表';

CREATE TABLE IF NOT EXISTS biz_inventory_txn (
  id BIGINT PRIMARY KEY AUTO_INCREMENT COMMENT '主键ID',
  stock_id BIGINT NOT NULL COMMENT '库存记录ID',
  country VARCHAR(50) NOT NULL COMMENT '国家',
  warehouse_region VARCHAR(100) NOT NULL COMMENT 'ERP仓库地区',
  product_code VARCHAR(100) NOT NULL COMMENT 'SKU编码',
  color VARCHAR(50) NOT NULL COMMENT '颜色',
  change_type VARCHAR(20) NOT NULL COMMENT '变动类型',
  change_qty INT NOT NULL COMMENT '变动数量，入库为正，出库为负',
  before_qty INT NOT NULL COMMENT '变动前库存',
  after_qty INT NOT NULL COMMENT '变动后库存',
  biz_remark VARCHAR(255) DEFAULT NULL COMMENT '业务备注',
  operator_id BIGINT DEFAULT NULL COMMENT '操作人ID',
  operator_name VARCHAR(50) DEFAULT NULL COMMENT '操作人姓名',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  KEY idx_inventory_txn_stock_id (stock_id),
  KEY idx_inventory_txn_warehouse_region (warehouse_region),
  KEY idx_inventory_txn_created_at (created_at),
  CONSTRAINT fk_inventory_txn_stock FOREIGN KEY (stock_id) REFERENCES biz_inventory_stock (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='库存流水表';
