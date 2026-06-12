from pydantic import BaseModel, ConfigDict, Field


class ExpressApiConfigItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    config_type: str
    provider_code: str
    provider_name: str
    api_base_url: str | None = None
    api_key: str | None = None
    api_secret: str | None = None
    polling_interval_minutes: int
    status: int
    remark: str | None = None


class ExpressApiConfigPayload(BaseModel):
    provider_code: str = Field(..., min_length=1, max_length=50)
    provider_name: str = Field(..., min_length=1, max_length=100)
    api_base_url: str | None = Field(default=None, max_length=255)
    api_key: str | None = Field(default=None, max_length=255)
    api_secret: str | None = Field(default=None, max_length=255)
    polling_interval_minutes: int = Field(default=30, ge=1, le=1440)
    status: int = 1
    remark: str | None = Field(default=None, max_length=255)


class ExpressApiConfigListResponse(BaseModel):
    items: list[ExpressApiConfigItem]
    total: int
    page: int
    page_size: int


class CaptchaPlatformConfigItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    config_type: str
    provider_code: str
    provider_name: str
    api_base_url: str | None = None
    api_key: str | None = None
    api_secret: str | None = None
    polling_interval_minutes: int
    balance_points: int | None = None
    balance_status: str | None = None
    status: int
    remark: str | None = None


class CaptchaPlatformConfigPayload(BaseModel):
    provider_code: str = Field(..., min_length=1, max_length=50)
    provider_name: str = Field(..., min_length=1, max_length=100)
    api_base_url: str | None = Field(default=None, max_length=255)
    api_key: str | None = Field(default=None, max_length=255)
    api_secret: str | None = Field(default=None, max_length=255)
    polling_interval_minutes: int = Field(default=30, ge=1, le=1440)
    status: int = 1
    remark: str | None = Field(default=None, max_length=255)


class CaptchaPlatformConfigListResponse(BaseModel):
    items: list[CaptchaPlatformConfigItem]
    total: int
    page: int
    page_size: int


class TransitWarehouseConfigItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    config_type: str
    provider_code: str
    provider_name: str
    api_base_url: str | None = None
    api_key: str | None = None
    api_secret: str | None = None
    warehouse_region: str | None = None
    warehouse_regions: list[str] = []
    polling_interval_minutes: int
    status: int
    remark: str | None = None


class TransitWarehouseConfigPayload(BaseModel):
    provider_code: str = Field(..., min_length=1, max_length=50)
    provider_name: str = Field(..., min_length=1, max_length=100)
    api_key: str | None = Field(default=None, max_length=255)
    api_secret: str | None = Field(default=None, max_length=255)
    warehouse_region: str | None = Field(default=None, max_length=500)
    warehouse_regions: list[str] | None = None
    polling_interval_minutes: int = Field(default=30, ge=1, le=1440)
    status: int = 1
    remark: str | None = Field(default=None, max_length=255)


class TransitWarehouseConfigListResponse(BaseModel):
    items: list[TransitWarehouseConfigItem]
    total: int
    page: int
    page_size: int


class TransitSyncLogItem(BaseModel):
    id: int
    config_id: int | None = None
    order_id: int | None = None
    order_no: str | None = None
    provider_name: str | None = None
    warehouse_region: str | None = None
    tracking_no: str | None = None
    erp_shipping_no: str | None = None
    trigger_type: str
    sync_status: str
    message: str | None = None
    operator_name: str | None = None
    started_at: str | None = None
    finished_at: str | None = None


class TransitSyncLogListResponse(BaseModel):
    items: list[TransitSyncLogItem]
    total: int
    page: int
    page_size: int


class ErpStockSyncConfigItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    config_type: str
    provider_code: str
    provider_name: str
    polling_interval_minutes: int
    status: int
    remark: str | None = None
    login_url: str
    stock_url: str
    account: str
    password: str
    captcha_account: str | None = None
    captcha_password: str | None = None


class ErpStockSyncConfigPayload(BaseModel):
    provider_code: str = Field(..., min_length=1, max_length=50)
    provider_name: str = Field(..., min_length=1, max_length=100)
    login_url: str = Field(..., min_length=1, max_length=255)
    stock_url: str = Field(..., min_length=1, max_length=255)
    account: str = Field(..., min_length=1, max_length=255)
    password: str = Field(..., min_length=1, max_length=255)
    captcha_account: str | None = Field(default=None, max_length=255)
    captcha_password: str | None = Field(default=None, max_length=255)
    polling_interval_minutes: int = Field(default=30, ge=1, le=1440)
    status: int = Field(default=1)
    remark: str | None = Field(default=None, max_length=255)


class ErpStockSyncConfigListResponse(BaseModel):
    items: list[ErpStockSyncConfigItem]
    total: int
    page: int
    page_size: int


class ErpStockSyncMappingItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    config_id: int
    external_warehouse_name: str
    internal_warehouse_region: str
    status: int
    remark: str | None = None
    created_at: str | None = None
    updated_at: str | None = None


class ErpStockSyncMappingPayload(BaseModel):
    external_warehouse_name: str = Field(..., min_length=1, max_length=120)
    internal_warehouse_region: str = Field(..., min_length=1, max_length=100)
    status: int = Field(default=1)
    remark: str | None = Field(default=None, max_length=255)


class ErpStockSyncMappingListResponse(BaseModel):
    items: list[ErpStockSyncMappingItem]
    total: int


class ErpStockSyncJobItem(BaseModel):
    id: int
    config_id: int
    provider_name: str
    trigger_type: str
    status: str
    started_at: str | None = None
    finished_at: str | None = None
    total_rows: int
    matched_rows: int
    updated_rows: int
    failed_rows: int
    error_message: str | None = None
    operator_id: int | None = None
    operator_name: str | None = None


class ErpStockSyncJobListResponse(BaseModel):
    items: list[ErpStockSyncJobItem]
    total: int
    page: int
    page_size: int


class ErpStockSyncDetailItem(BaseModel):
    id: int
    job_id: int
    external_warehouse_name: str | None = None
    external_sku: str | None = None
    available_qty: int | None = None
    internal_warehouse_region: str | None = None
    before_qty: int | None = None
    after_qty: int | None = None
    result_status: str
    failure_reason: str | None = None
    raw_payload: str | None = None
    created_at: str | None = None


class ErpStockSyncDetailListResponse(BaseModel):
    items: list[ErpStockSyncDetailItem]
