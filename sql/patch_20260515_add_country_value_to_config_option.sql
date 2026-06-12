ALTER TABLE biz_config_option
ADD COLUMN country_value VARCHAR(50) DEFAULT NULL COMMENT '所属国家' AFTER config_value;
