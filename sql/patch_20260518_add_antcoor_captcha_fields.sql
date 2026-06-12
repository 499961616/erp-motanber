ALTER TABLE erp_stock_sync_config
    ADD COLUMN captcha_account VARCHAR(255) NULL COMMENT 'captcha platform account' AFTER password,
    ADD COLUMN captcha_password VARCHAR(255) NULL COMMENT 'captcha platform password' AFTER captcha_account;
