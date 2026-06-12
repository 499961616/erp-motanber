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

INSERT INTO biz_shipping_company (company_name, company_code, company_type, status)
SELECT
  config_value AS company_name,
  LOWER(config_key) AS company_code,
  '未分类' AS company_type,
  status
FROM biz_config_option
WHERE config_type = 'shipping_company'
ON DUPLICATE KEY UPDATE
  company_name = VALUES(company_name),
  company_type = VALUES(company_type),
  status = VALUES(status);
