CREATE TABLE IF NOT EXISTS erp_stock_sync_config (
  config_id BIGINT PRIMARY KEY COMMENT 'linked sys_api_config.id',
  login_url VARCHAR(255) NOT NULL COMMENT 'ERP login url',
  stock_url VARCHAR(255) NOT NULL COMMENT 'ERP stock url',
  account VARCHAR(255) NOT NULL COMMENT 'ERP login account',
  password VARCHAR(255) NOT NULL COMMENT 'ERP login password',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT 'created time',
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT 'updated time',
  CONSTRAINT fk_erp_stock_sync_config_api_config FOREIGN KEY (config_id) REFERENCES sys_api_config (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='ERP stock sync config detail';

CREATE TABLE IF NOT EXISTS erp_stock_sync_mapping (
  id BIGINT PRIMARY KEY AUTO_INCREMENT COMMENT 'primary key',
  config_id BIGINT NOT NULL COMMENT 'ERP config id',
  external_warehouse_name VARCHAR(120) NOT NULL COMMENT 'external warehouse name',
  internal_warehouse_region VARCHAR(100) NOT NULL COMMENT 'internal warehouse region',
  status INT NOT NULL DEFAULT 1 COMMENT '1 enabled 0 disabled',
  remark TEXT DEFAULT NULL COMMENT 'remark',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT 'created time',
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT 'updated time',
  UNIQUE KEY uk_erp_sync_mapping_config_external (config_id, external_warehouse_name),
  KEY idx_erp_sync_mapping_config_id (config_id),
  CONSTRAINT fk_erp_sync_mapping_config FOREIGN KEY (config_id) REFERENCES sys_api_config (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='ERP stock sync warehouse mapping';

CREATE TABLE IF NOT EXISTS erp_stock_sync_job (
  id BIGINT PRIMARY KEY AUTO_INCREMENT COMMENT 'primary key',
  config_id BIGINT NOT NULL COMMENT 'ERP config id',
  trigger_type VARCHAR(20) NOT NULL COMMENT 'MANUAL or SCHEDULED',
  status VARCHAR(20) NOT NULL DEFAULT 'RUNNING' COMMENT 'job status',
  started_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT 'started time',
  finished_at DATETIME DEFAULT NULL COMMENT 'finished time',
  total_rows INT NOT NULL DEFAULT 0 COMMENT 'fetched rows',
  matched_rows INT NOT NULL DEFAULT 0 COMMENT 'matched rows',
  updated_rows INT NOT NULL DEFAULT 0 COMMENT 'updated rows',
  failed_rows INT NOT NULL DEFAULT 0 COMMENT 'failed rows',
  error_message TEXT DEFAULT NULL COMMENT 'error summary',
  operator_id BIGINT DEFAULT NULL COMMENT 'operator id',
  operator_name VARCHAR(50) DEFAULT NULL COMMENT 'operator name',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT 'created time',
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT 'updated time',
  KEY idx_erp_sync_job_config_id (config_id),
  KEY idx_erp_sync_job_started_at (started_at),
  CONSTRAINT fk_erp_sync_job_config FOREIGN KEY (config_id) REFERENCES sys_api_config (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='ERP stock sync job';

CREATE TABLE IF NOT EXISTS erp_stock_sync_detail (
  id BIGINT PRIMARY KEY AUTO_INCREMENT COMMENT 'primary key',
  job_id BIGINT NOT NULL COMMENT 'job id',
  external_warehouse_name VARCHAR(120) DEFAULT NULL COMMENT 'external warehouse name',
  external_sku VARCHAR(100) DEFAULT NULL COMMENT 'external sku',
  available_qty INT DEFAULT NULL COMMENT 'available qty',
  internal_warehouse_region VARCHAR(100) DEFAULT NULL COMMENT 'internal warehouse region',
  before_qty INT DEFAULT NULL COMMENT 'before qty',
  after_qty INT DEFAULT NULL COMMENT 'after qty',
  result_status VARCHAR(20) NOT NULL COMMENT 'result status',
  failure_reason TEXT DEFAULT NULL COMMENT 'failure reason',
  raw_payload TEXT DEFAULT NULL COMMENT 'raw payload',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT 'created time',
  KEY idx_erp_sync_detail_job_id (job_id),
  CONSTRAINT fk_erp_sync_detail_job FOREIGN KEY (job_id) REFERENCES erp_stock_sync_job (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='ERP stock sync detail';
