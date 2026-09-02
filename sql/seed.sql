USE logistics_system;

SET NAMES utf8mb4;

-- ----------------------------
-- 管理员账号
-- 默认账号: admin
-- 默认密码明文建议: Admin@123456
-- 当前密码哈希为占位值, 请在接入认证前替换为真实 bcrypt/argon2 哈希
-- ----------------------------
INSERT INTO sys_user (
  username,
  password_hash,
  real_name,
  email,
  phone,
  status
)
VALUES (
  'admin',
  '$2b$12$KnuY6sWN5pL/x1p5T30i2OeuF7twhrDWu1rYvdfCKDcho5GwRCqWW',
  '系统管理员',
  'admin@example.com',
  '13800000000',
  1
)
ON DUPLICATE KEY UPDATE
  real_name = VALUES(real_name),
  email = VALUES(email),
  phone = VALUES(phone),
  status = VALUES(status);

-- ----------------------------
-- 角色绑定
-- ----------------------------
INSERT INTO sys_user_role (user_id, role_id)
SELECT u.id, r.id
FROM sys_user u
JOIN sys_role r ON r.role_code = 'admin'
WHERE u.username = 'admin'
ON DUPLICATE KEY UPDATE
  role_id = VALUES(role_id);

-- ----------------------------
-- 基础配置
-- ----------------------------
INSERT INTO biz_config_option (config_type, config_key, config_value, sort_no, status, remark)
VALUES
  ('warehouse_region', 'malaysia_bigseller_cross', '马来-bigseller-跨境', 1, 1, 'ERP仓库地区'),
  ('warehouse_region', 'malaysia_bigseller_local', '马来-bigseller-本土', 2, 1, 'ERP仓库地区'),
  ('warehouse_region', 'dongguan_lingyun_wms', '东莞-羚云WMS', 3, 1, 'ERP仓库地区'),
  ('country_type', 'malaysia_local_country', '马来西亚', 1, 1, '本土仓国家列表示例'),
  ('country_type', 'thailand_local_country', '泰国', 2, 1, '本土仓国家列表示例'),
  ('product_line', 'cross_border_accessories', '跨境配件', 1, 1, '产品线'),
  ('product_line', 'local_spot_goods', '本土现货', 2, 1, '产品线'),
  ('notify_channel', 'internal_message', '站内消息', 1, 1, '通知渠道'),
  ('notify_channel', 'email', '邮件', 2, 1, '通知渠道')
ON DUPLICATE KEY UPDATE
  config_value = VALUES(config_value),
  sort_no = VALUES(sort_no),
  status = VALUES(status),
  remark = VALUES(remark);

INSERT INTO biz_shipping_company (company_name, company_code, company_type, status)
VALUES
  ('德邦快递', 'debang', '国内运输商', 1),
  ('顺丰速运', 'shunfeng', '国际运输商', 1),
  ('京东物流', 'jd', '国内运输商', 1)
ON DUPLICATE KEY UPDATE
  company_name = VALUES(company_name),
  company_type = VALUES(company_type),
  status = VALUES(status);

INSERT INTO biz_config_option (config_type, config_key, config_value, sort_no, status, remark)
VALUES
  ('supplier', 'factory_alpha', '示例供应商A', 1, 1, '供应商示例'),
  ('supplier', 'factory_beta', '示例供应商B', 2, 1, '供应商示例')
ON DUPLICATE KEY UPDATE
  config_value = VALUES(config_value),
  sort_no = VALUES(sort_no),
  status = VALUES(status),
  remark = VALUES(remark);

INSERT INTO biz_product_catalog (product_name, product_code, goods_name, color, sort_no, status, remark)
VALUES
  ('跨境配件', 'SKU-A1001', '手机保护壳', '黑色', 1, 1, '示例商品'),
  ('跨境配件', 'SKU-A1001', '手机保护壳', '白色', 2, 1, '示例商品'),
  ('跨境配件', 'SKU-A1002', '数据线套装', '黑色', 3, 1, '示例商品'),
  ('本土现货', 'SKU-L2001', '便携水杯', '蓝色', 4, 1, '示例商品'),
  ('本土现货', 'SKU-L2001', '便携水杯', '粉色', 5, 1, '示例商品')
ON DUPLICATE KEY UPDATE
  sort_no = VALUES(sort_no),
  status = VALUES(status),
  remark = VALUES(remark);

-- ----------------------------
-- 订单状态枚举示例
-- 通过配置表先维护一份, 方便前后端联调
-- ----------------------------
INSERT INTO biz_config_option (config_type, config_key, config_value, sort_no, status, remark)
VALUES
  ('order_status', 'CREATED', '已下单', 1, 1, '订单状态枚举'),
  ('order_status', 'SCHEDULING', '排产中', 2, 1, '订单状态枚举'),
  ('order_status', 'IN_PRODUCTION', '生产中', 3, 1, '订单状态枚举'),
  ('order_status', 'WAIT_FACTORY_SHIPMENT', '待工厂发货', 4, 1, '订单状态枚举'),
  ('order_status', 'READY_STOCK_DIRECT', '现货直发', 5, 1, '订单状态枚举'),
  ('order_status', 'FACTORY_SHIPPED', '工厂已发货', 6, 1, '订单状态枚举'),
  ('order_status', 'ARRIVED_DOMESTIC_WAREHOUSE', '已到国内仓', 7, 1, '订单状态枚举'),
  ('order_status', 'OVERSEAS_SHIPPED', '海外已发货', 8, 1, '订单状态枚举'),
  ('order_status', 'OVERSEAS_ARRIVED', '海外已到仓', 9, 1, '订单状态枚举'),
  ('order_status', 'OVERSEAS_WAREHOUSE_CONFIRMED', '海外仓入仓已确认', 10, 1, '订单状态枚举'),
  ('order_status', 'DOMESTIC_FINISHED', '终态(国内仓)', 11, 1, '订单状态枚举'),
  ('order_status', 'CANCELLED', '已取消', 12, 1, '订单状态枚举'),
  ('order_status', 'VOID_REQUESTED', '申请作废', 13, 1, '订单状态枚举'),
  ('order_status', 'VOIDED', '已作废', 14, 1, '订单状态枚举')
ON DUPLICATE KEY UPDATE
  config_value = VALUES(config_value),
  sort_no = VALUES(sort_no),
  status = VALUES(status),
  remark = VALUES(remark);

-- ----------------------------
-- 付款/对账状态枚举示例
-- ----------------------------
INSERT INTO biz_config_option (config_type, config_key, config_value, sort_no, status, remark)
VALUES
  ('payment_status', 'UNPAID', '未付款', 1, 1, '付款状态枚举'),
  ('payment_status', 'PARTIAL_PAID', '部分付款', 2, 1, '付款状态枚举'),
  ('payment_status', 'PAID', '已付款', 3, 1, '付款状态枚举'),
  ('reconcile_status', 'UNRECONCILED', '未对账', 1, 1, '对账状态枚举'),
  ('reconcile_status', 'RECONCILING', '对账中', 2, 1, '对账状态枚举'),
  ('reconcile_status', 'RECONCILED', '已对账', 3, 1, '对账状态枚举')
ON DUPLICATE KEY UPDATE
  config_value = VALUES(config_value),
  sort_no = VALUES(sort_no),
  status = VALUES(status),
  remark = VALUES(remark);
