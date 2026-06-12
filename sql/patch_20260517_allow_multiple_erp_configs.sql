ALTER TABLE sys_api_config
  DROP INDEX uk_api_config_type_code,
  ADD KEY idx_api_config_type_code (config_type, provider_code);
