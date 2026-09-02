-- 鐗╂祦绠＄悊绯荤粺鍒濆鍖栧缓琛ㄨ剼鏈?-- 鎶€鏈爤鍋囪锛歁ySQL 8.x / utf8mb4

CREATE DATABASE IF NOT EXISTS logistics_system
  DEFAULT CHARACTER SET utf8mb4
  DEFAULT COLLATE utf8mb4_general_ci;

USE logistics_system;

SET NAMES utf8mb4;
SET FOREIGN_KEY_CHECKS = 0;

-- ----------------------------
-- 1. 瑙掕壊琛?-- ----------------------------
CREATE TABLE IF NOT EXISTS sys_role (
  id BIGINT PRIMARY KEY AUTO_INCREMENT COMMENT '涓婚敭ID',
  role_code VARCHAR(50) NOT NULL COMMENT '瑙掕壊缂栫爜',
  role_name VARCHAR(50) NOT NULL COMMENT '瑙掕壊鍚嶇О',
  status TINYINT NOT NULL DEFAULT 1 COMMENT '鐘舵€?1鍚敤,0鍋滅敤',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '鍒涘缓鏃堕棿',
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '鏇存柊鏃堕棿',
  UNIQUE KEY uk_role_code (role_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='瑙掕壊琛?;

-- ----------------------------
-- 2. 鐢ㄦ埛琛?-- ----------------------------
CREATE TABLE IF NOT EXISTS sys_user (
  id BIGINT PRIMARY KEY AUTO_INCREMENT COMMENT '涓婚敭ID',
  username VARCHAR(50) NOT NULL COMMENT '鐧诲綍璐﹀彿',
  password_hash VARCHAR(255) NOT NULL COMMENT '瀵嗙爜鍝堝笇',
  real_name VARCHAR(50) NOT NULL COMMENT '鐪熷疄濮撳悕',
  email VARCHAR(100) DEFAULT NULL COMMENT '閭',
  phone VARCHAR(30) DEFAULT NULL COMMENT '鎵嬫満鍙?,
  status TINYINT NOT NULL DEFAULT 1 COMMENT '鐘舵€?1鍚敤,0鍋滅敤',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '鍒涘缓鏃堕棿',
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '鏇存柊鏃堕棿',
  UNIQUE KEY uk_username (username)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='鐢ㄦ埛琛?;

-- ----------------------------
-- 3. 鐢ㄦ埛瑙掕壊鍏宠仈琛?-- ----------------------------
CREATE TABLE IF NOT EXISTS sys_user_role (
  id BIGINT PRIMARY KEY AUTO_INCREMENT COMMENT '涓婚敭ID',
  user_id BIGINT NOT NULL COMMENT '鐢ㄦ埛ID',
  role_id BIGINT NOT NULL COMMENT '瑙掕壊ID',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '鍒涘缓鏃堕棿',
  UNIQUE KEY uk_user_role (user_id, role_id),
  KEY idx_role_id (role_id),
  CONSTRAINT fk_user_role_user FOREIGN KEY (user_id) REFERENCES sys_user (id),
  CONSTRAINT fk_user_role_role FOREIGN KEY (role_id) REFERENCES sys_role (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='鐢ㄦ埛瑙掕壊鍏宠仈琛?;

-- ----------------------------
-- 4. 蹇€掑叕鍙歌祫鏂欒〃
-- ----------------------------
CREATE TABLE IF NOT EXISTS biz_shipping_company (
  id BIGINT PRIMARY KEY AUTO_INCREMENT COMMENT '涓婚敭ID',
  company_name VARCHAR(100) NOT NULL COMMENT '鍏徃鍚嶇О',
  company_code VARCHAR(100) NOT NULL COMMENT '鍏徃缂栫爜',
  company_type VARCHAR(100) NOT NULL COMMENT '鍏徃绫诲瀷',
  status TINYINT NOT NULL DEFAULT 1 COMMENT '鐘舵€?1鍚敤,0鍋滅敤',
  created_by BIGINT DEFAULT NULL COMMENT '鍒涘缓浜篒D',
  updated_by BIGINT DEFAULT NULL COMMENT '鏇存柊浜篒D',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '鍒涘缓鏃堕棿',
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '鏇存柊鏃堕棿',
  UNIQUE KEY uk_company_code (company_code),
  KEY idx_company_name (company_name),
  KEY idx_company_type (company_type),
  KEY idx_status (status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='蹇€掑叕鍙歌祫鏂欒〃';

-- ----------------------------
-- 5. 璁㈠崟涓昏〃
-- ----------------------------
CREATE TABLE IF NOT EXISTS biz_order (
  id BIGINT PRIMARY KEY AUTO_INCREMENT COMMENT '涓婚敭ID',
  order_no VARCHAR(50) NOT NULL COMMENT '璁㈠崟鍙?,
  submit_user_id BIGINT NOT NULL COMMENT '鎻愪氦浜篒D',
  submit_user_name VARCHAR(50) NOT NULL COMMENT '鎻愪氦浜哄鍚?,
  order_date DATETIME NOT NULL COMMENT '涓嬪崟鏃堕棿',
  product_name VARCHAR(100) NOT NULL COMMENT '浜у搧鍚嶇О',
  product_code VARCHAR(100) NOT NULL COMMENT '鍟嗗搧缂栫爜',
  goods_name VARCHAR(200) NOT NULL COMMENT '鍟嗗搧鍚嶇О',
  quantity INT NOT NULL COMMENT '鏁伴噺',
  original_quantity INT DEFAULT NULL,
  quantity_change_reason VARCHAR(500) DEFAULT NULL,
  quantity_changed_by BIGINT DEFAULT NULL,
  quantity_changed_by_name VARCHAR(50) DEFAULT NULL,
  quantity_changed_at DATETIME DEFAULT NULL,
  color VARCHAR(50) NOT NULL COMMENT '棰滆壊',
  country VARCHAR(50) NOT NULL COMMENT '鍥藉',
  erp_warehouse_region VARCHAR(100) NOT NULL COMMENT 'ERP浠撳簱鍦板尯',
  erp_warehouse_address VARCHAR(120) DEFAULT NULL COMMENT 'ERP浠撳簱鍦板潃',
  supplier_name VARCHAR(100) DEFAULT NULL COMMENT '渚涘簲鍟?宸ュ巶',
  requested_factory_preorder_id BIGINT DEFAULT NULL,
  factory_preorder_id BIGINT DEFAULT NULL,
  purchase_source VARCHAR(30) DEFAULT NULL,
  order_amount DECIMAL(12,2) DEFAULT NULL COMMENT '璁㈠崟閲戦',
  first_leg_fee_amount DECIMAL(12,2) DEFAULT NULL COMMENT '澶村眰璐圭敤閲戦',
  purchase_confirm_status TINYINT NOT NULL DEFAULT 0 COMMENT '閲囪喘纭鐘舵€?0鏈‘璁?1宸茬‘璁?,
  current_status VARCHAR(50) NOT NULL COMMENT '褰撳墠璁㈠崟鐘舵€?,
  factory_ship_date DATETIME DEFAULT NULL COMMENT '宸ュ巶鍙戣揣鏃ユ湡',
  domestic_shipping_status VARCHAR(50) DEFAULT NULL COMMENT '鍥藉唴鐗╂祦绛炬敹鐘舵€?,
  domestic_sea_fee DECIMAL(12,2) DEFAULT NULL COMMENT '鍥藉唴娴疯繍璐圭敤',
  domestic_land_fee DECIMAL(12,2) DEFAULT NULL COMMENT '鍥藉唴闄嗚繍璐圭敤',
  domestic_fee_unit_price DECIMAL(12,2) DEFAULT NULL COMMENT '鍥藉唴杩愯垂鍗曚环',
  domestic_logistics_company VARCHAR(100) DEFAULT NULL COMMENT '鍥藉唴鐗╂祦鍏徃',
  erp_shipping_no VARCHAR(100) DEFAULT NULL COMMENT 'ERP鑸硅繍鍙?,
  erp_departure_time DATETIME DEFAULT NULL COMMENT 'ERP寮€鑸规椂闂?,
  erp_expected_arrival_time DATETIME DEFAULT NULL COMMENT 'ERP棰勮鍒版腐鏃堕棿',
  erp_warehouse_arrival_time DATETIME DEFAULT NULL COMMENT 'ERP鍒颁粨鏃堕棿',
  erp_storage_no VARCHAR(100) DEFAULT NULL COMMENT 'ERP鍏ュ簱鍗曞彿',
  remark VARCHAR(500) DEFAULT NULL COMMENT '澶囨敞',
  payment_status VARCHAR(50) DEFAULT NULL COMMENT '浠樻鐘舵€?,
  is_cancelled TINYINT NOT NULL DEFAULT 0 COMMENT '鏄惁宸插彇娑?0鍚?1鏄?,
  cancel_reason VARCHAR(255) DEFAULT NULL COMMENT '鍙栨秷鍘熷洜',
  created_by BIGINT DEFAULT NULL COMMENT '鍒涘缓浜篒D',
  updated_by BIGINT DEFAULT NULL COMMENT '鏇存柊浜篒D',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '鍒涘缓鏃堕棿',
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '鏇存柊鏃堕棿',
  UNIQUE KEY uk_order_no (order_no),
  KEY idx_submit_user_id (submit_user_id),
  KEY idx_current_status (current_status),
  KEY idx_country (country),
  KEY idx_erp_warehouse_region (erp_warehouse_region),
  KEY idx_order_requested_factory_preorder (requested_factory_preorder_id),
  KEY idx_order_factory_preorder (factory_preorder_id),
  KEY idx_order_purchase_source (purchase_source),
  KEY idx_purchase_confirm_status (purchase_confirm_status),
  KEY idx_created_at (created_at),
  CONSTRAINT fk_order_submit_user FOREIGN KEY (submit_user_id) REFERENCES sys_user (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='璁㈠崟涓昏〃';

-- ----------------------------
-- 6. 璁㈠崟鏄庣粏琛?-- ----------------------------
CREATE TABLE IF NOT EXISTS biz_order_item (
  id BIGINT PRIMARY KEY AUTO_INCREMENT COMMENT '涓婚敭ID',
  order_id BIGINT NOT NULL COMMENT '璁㈠崟ID',
  product_name VARCHAR(100) NOT NULL COMMENT '浜у搧鍚嶇О',
  product_code VARCHAR(100) NOT NULL COMMENT '鍟嗗搧缂栫爜',
  goods_name VARCHAR(200) NOT NULL COMMENT '鍟嗗搧鍚嶇О',
  quantity INT NOT NULL COMMENT '鏁伴噺',
  overseas_warehouse_received_qty INT DEFAULT NULL COMMENT '海外仓实际入仓数量',
  warehouse_receipt_previous_qty INT DEFAULT NULL COMMENT '海外仓入仓确认前数量',
  color VARCHAR(50) NOT NULL COMMENT '棰滆壊',
  order_amount DECIMAL(12,2) DEFAULT NULL COMMENT '鍟嗗搧璁㈠崟閲戦',
  remark VARCHAR(500) DEFAULT NULL COMMENT '鍟嗗搧澶囨敞',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '鍒涘缓鏃堕棿',
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '鏇存柊鏃堕棿',
  KEY idx_order_id (order_id),
  KEY idx_product_code (product_code),
  KEY idx_color (color),
  CONSTRAINT fk_order_item_order FOREIGN KEY (order_id) REFERENCES biz_order (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='璁㈠崟鍟嗗搧鏄庣粏琛?;

-- ----------------------------
-- 7. 璁㈠崟蹇€掑崟鍙疯〃
-- ----------------------------
CREATE TABLE IF NOT EXISTS biz_order_tracking_no (
  id BIGINT PRIMARY KEY AUTO_INCREMENT COMMENT '涓婚敭ID',
  order_id BIGINT NOT NULL COMMENT '璁㈠崟ID',
  tracking_no VARCHAR(100) NOT NULL COMMENT '蹇€掑崟鍙?,
  shipping_company VARCHAR(100) DEFAULT NULL COMMENT '蹇€掑叕鍙?,
  tracking_status VARCHAR(50) DEFAULT NULL COMMENT '鍗曞彿鐘舵€?,
  tracking_remark VARCHAR(255) DEFAULT NULL COMMENT '鐗╂祦澶囨敞',
  signed_at DATETIME DEFAULT NULL COMMENT '绛炬敹鏃堕棿',
  is_deleted TINYINT NOT NULL DEFAULT 0 COMMENT '鏄惁鍒犻櫎:0鍚?1鏄?,
  created_by BIGINT DEFAULT NULL COMMENT '鍒涘缓浜篒D',
  updated_by BIGINT DEFAULT NULL COMMENT '鏇存柊浜篒D',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '鍒涘缓鏃堕棿',
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '鏇存柊鏃堕棿',
  KEY idx_order_id (order_id),
  KEY idx_tracking_no (tracking_no),
  KEY idx_tracking_status (tracking_status),
  CONSTRAINT fk_tracking_order FOREIGN KEY (order_id) REFERENCES biz_order (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='璁㈠崟蹇€掑崟鍙疯〃';

-- ----------------------------
-- 8. 鐗╂祦鍗曞彿鎿嶄綔鏃ュ織琛?-- ----------------------------
CREATE TABLE IF NOT EXISTS biz_order_tracking_log (
  id BIGINT PRIMARY KEY AUTO_INCREMENT COMMENT '涓婚敭ID',
  order_id BIGINT NOT NULL COMMENT '璁㈠崟ID',
  tracking_id BIGINT NOT NULL COMMENT '鐗╂祦鍗曞彿ID',
  action_type VARCHAR(50) NOT NULL COMMENT '鎿嶄綔绫诲瀷:CREATE/MANUAL_UPDATE/API_SYNC',
  old_status VARCHAR(50) DEFAULT NULL COMMENT '鏃х姸鎬?,
  new_status VARCHAR(50) DEFAULT NULL COMMENT '鏂扮姸鎬?,
  old_remark VARCHAR(255) DEFAULT NULL COMMENT '鏃у娉?,
  new_remark VARCHAR(255) DEFAULT NULL COMMENT '鏂板娉?,
  old_signed_at DATETIME DEFAULT NULL COMMENT '鏃х鏀舵椂闂?,
  new_signed_at DATETIME DEFAULT NULL COMMENT '鏂扮鏀舵椂闂?,
  operator_id BIGINT DEFAULT NULL COMMENT '鎿嶄綔浜篒D',
  operator_name VARCHAR(50) DEFAULT NULL COMMENT '鎿嶄綔浜哄鍚?,
  source_payload TEXT DEFAULT NULL COMMENT '鏉ユ簮鍥炲寘',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '鍒涘缓鏃堕棿',
  KEY idx_order_id (order_id),
  KEY idx_tracking_id (tracking_id),
  KEY idx_created_at (created_at),
  CONSTRAINT fk_tracking_log_order FOREIGN KEY (order_id) REFERENCES biz_order (id),
  CONSTRAINT fk_tracking_log_tracking FOREIGN KEY (tracking_id) REFERENCES biz_order_tracking_no (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='璁㈠崟鐗╂祦鍗曞彿鏃ュ織琛?;

-- ----------------------------
-- 9. 璁㈠崟鐘舵€佹祦杞棩蹇楄〃
 -- ----------------------------
CREATE TABLE IF NOT EXISTS biz_order_status_log (
  id BIGINT PRIMARY KEY AUTO_INCREMENT COMMENT '涓婚敭ID',
  order_id BIGINT NOT NULL COMMENT '璁㈠崟ID',
  from_status VARCHAR(50) DEFAULT NULL COMMENT '鍙樻洿鍓嶇姸鎬?,
  to_status VARCHAR(50) NOT NULL COMMENT '鍙樻洿鍚庣姸鎬?,
  trigger_type VARCHAR(50) NOT NULL COMMENT '瑙﹀彂绫诲瀷:MANUAL/SYSTEM/ERP/LOGISTICS',
  trigger_by BIGINT DEFAULT NULL COMMENT '瑙﹀彂浜篒D',
  trigger_by_name VARCHAR(50) DEFAULT NULL COMMENT '瑙﹀彂浜哄鍚?,
  trigger_remark VARCHAR(255) DEFAULT NULL COMMENT '澶囨敞',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '鍒涘缓鏃堕棿',
  KEY idx_order_id (order_id),
  KEY idx_created_at (created_at),
  CONSTRAINT fk_status_log_order FOREIGN KEY (order_id) REFERENCES biz_order (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='璁㈠崟鐘舵€佹祦杞棩蹇楄〃';

-- ----------------------------
-- 10. 璁㈠崟瀛楁鍙樻洿鏃ュ織琛? -- ----------------------------
CREATE TABLE IF NOT EXISTS biz_order_change_log (
  id BIGINT PRIMARY KEY AUTO_INCREMENT COMMENT '涓婚敭ID',
  order_id BIGINT NOT NULL COMMENT '璁㈠崟ID',
  field_name VARCHAR(100) NOT NULL COMMENT '瀛楁鍚?,
  field_label VARCHAR(100) NOT NULL COMMENT '瀛楁璇存槑',
  old_value TEXT DEFAULT NULL COMMENT '鏃у€?,
  new_value TEXT DEFAULT NULL COMMENT '鏂板€?,
  changed_by BIGINT DEFAULT NULL COMMENT '淇敼浜篒D',
  changed_by_name VARCHAR(50) DEFAULT NULL COMMENT '淇敼浜哄鍚?,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '鍒涘缓鏃堕棿',
  KEY idx_order_id (order_id),
  KEY idx_created_at (created_at),
  CONSTRAINT fk_change_log_order FOREIGN KEY (order_id) REFERENCES biz_order (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='璁㈠崟瀛楁鍙樻洿鏃ュ織琛?;

-- ----------------------------
-- 11. ERP鍚屾璁板綍琛?-- ----------------------------
CREATE TABLE IF NOT EXISTS biz_erp_sync_record (
  id BIGINT PRIMARY KEY AUTO_INCREMENT COMMENT '涓婚敭ID',
  order_id BIGINT NOT NULL COMMENT '璁㈠崟ID',
  sync_type VARCHAR(50) NOT NULL COMMENT '鍚屾鏂瑰紡:API/SCRIPT/MANUAL',
  field_name VARCHAR(100) NOT NULL COMMENT '瀛楁鍚?,
  field_value TEXT DEFAULT NULL COMMENT '瀛楁鍊?,
  sync_status VARCHAR(50) NOT NULL COMMENT '鍚屾鐘舵€?SUCCESS/FAILED/IGNORED',
  source_type VARCHAR(50) NOT NULL COMMENT '鏉ユ簮绫诲瀷:ERP/MANUAL',
  is_manual_override TINYINT NOT NULL DEFAULT 0 COMMENT '鏄惁浜哄伐瑕嗙洊:0鍚?1鏄?,
  error_message VARCHAR(500) DEFAULT NULL COMMENT '閿欒淇℃伅',
  sync_time DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '鍚屾鏃堕棿',
  operator_id BIGINT DEFAULT NULL COMMENT '鎿嶄綔浜篒D',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '鍒涘缓鏃堕棿',
  KEY idx_order_id (order_id),
  KEY idx_sync_status (sync_status),
  KEY idx_sync_time (sync_time),
  CONSTRAINT fk_erp_sync_order FOREIGN KEY (order_id) REFERENCES biz_order (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='ERP鍚屾璁板綍琛?;

-- ----------------------------
-- 12. 浠樻璁板綍琛?-- ----------------------------
CREATE TABLE IF NOT EXISTS biz_payment_record (
  id BIGINT PRIMARY KEY AUTO_INCREMENT COMMENT '涓婚敭ID',
  order_id BIGINT NOT NULL COMMENT '璁㈠崟ID',
  payment_status VARCHAR(50) NOT NULL COMMENT '浠樻鐘舵€?,
  payment_amount DECIMAL(12,2) DEFAULT NULL COMMENT '浠樻閲戦',
  payment_time DATETIME DEFAULT NULL COMMENT '浠樻鏃堕棿',
  reconcile_status VARCHAR(50) DEFAULT NULL COMMENT '瀵硅处鐘舵€?,
  payment_screenshot_file_id BIGINT DEFAULT NULL COMMENT '浠樻鎴浘闄勪欢ID',
  remark VARCHAR(255) DEFAULT NULL COMMENT '澶囨敞',
  created_by BIGINT DEFAULT NULL COMMENT '鍒涘缓浜篒D',
  updated_by BIGINT DEFAULT NULL COMMENT '鏇存柊浜篒D',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '鍒涘缓鏃堕棿',
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '鏇存柊鏃堕棿',
  KEY idx_order_id (order_id),
  KEY idx_payment_status (payment_status),
  CONSTRAINT fk_payment_order FOREIGN KEY (order_id) REFERENCES biz_order (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='浠樻璁板綍琛?;

-- ----------------------------
-- 13. 闄勪欢琛?-- ----------------------------
CREATE TABLE IF NOT EXISTS biz_file_attachment (
  id BIGINT PRIMARY KEY AUTO_INCREMENT COMMENT '涓婚敭ID',
  business_type VARCHAR(50) NOT NULL COMMENT '涓氬姟绫诲瀷:ORDER/PAYMENT',
  business_id BIGINT NOT NULL COMMENT '涓氬姟ID',
  file_type VARCHAR(50) NOT NULL COMMENT '鏂囦欢绫诲瀷',
  file_name VARCHAR(255) NOT NULL COMMENT '鏂囦欢鍚嶇О',
  file_url VARCHAR(500) NOT NULL COMMENT '鏂囦欢鍦板潃',
  file_size BIGINT DEFAULT NULL COMMENT '鏂囦欢澶у皬',
  content_type VARCHAR(100) DEFAULT NULL COMMENT '鍐呭绫诲瀷',
  uploaded_by BIGINT DEFAULT NULL COMMENT '涓婁紶浜篒D',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '鍒涘缓鏃堕棿',
  KEY idx_business (business_type, business_id),
  KEY idx_file_type (file_type)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='闄勪欢琛?;

-- ----------------------------
-- 11. 閰嶇疆椤硅〃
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
  id BIGINT PRIMARY KEY AUTO_INCREMENT COMMENT '涓婚敭ID',
  config_type VARCHAR(50) NOT NULL COMMENT '閰嶇疆绫诲瀷',
  config_key VARCHAR(100) NOT NULL COMMENT '閰嶇疆缂栫爜',
  config_value VARCHAR(255) NOT NULL COMMENT '閰嶇疆鍊?,
  warehouse_address VARCHAR(1000) DEFAULT NULL COMMENT '浠撳簱鍦板潃锛屽涓崲琛屽垎闅?,
  sort_no INT NOT NULL DEFAULT 0 COMMENT '鎺掑簭鍙?,
  status TINYINT NOT NULL DEFAULT 1 COMMENT '鐘舵€?1鍚敤,0鍋滅敤',
  remark VARCHAR(255) DEFAULT NULL COMMENT '澶囨敞',
  created_by BIGINT DEFAULT NULL COMMENT '鍒涘缓浜篒D',
  updated_by BIGINT DEFAULT NULL COMMENT '鏇存柊浜篒D',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '鍒涘缓鏃堕棿',
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '鏇存柊鏃堕棿',
  KEY idx_config_type (config_type),
  KEY idx_status (status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='閰嶇疆椤硅〃';

-- ----------------------------
-- 12. 閫氱煡璁板綍琛?-- ----------------------------
CREATE TABLE IF NOT EXISTS biz_notify_record (
  id BIGINT PRIMARY KEY AUTO_INCREMENT COMMENT '涓婚敭ID',
  order_id BIGINT DEFAULT NULL COMMENT '璁㈠崟ID',
  notify_type VARCHAR(50) NOT NULL COMMENT '閫氱煡绫诲瀷',
  receiver_user_id BIGINT DEFAULT NULL COMMENT '鎺ユ敹浜篒D',
  receiver_role VARCHAR(50) DEFAULT NULL COMMENT '鎺ユ敹瑙掕壊',
  notify_channel VARCHAR(50) NOT NULL COMMENT '閫氱煡娓犻亾:INTERNAL/EMAIL',
  popup_required TINYINT NOT NULL DEFAULT 0 COMMENT 'popup required:0 no,1 yes',
  sender_user_id BIGINT DEFAULT NULL COMMENT 'sender user id',
  sender_name VARCHAR(50) DEFAULT NULL COMMENT 'sender name',
  notify_title VARCHAR(255) NOT NULL COMMENT '閫氱煡鏍囬',
  notify_content TEXT DEFAULT NULL COMMENT '閫氱煡鍐呭',
  send_status VARCHAR(50) NOT NULL COMMENT '鍙戦€佺姸鎬?,
  is_read TINYINT NOT NULL DEFAULT 0 COMMENT '鏄惁宸茶:0鏈,1宸茶',
  read_at DATETIME DEFAULT NULL COMMENT '璇诲彇鏃堕棿',
  error_message VARCHAR(500) DEFAULT NULL COMMENT '閿欒淇℃伅',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '鍒涘缓鏃堕棿',
  KEY idx_order_id (order_id),
  KEY idx_receiver_user_id (receiver_user_id),
  KEY idx_receiver_popup_read (receiver_user_id, popup_required, is_read),
  KEY idx_send_status (send_status),
  CONSTRAINT fk_notify_order FOREIGN KEY (order_id) REFERENCES biz_order (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='閫氱煡璁板綍琛?;

-- ----------------------------
-- 鍒濆鍖栬鑹叉暟鎹?-- ----------------------------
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
  ('user', '鐢ㄦ埛', 1),
  ('purchaser', '閲囪喘', 1),
  ('admin', '绠＄悊鍛?, 1)
ON DUPLICATE KEY UPDATE
  role_name = VALUES(role_name),
  status = VALUES(status);

-- ----------------------------
-- 鍒濆鍖栭厤缃ず渚?-- ----------------------------
INSERT INTO biz_config_option (config_type, config_key, config_value, sort_no, status, remark)
VALUES
  ('warehouse_region', 'malaysia_bigseller_cross', '椹潵-bigseller-璺ㄥ', 1, 1, 'ERP浠撳簱鍦板尯绀轰緥'),
  ('warehouse_region', 'malaysia_bigseller_local', '椹潵-bigseller-鏈湡', 2, 1, 'ERP浠撳簱鍦板尯绀轰緥'),
  ('shipping_company', 'default_logistics', '榛樿鐗╂祦鍏徃', 1, 1, '鐗╂祦鍏徃绀轰緥'),
  ('product_line', 'default_product', '榛樿浜у搧绾?, 1, 1, '浜у搧绾跨ず渚?)
ON DUPLICATE KEY UPDATE
  config_value = VALUES(config_value),
  sort_no = VALUES(sort_no),
  status = VALUES(status),
  remark = VALUES(remark);

-- ----------------------------
-- Inventory stock
-- ----------------------------
CREATE TABLE IF NOT EXISTS biz_inventory_stock (
  id BIGINT PRIMARY KEY AUTO_INCREMENT COMMENT '涓婚敭ID',
  product_code VARCHAR(100) NOT NULL COMMENT 'SKU缂栫爜',
  color VARCHAR(50) NOT NULL COMMENT '棰滆壊',
  country VARCHAR(50) NOT NULL COMMENT '鍥藉',
  warehouse_region VARCHAR(100) NOT NULL COMMENT 'ERP浠撳簱鍦板尯',
  external_warehouse_name VARCHAR(120) NOT NULL DEFAULT '' COMMENT '澶栭儴浠撳尯',
  current_qty INT NOT NULL DEFAULT 0 COMMENT '褰撳墠搴撳瓨',
  remark VARCHAR(255) DEFAULT NULL COMMENT '澶囨敞',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '鍒涘缓鏃堕棿',
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '鏇存柊鏃堕棿',
  UNIQUE KEY uk_inventory_stock_sku_warehouse (product_code, color, country, warehouse_region, external_warehouse_name),
  KEY idx_inventory_stock_country (country),
  KEY idx_inventory_stock_warehouse_region (warehouse_region),
  KEY idx_inventory_stock_external_warehouse_name (external_warehouse_name),
  KEY idx_inventory_stock_product_code (product_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='搴撳瓨涓昏〃';

-- ----------------------------
-- Inventory transactions
-- ----------------------------
CREATE TABLE IF NOT EXISTS biz_inventory_txn (
  id BIGINT PRIMARY KEY AUTO_INCREMENT COMMENT '涓婚敭ID',
  stock_id BIGINT NOT NULL COMMENT '搴撳瓨璁板綍ID',
  country VARCHAR(50) NOT NULL COMMENT '鍥藉',
  warehouse_region VARCHAR(100) NOT NULL COMMENT 'ERP浠撳簱鍦板尯',
  external_warehouse_name VARCHAR(120) NOT NULL DEFAULT '' COMMENT '澶栭儴浠撳尯',
  product_code VARCHAR(100) NOT NULL COMMENT 'SKU缂栫爜',
  color VARCHAR(50) NOT NULL COMMENT '棰滆壊',
  change_type VARCHAR(20) NOT NULL COMMENT '鍙樺姩绫诲瀷',
  change_qty INT NOT NULL COMMENT '鍙樺姩鏁伴噺锛屽叆搴撲负姝ｏ紝鍑哄簱涓鸿礋',
  before_qty INT NOT NULL COMMENT '鍙樺姩鍓嶅簱瀛?,
  after_qty INT NOT NULL COMMENT '鍙樺姩鍚庡簱瀛?,
  biz_remark VARCHAR(255) DEFAULT NULL COMMENT '涓氬姟澶囨敞',
  operator_id BIGINT DEFAULT NULL COMMENT '鎿嶄綔浜篒D',
  operator_name VARCHAR(50) DEFAULT NULL COMMENT '鎿嶄綔浜哄鍚?,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '鍒涘缓鏃堕棿',
  KEY idx_inventory_txn_stock_id (stock_id),
  KEY idx_inventory_txn_warehouse_region (warehouse_region),
  KEY idx_inventory_txn_created_at (created_at),
  CONSTRAINT fk_inventory_txn_stock FOREIGN KEY (stock_id) REFERENCES biz_inventory_stock (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='搴撳瓨娴佹按琛?;

ALTER TABLE biz_config_option
ADD COLUMN IF NOT EXISTS country_value VARCHAR(50) DEFAULT NULL COMMENT 'country value' AFTER config_value;

ALTER TABLE biz_config_option
ADD COLUMN IF NOT EXISTS warehouse_address VARCHAR(1000) DEFAULT NULL COMMENT 'warehouse addresses' AFTER country_value;

-- Factory preorder and staged shipment flow
CREATE TABLE IF NOT EXISTS biz_factory_preorder (
  id BIGINT PRIMARY KEY AUTO_INCREMENT,
  preorder_no VARCHAR(50) NOT NULL,
  supplier_name VARCHAR(100) NOT NULL,
  country VARCHAR(50) DEFAULT NULL,
  preorder_date DATE NOT NULL,
  expected_completion_date DATE DEFAULT NULL,
  currency VARCHAR(10) NOT NULL DEFAULT 'CNY',
  total_amount DECIMAL(14,2) DEFAULT NULL,
  status VARCHAR(30) NOT NULL DEFAULT 'ACTIVE',
  auto_paid TINYINT NOT NULL DEFAULT 0 COMMENT 'all child orders shipped and paid',
  auto_paid_at DATETIME DEFAULT NULL,
  remark VARCHAR(500) DEFAULT NULL,
  created_by BIGINT DEFAULT NULL,
  created_by_name VARCHAR(50) DEFAULT NULL,
  updated_by BIGINT DEFAULT NULL,
  updated_by_name VARCHAR(50) DEFAULT NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  UNIQUE KEY uk_factory_preorder_no (preorder_no),
  KEY idx_factory_preorder_supplier (supplier_name),
  KEY idx_factory_preorder_status (status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS biz_factory_preorder_item (
  id BIGINT PRIMARY KEY AUTO_INCREMENT,
  preorder_id BIGINT NOT NULL,
  product_name VARCHAR(100) NOT NULL,
  product_code VARCHAR(100) NOT NULL,
  goods_name VARCHAR(200) DEFAULT NULL,
  color VARCHAR(50) NOT NULL,
  planned_qty INT NOT NULL,
  produced_qty INT NOT NULL DEFAULT 0,
  stopped_qty INT NOT NULL DEFAULT 0,
  released_qty INT NOT NULL DEFAULT 0,
  reserved_qty INT NOT NULL DEFAULT 0,
  shipped_qty INT NOT NULL DEFAULT 0,
  warehouse_received_qty INT NOT NULL DEFAULT 0,
  unit_price DECIMAL(12,4) DEFAULT NULL,
  remark VARCHAR(500) DEFAULT NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  UNIQUE KEY uk_factory_preorder_item_sku (preorder_id, product_code, color),
  KEY idx_factory_preorder_item_sku (product_code, color),
  CONSTRAINT fk_factory_preorder_item_header FOREIGN KEY (preorder_id) REFERENCES biz_factory_preorder (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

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

CREATE TABLE IF NOT EXISTS biz_factory_preorder_production (
  id BIGINT PRIMARY KEY AUTO_INCREMENT,
  preorder_id BIGINT NOT NULL,
  preorder_item_id BIGINT NOT NULL,
  quantity INT NOT NULL,
  completed_at DATETIME NOT NULL,
  remark VARCHAR(500) DEFAULT NULL,
  operator_id BIGINT DEFAULT NULL,
  operator_name VARCHAR(50) DEFAULT NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  KEY idx_factory_production_preorder (preorder_id),
  KEY idx_factory_production_item (preorder_item_id),
  CONSTRAINT fk_factory_production_header FOREIGN KEY (preorder_id) REFERENCES biz_factory_preorder (id),
  CONSTRAINT fk_factory_production_item FOREIGN KEY (preorder_item_id) REFERENCES biz_factory_preorder_item (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS biz_factory_preorder_payment (
  id BIGINT PRIMARY KEY AUTO_INCREMENT,
  preorder_id BIGINT NOT NULL,
  payment_type VARCHAR(30) NOT NULL,
  amount DECIMAL(14,2) NOT NULL,
  paid_at DATETIME NOT NULL,
  payment_method VARCHAR(50) DEFAULT NULL,
  reference_no VARCHAR(100) DEFAULT NULL,
  remark VARCHAR(500) DEFAULT NULL,
  operator_id BIGINT DEFAULT NULL,
  operator_name VARCHAR(50) DEFAULT NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  KEY idx_factory_payment_preorder (preorder_id),
  CONSTRAINT fk_factory_payment_header FOREIGN KEY (preorder_id) REFERENCES biz_factory_preorder (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS biz_factory_preorder_allocation (
  id BIGINT PRIMARY KEY AUTO_INCREMENT,
  preorder_id BIGINT NOT NULL,
  preorder_item_id BIGINT NOT NULL,
  order_id BIGINT NOT NULL,
  order_item_id BIGINT NOT NULL,
  allocated_qty INT NOT NULL,
  shipped_qty INT NOT NULL DEFAULT 0,
  warehouse_received_qty INT DEFAULT NULL,
  status VARCHAR(30) NOT NULL DEFAULT 'RESERVED',
  product_code VARCHAR(100) NOT NULL,
  color VARCHAR(50) NOT NULL,
  warehouse_region VARCHAR(100) DEFAULT NULL,
  warehouse_address VARCHAR(120) DEFAULT NULL,
  operator_id BIGINT DEFAULT NULL,
  operator_name VARCHAR(50) DEFAULT NULL,
  released_at DATETIME DEFAULT NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  UNIQUE KEY uk_factory_preorder_allocation_item (order_item_id, preorder_item_id),
  KEY idx_factory_allocation_preorder (preorder_id),
  KEY idx_factory_allocation_order (order_id),
  KEY idx_factory_allocation_status (status),
  CONSTRAINT fk_factory_allocation_header FOREIGN KEY (preorder_id) REFERENCES biz_factory_preorder (id),
  CONSTRAINT fk_factory_allocation_preorder_item FOREIGN KEY (preorder_item_id) REFERENCES biz_factory_preorder_item (id),
  CONSTRAINT fk_factory_allocation_order FOREIGN KEY (order_id) REFERENCES biz_order (id),
  CONSTRAINT fk_factory_allocation_order_item FOREIGN KEY (order_item_id) REFERENCES biz_order_item (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS biz_factory_preorder_shipment (
  id BIGINT PRIMARY KEY AUTO_INCREMENT,
  shipment_no VARCHAR(50) NOT NULL,
  preorder_id BIGINT NOT NULL,
  order_id BIGINT DEFAULT NULL,
  shipment_type VARCHAR(30) NOT NULL,
  country VARCHAR(50) DEFAULT NULL,
  warehouse_region VARCHAR(100) NOT NULL,
  warehouse_address VARCHAR(120) DEFAULT NULL,
  tracking_no VARCHAR(100) DEFAULT NULL,
  shipping_company VARCHAR(100) DEFAULT NULL,
  shipped_at DATETIME NOT NULL,
  remark VARCHAR(500) DEFAULT NULL,
  operator_id BIGINT DEFAULT NULL,
  operator_name VARCHAR(50) DEFAULT NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  UNIQUE KEY uk_factory_shipment_no (shipment_no),
  KEY idx_factory_shipment_preorder (preorder_id),
  KEY idx_factory_shipment_order (order_id),
  CONSTRAINT fk_factory_shipment_header FOREIGN KEY (preorder_id) REFERENCES biz_factory_preorder (id),
  CONSTRAINT fk_factory_shipment_order FOREIGN KEY (order_id) REFERENCES biz_order (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS biz_factory_preorder_shipment_item (
  id BIGINT PRIMARY KEY AUTO_INCREMENT,
  shipment_id BIGINT NOT NULL,
  preorder_item_id BIGINT NOT NULL,
  allocation_id BIGINT DEFAULT NULL,
  quantity INT NOT NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  KEY idx_factory_shipment_item_batch (shipment_id),
  KEY idx_factory_shipment_item_preorder (preorder_item_id),
  KEY idx_factory_shipment_item_allocation (allocation_id),
  CONSTRAINT fk_factory_shipment_item_batch FOREIGN KEY (shipment_id) REFERENCES biz_factory_preorder_shipment (id),
  CONSTRAINT fk_factory_shipment_item_preorder FOREIGN KEY (preorder_item_id) REFERENCES biz_factory_preorder_item (id),
  CONSTRAINT fk_factory_shipment_item_allocation FOREIGN KEY (allocation_id) REFERENCES biz_factory_preorder_allocation (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

SET FOREIGN_KEY_CHECKS = 1;

