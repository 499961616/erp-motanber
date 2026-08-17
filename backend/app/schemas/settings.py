from pydantic import BaseModel, ConfigDict, Field


class ConfigOptionManageItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    config_type: str
    config_key: str
    config_value: str
    country_value: str | None = None
    warehouse_name: str | None = None
    warehouse_address: str | None = None
    receiver_address: str | None = None
    return_address: str | None = None
    erp_name: str | None = None
    erp_url: str | None = None
    sort_no: int
    status: int
    remark: str | None = None


class ConfigOptionManageListResponse(BaseModel):
    items: list[ConfigOptionManageItem]
    total: int = 0
    page: int = 1
    page_size: int = 50


class ConfigOptionManagePayload(BaseModel):
    config_value: str = Field(..., min_length=1, max_length=255)
    country_value: str | None = Field(default=None, max_length=50)
    warehouse_name: str | None = Field(default=None, max_length=120)
    warehouse_address: str | None = Field(default=None, max_length=1000)
    receiver_address: str | None = Field(default=None, max_length=1000)
    return_address: str | None = Field(default=None, max_length=1000)
    erp_name: str | None = Field(default=None, max_length=100)
    erp_url: str | None = Field(default=None, max_length=500)
    sort_no: int = 0
    status: int = 1
    remark: str | None = Field(default=None, max_length=255)


class ProductCatalogManageItem(BaseModel):
    id: int
    product_name: str
    product_code: str
    color: str
    image_url: str | None = None
    sort_no: int
    status: int
    remark: str | None = None


class ProductCatalogManageListResponse(BaseModel):
    items: list[ProductCatalogManageItem]


class ProductCatalogManagePayload(BaseModel):
    product_name: str = Field(..., min_length=1, max_length=100)
    product_code: str = Field(..., min_length=1, max_length=100)
    color: str = Field(..., min_length=1, max_length=50)
    image_url: str | None = Field(default=None, max_length=500)
    sort_no: int = 0
    status: int = 1
    remark: str | None = Field(default=None, max_length=255)


class ProductCatalogImageUploadResponse(BaseModel):
    image_url: str


class ProductCatalogImportResponse(BaseModel):
    created_count: int
    updated_count: int
    skipped_count: int
    total_count: int


class ShippingCompanyManageItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    company_name: str
    company_code: str
    company_type: str
    status: int


class ShippingCompanyManageListResponse(BaseModel):
    items: list[ShippingCompanyManageItem]
    total: int
    page: int
    page_size: int


class ShippingCompanyManagePayload(BaseModel):
    company_name: str = Field(..., min_length=1, max_length=100)
    company_code: str = Field(..., min_length=1, max_length=100)
    company_type: str = Field(..., min_length=1, max_length=100)
    status: int = 1


class ShippingCompanyImportResponse(BaseModel):
    created_count: int
    updated_count: int
    skipped_count: int
    total_count: int

