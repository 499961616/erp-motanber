-- 物流管理系统初始化建表脚本
-- 技术栈假设：MySQL 8.x / utf8mb4

CREATE DATABASE IF NOT EXISTS logistics_system
  DEFAULT CHARACTER SET utf8mb4
  DEFAULT COLLATE utf8mb4_general_ci;

USE logistics_system;

SET NAMES utf8mb4;
SET FOREIGN_KEY_CHECKS = 0;

-- ----------------------------
-- 1. 角色表
-- ----------------------------
CREATE TABLE IF NOT EXISTS sys_role (
  id BIGINT PRIMARY KEY AUTO_INCREMENT COMMENT '主键ID',
  role_code VARCHAR(50) NOT NULL COMMENT '角色编码',
  role_name VARCHAR(50) NOT NULL COMMENT '角色名称',
  status TINYINT NOT NULL DEFAULT 1 COMMENT '状态:1启用,0停用',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  UNIQUE KEY uk_role_code (role_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='角色表';

-- ----------------------------
-- 2. 用户表
-- ----------------------------
CREATE TABLE IF NOT EXISTS sys_user (
  id BIGINT PRIMARY KEY AUTO_INCREMENT COMMENT '主键ID',
  username VARCHAR(50) NOT NULL COMMENT '登录账号',
  password_hash VARCHAR(255) NOT NULL COMMENT '密码哈希',
  real_name VARCHAR(50) NOT NULL COMMENT '真实姓名',
  email VARCHAR(100) DEFAULT NULL COMMENT '邮箱',
  phone VARCHAR(30) DEFAULT NULL COMMENT '手机号',
  status TINYINT NOT NULL DEFAULT 1 COMMENT '状态:1启用,0停用',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  UNIQUE KEY uk_username (username)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='用户表';

-- ----------------------------
-- 3. 用户角色关联表
-- ----------------------------
CREATE TABLE IF NOT EXISTS sys_user_role (
  id BIGINT PRIMARY KEY AUTO_INCREMENT COMMENT '主键ID',
  user_id BIGINT NOT NULL COMMENT '用户ID',
  role_id BIGINT NOT NULL COMMENT '角色ID',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  UNIQUE KEY uk_user_role (user_id, role_id),
  KEY idx_role_id (role_id),
  CONSTRAINT fk_user_role_user FOREIGN KEY (user_id) REFERENCES sys_user (id),
  CONSTRAINT fk_user_role_role FOREIGN KEY (role_id) REFERENCES sys_role (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='用户角色关联表';

-- ----------------------------
-- 4. 快递公司资料表
-- ----------------------------
CREATE TABLE IF NOT EXISTS biz_shipping_company (
  id BIGINT PRIMARY KEY AUTO_INCREMENT COMMENT '主键ID',
  company_name VARCHAR(100) NOT NULL COMMENT '公司名称',
  company_code VARCHAR(100) NOT NULL COMMENT '公司编码',
  company_type VARCHAR(100) NOT NULL COMMENT '公司类型',
  status TINYINT NOT NULL DEFAULT 1 COMMENT '状态:1启用,0停用',
  created_by BIGINT DEFAULT NULL COMMENT '创建人ID',
  updated_by BIGINT DEFAULT NULL COMMENT '更新人ID',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  UNIQUE KEY uk_company_code (company_code),
  KEY idx_company_name (company_name),
  KEY idx_company_type (company_type),
  KEY idx_status (status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='快递公司资料表';

-- ----------------------------
-- 5. 订单主表
-- ----------------------------
CREATE TABLE IF NOT EXISTS biz_order (
  id BIGINT PRIMARY KEY AUTO_INCREMENT COMMENT '主键ID',
  order_no VARCHAR(50) NOT NULL COMMENT '订单号',
  submit_user_id BIGINT NOT NULL COMMENT '提交人ID',
  submit_user_name VARCHAR(50) NOT NULL COMMENT '提交人姓名',
  order_date DATETIME NOT NULL COMMENT '下单时间',
  product_name VARCHAR(100) NOT NULL COMMENT '产品名称',
  product_code VARCHAR(100) NOT NULL COMMENT '商品编码',
  goods_name VARCHAR(200) NOT NULL COMMENT '商品名称',
  quantity INT NOT NULL COMMENT '数量',
  color VARCHAR(50) NOT NULL COMMENT '颜色',
  country VARCHAR(50) NOT NULL COMMENT '国家',
  erp_warehouse_region VARCHAR(100) NOT NULL COMMENT 'ERP仓库地区',
  supplier_name VARCHAR(100) DEFAULT NULL COMMENT '供应商/工厂',
  order_amount DECIMAL(12,2) DEFAULT NULL COMMENT '订单金额',
  purchase_confirm_status TINYINT NOT NULL DEFAULT 0 COMMENT '采购确认状态:0未确认,1已确认',
  current_status VARCHAR(50) NOT NULL COMMENT '当前订单状态',
  factory_ship_date DATETIME DEFAULT NULL COMMENT '工厂发货日期',
  domestic_shipping_status VARCHAR(50) DEFAULT NULL COMMENT '国内物流签收状态',
  domestic_sea_fee DECIMAL(12,2) DEFAULT NULL COMMENT '国内海运费用',
  domestic_land_fee DECIMAL(12,2) DEFAULT NULL COMMENT '国内陆运费用',
  domestic_fee_unit_price DECIMAL(12,2) DEFAULT NULL COMMENT '国内运费单价',
  domestic_logistics_company VARCHAR(100) DEFAULT NULL COMMENT '国内物流公司',
  erp_shipping_no VARCHAR(100) DEFAULT NULL COMMENT 'ERP船运号',
  erp_departure_time DATETIME DEFAULT NULL COMMENT 'ERP开船时间',
  erp_expected_arrival_time DATETIME DEFAULT NULL COMMENT 'ERP预计到港时间',
  erp_warehouse_arrival_time DATETIME DEFAULT NULL COMMENT 'ERP到仓时间',
  erp_storage_no VARCHAR(100) DEFAULT NULL COMMENT 'ERP入库单号',
  remark VARCHAR(500) DEFAULT NULL COMMENT '备注',
  payment_status VARCHAR(50) DEFAULT NULL COMMENT '付款状态',
  is_cancelled TINYINT NOT NULL DEFAULT 0 COMMENT '是否已取消:0否,1是',
  cancel_reason VARCHAR(255) DEFAULT NULL COMMENT '取消原因',
  created_by BIGINT DEFAULT NULL COMMENT '创建人ID',
  updated_by BIGINT DEFAULT NULL COMMENT '更新人ID',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  UNIQUE KEY uk_order_no (order_no),
  KEY idx_submit_user_id (submit_user_id),
  KEY idx_current_status (current_status),
  KEY idx_country (country),
  KEY idx_erp_warehouse_region (erp_warehouse_region),
  KEY idx_purchase_confirm_status (purchase_confirm_status),
  KEY idx_created_at (created_at),
  CONSTRAINT fk_order_submit_user FOREIGN KEY (submit_user_id) REFERENCES sys_user (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='订单主表';

-- ----------------------------
-- 6. 订单明细表
-- ----------------------------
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

-- ----------------------------
-- 7. 订单快递单号表
-- ----------------------------
CREATE TABLE IF NOT EXISTS biz_order_tracking_no (
  id BIGINT PRIMARY KEY AUTO_INCREMENT COMMENT '主键ID',
  order_id BIGINT NOT NULL COMMENT '订单ID',
  tracking_no VARCHAR(100) NOT NULL COMMENT '快递单号',
  shipping_company VARCHAR(100) DEFAULT NULL COMMENT '快递公司',
  tracking_status VARCHAR(50) DEFAULT NULL COMMENT '单号状态',
  tracking_remark VARCHAR(255) DEFAULT NULL COMMENT '物流备注',
  signed_at DATETIME DEFAULT NULL COMMENT '签收时间',
  is_deleted TINYINT NOT NULL DEFAULT 0 COMMENT '是否删除:0否,1是',
  created_by BIGINT DEFAULT NULL COMMENT '创建人ID',
  updated_by BIGINT DEFAULT NULL COMMENT '更新人ID',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  KEY idx_order_id (order_id),
  KEY idx_tracking_no (tracking_no),
  KEY idx_tracking_status (tracking_status),
  CONSTRAINT fk_tracking_order FOREIGN KEY (order_id) REFERENCES biz_order (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='订单快递单号表';

-- ----------------------------
-- 8. 物流单号操作日志表
-- ----------------------------
CREATE TABLE IF NOT EXISTS biz_order_tracking_log (
  id BIGINT PRIMARY KEY AUTO_INCREMENT COMMENT '主键ID',
  order_id BIGINT NOT NULL COMMENT '订单ID',
  tracking_id BIGINT NOT NULL COMMENT '物流单号ID',
  action_type VARCHAR(50) NOT NULL COMMENT '操作类型:CREATE/MANUAL_UPDATE/API_SYNC',
  old_status VARCHAR(50) DEFAULT NULL COMMENT '旧状态',
  new_status VARCHAR(50) DEFAULT NULL COMMENT '新状态',
  old_remark VARCHAR(255) DEFAULT NULL COMMENT '旧备注',
  new_remark VARCHAR(255) DEFAULT NULL COMMENT '新备注',
  old_signed_at DATETIME DEFAULT NULL COMMENT '旧签收时间',
  new_signed_at DATETIME DEFAULT NULL COMMENT '新签收时间',
  operator_id BIGINT DEFAULT NULL COMMENT '操作人ID',
  operator_name VARCHAR(50) DEFAULT NULL COMMENT '操作人姓名',
  source_payload TEXT DEFAULT NULL COMMENT '来源回包',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  KEY idx_order_id (order_id),
  KEY idx_tracking_id (tracking_id),
  KEY idx_created_at (created_at),
  CONSTRAINT fk_tracking_log_order FOREIGN KEY (order_id) REFERENCES biz_order (id),
  CONSTRAINT fk_tracking_log_tracking FOREIGN KEY (tracking_id) REFERENCES biz_order_tracking_no (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='订单物流单号日志表';

-- ----------------------------
-- 9. 订单状态流转日志表
 -- ----------------------------
CREATE TABLE IF NOT EXISTS biz_order_status_log (
  id BIGINT PRIMARY KEY AUTO_INCREMENT COMMENT '主键ID',
  order_id BIGINT NOT NULL COMMENT '订单ID',
  from_status VARCHAR(50) DEFAULT NULL COMMENT '变更前状态',
  to_status VARCHAR(50) NOT NULL COMMENT '变更后状态',
  trigger_type VARCHAR(50) NOT NULL COMMENT '触发类型:MANUAL/SYSTEM/ERP/LOGISTICS',
  trigger_by BIGINT DEFAULT NULL COMMENT '触发人ID',
  trigger_by_name VARCHAR(50) DEFAULT NULL COMMENT '触发人姓名',
  trigger_remark VARCHAR(255) DEFAULT NULL COMMENT '备注',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  KEY idx_order_id (order_id),
  KEY idx_created_at (created_at),
  CONSTRAINT fk_status_log_order FOREIGN KEY (order_id) REFERENCES biz_order (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='订单状态流转日志表';

-- ----------------------------
-- 10. 订单字段变更日志表
 -- ----------------------------
CREATE TABLE IF NOT EXISTS biz_order_change_log (
  id BIGINT PRIMARY KEY AUTO_INCREMENT COMMENT '主键ID',
  order_id BIGINT NOT NULL COMMENT '订单ID',
  field_name VARCHAR(100) NOT NULL COMMENT '字段名',
  field_label VARCHAR(100) NOT NULL COMMENT '字段说明',
  old_value TEXT DEFAULT NULL COMMENT '旧值',
  new_value TEXT DEFAULT NULL COMMENT '新值',
  changed_by BIGINT DEFAULT NULL COMMENT '修改人ID',
  changed_by_name VARCHAR(50) DEFAULT NULL COMMENT '修改人姓名',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  KEY idx_order_id (order_id),
  KEY idx_created_at (created_at),
  CONSTRAINT fk_change_log_order FOREIGN KEY (order_id) REFERENCES biz_order (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='订单字段变更日志表';

-- ----------------------------
-- 11. ERP同步记录表
-- ----------------------------
CREATE TABLE IF NOT EXISTS biz_erp_sync_record (
  id BIGINT PRIMARY KEY AUTO_INCREMENT COMMENT '主键ID',
  order_id BIGINT NOT NULL COMMENT '订单ID',
  sync_type VARCHAR(50) NOT NULL COMMENT '同步方式:API/SCRIPT/MANUAL',
  field_name VARCHAR(100) NOT NULL COMMENT '字段名',
  field_value TEXT DEFAULT NULL COMMENT '字段值',
  sync_status VARCHAR(50) NOT NULL COMMENT '同步状态:SUCCESS/FAILED/IGNORED',
  source_type VARCHAR(50) NOT NULL COMMENT '来源类型:ERP/MANUAL',
  is_manual_override TINYINT NOT NULL DEFAULT 0 COMMENT '是否人工覆盖:0否,1是',
  error_message VARCHAR(500) DEFAULT NULL COMMENT '错误信息',
  sync_time DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '同步时间',
  operator_id BIGINT DEFAULT NULL COMMENT '操作人ID',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  KEY idx_order_id (order_id),
  KEY idx_sync_status (sync_status),
  KEY idx_sync_time (sync_time),
  CONSTRAINT fk_erp_sync_order FOREIGN KEY (order_id) REFERENCES biz_order (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='ERP同步记录表';

-- ----------------------------
-- 12. 付款记录表
-- ----------------------------
CREATE TABLE IF NOT EXISTS biz_payment_record (
  id BIGINT PRIMARY KEY AUTO_INCREMENT COMMENT '主键ID',
  order_id BIGINT NOT NULL COMMENT '订单ID',
  payment_status VARCHAR(50) NOT NULL COMMENT '付款状态',
  payment_amount DECIMAL(12,2) DEFAULT NULL COMMENT '付款金额',
  payment_time DATETIME DEFAULT NULL COMMENT '付款时间',
  reconcile_status VARCHAR(50) DEFAULT NULL COMMENT '对账状态',
  payment_screenshot_file_id BIGINT DEFAULT NULL COMMENT '付款截图附件ID',
  remark VARCHAR(255) DEFAULT NULL COMMENT '备注',
  created_by BIGINT DEFAULT NULL COMMENT '创建人ID',
  updated_by BIGINT DEFAULT NULL COMMENT '更新人ID',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  KEY idx_order_id (order_id),
  KEY idx_payment_status (payment_status),
  CONSTRAINT fk_payment_order FOREIGN KEY (order_id) REFERENCES biz_order (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='付款记录表';

-- ----------------------------
-- 13. 附件表
-- ----------------------------
CREATE TABLE IF NOT EXISTS biz_file_attachment (
  id BIGINT PRIMARY KEY AUTO_INCREMENT COMMENT '主键ID',
  business_type VARCHAR(50) NOT NULL COMMENT '业务类型:ORDER/PAYMENT',
  business_id BIGINT NOT NULL COMMENT '业务ID',
  file_type VARCHAR(50) NOT NULL COMMENT '文件类型',
  file_name VARCHAR(255) NOT NULL COMMENT '文件名称',
  file_url VARCHAR(500) NOT NULL COMMENT '文件地址',
  file_size BIGINT DEFAULT NULL COMMENT '文件大小',
  content_type VARCHAR(100) DEFAULT NULL COMMENT '内容类型',
  uploaded_by BIGINT DEFAULT NULL COMMENT '上传人ID',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  KEY idx_business (business_type, business_id),
  KEY idx_file_type (file_type)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='附件表';

-- ----------------------------
-- 11. 配置项表
-- ----------------------------
CREATE TABLE IF NOT EXISTS biz_product_catalog (
  id BIGINT PRIMARY KEY AUTO_INCREMENT COMMENT 'Primary key',
  product_name VARCHAR(100) NOT NULL COMMENT 'Product line name',
  product_code VARCHAR(100) NOT NULL COMMENT 'Product code',
  goods_name VARCHAR(200) NOT NULL COMMENT 'Goods name',
  color VARCHAR(50) NOT NULL COMMENT 'Color',
  image_url VARCHAR(500) DEFAULT NULL COMMENT 'Product image URL',
  sort_no INT NOT NULL DEFAULT 0 COMMENT 'Sort number',
  status TINYINT NOT NULL DEFAULT 1 COMMENT 'Status',
  remark VARCHAR(255) DEFAULT NULL COMMENT 'Remark',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT 'Created time',
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT 'Updated time',
  UNIQUE KEY uk_product_catalog (product_name, product_code, goods_name, color),
  KEY idx_product_name (product_name),
  KEY idx_product_code (product_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='Product catalog';

-- ----------------------------
-- 11. config options
-- ----------------------------
CREATE TABLE IF NOT EXISTS biz_config_option (
  id BIGINT PRIMARY KEY AUTO_INCREMENT COMMENT '主键ID',
  config_type VARCHAR(50) NOT NULL COMMENT '配置类型',
  config_key VARCHAR(100) NOT NULL COMMENT '配置编码',
  config_value VARCHAR(255) NOT NULL COMMENT '配置值',
  sort_no INT NOT NULL DEFAULT 0 COMMENT '排序号',
  status TINYINT NOT NULL DEFAULT 1 COMMENT '状态:1启用,0停用',
  remark VARCHAR(255) DEFAULT NULL COMMENT '备注',
  created_by BIGINT DEFAULT NULL COMMENT '创建人ID',
  updated_by BIGINT DEFAULT NULL COMMENT '更新人ID',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  KEY idx_config_type (config_type),
  KEY idx_status (status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='配置项表';

-- ----------------------------
-- 12. 通知记录表
-- ----------------------------
CREATE TABLE IF NOT EXISTS biz_notify_record (
  id BIGINT PRIMARY KEY AUTO_INCREMENT COMMENT '主键ID',
  order_id BIGINT DEFAULT NULL COMMENT '订单ID',
  notify_type VARCHAR(50) NOT NULL COMMENT '通知类型',
  receiver_user_id BIGINT DEFAULT NULL COMMENT '接收人ID',
  receiver_role VARCHAR(50) DEFAULT NULL COMMENT '接收角色',
  notify_channel VARCHAR(50) NOT NULL COMMENT '通知渠道:INTERNAL/EMAIL',
  notify_title VARCHAR(255) NOT NULL COMMENT '通知标题',
  notify_content TEXT DEFAULT NULL COMMENT '通知内容',
  send_status VARCHAR(50) NOT NULL COMMENT '发送状态',
  is_read TINYINT NOT NULL DEFAULT 0 COMMENT '是否已读:0未读,1已读',
  read_at DATETIME DEFAULT NULL COMMENT '读取时间',
  error_message VARCHAR(500) DEFAULT NULL COMMENT '错误信息',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  KEY idx_order_id (order_id),
  KEY idx_receiver_user_id (receiver_user_id),
  KEY idx_send_status (send_status),
  CONSTRAINT fk_notify_order FOREIGN KEY (order_id) REFERENCES biz_order (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='通知记录表';

-- ----------------------------
-- 初始化角色数据
-- ----------------------------
-- ----------------------------
-- 13. System API config
-- ----------------------------
CREATE TABLE IF NOT EXISTS sys_api_config (
  id BIGINT PRIMARY KEY AUTO_INCREMENT COMMENT 'Primary key',
  config_type VARCHAR(50) NOT NULL COMMENT 'Config type',
  provider_code VARCHAR(50) NOT NULL COMMENT 'Provider code',
  provider_name VARCHAR(100) NOT NULL COMMENT 'Provider name',
  api_base_url VARCHAR(255) DEFAULT NULL COMMENT 'API base URL',
  api_key VARCHAR(255) DEFAULT NULL COMMENT 'API key',
  api_secret VARCHAR(255) DEFAULT NULL COMMENT 'API secret',
  polling_interval_minutes INT NOT NULL DEFAULT 30 COMMENT 'Polling interval in minutes',
  status TINYINT NOT NULL DEFAULT 1 COMMENT 'Status: 1 enabled, 0 disabled',
  remark VARCHAR(255) DEFAULT NULL COMMENT 'Remark',
  created_by BIGINT DEFAULT NULL COMMENT 'Created by user ID',
  updated_by BIGINT DEFAULT NULL COMMENT 'Updated by user ID',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT 'Created time',
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT 'Updated time',
  KEY idx_api_config_type_code (config_type, provider_code),
  KEY idx_api_config_type (config_type),
  KEY idx_api_config_status (status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='System API config';

INSERT INTO sys_role (role_code, role_name, status)
VALUES
  ('user', '用户', 1),
  ('purchaser', '采购', 1),
  ('admin', '管理员', 1)
ON DUPLICATE KEY UPDATE
  role_name = VALUES(role_name),
  status = VALUES(status);

-- ----------------------------
-- 初始化配置示例
-- ----------------------------
INSERT INTO biz_config_option (config_type, config_key, config_value, sort_no, status, remark)
VALUES
  ('warehouse_region', 'malaysia_bigseller_cross', '马来-bigseller-跨境', 1, 1, 'ERP仓库地区示例'),
  ('warehouse_region', 'malaysia_bigseller_local', '马来-bigseller-本土', 2, 1, 'ERP仓库地区示例'),
  ('shipping_company', 'default_logistics', '默认物流公司', 1, 1, '物流公司示例'),
  ('product_line', 'default_product', '默认产品线', 1, 1, '产品线示例')
ON DUPLICATE KEY UPDATE
  config_value = VALUES(config_value),
  sort_no = VALUES(sort_no),
  status = VALUES(status),
  remark = VALUES(remark);

-- ----------------------------
-- Inventory stock
-- ----------------------------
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

-- ----------------------------
-- Inventory transactions
-- ----------------------------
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

ALTER TABLE biz_config_option
ADD COLUMN IF NOT EXISTS country_value VARCHAR(50) DEFAULT NULL COMMENT '所属国家' AFTER config_value;

SET FOREIGN_KEY_CHECKS = 1;
