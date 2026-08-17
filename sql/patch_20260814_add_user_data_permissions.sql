CREATE TABLE IF NOT EXISTS sys_user_data_permission (
  id BIGINT NOT NULL AUTO_INCREMENT,
  user_id BIGINT NOT NULL COMMENT '用户ID',
  country VARCHAR(50) DEFAULT NULL COMMENT '国家，空表示全部国家',
  erp_warehouse_region VARCHAR(100) DEFAULT NULL COMMENT 'ERP仓库地区，空表示全部仓区',
  erp_warehouse_address VARCHAR(120) DEFAULT NULL COMMENT '仓库地址，空表示全部仓库地址',
  product_code VARCHAR(100) DEFAULT NULL COMMENT 'SKU，空表示全部SKU',
  color VARCHAR(50) DEFAULT NULL COMMENT '颜色，空表示全部颜色',
  status INT NOT NULL DEFAULT 1 COMMENT '状态：1启用，0停用',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  KEY idx_user_data_permission_user (user_id),
  KEY idx_user_data_permission_scope (country, erp_warehouse_region, erp_warehouse_address, product_code, color),
  CONSTRAINT fk_user_data_permission_user FOREIGN KEY (user_id) REFERENCES sys_user (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci COMMENT='用户SKU数据权限';
