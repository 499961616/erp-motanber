from pydantic import BaseModel, ConfigDict

from app.schemas.product_catalog import ProductTreeNode


class ConfigOptionItem(BaseModel):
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
    status: int | None = None


class ShippingCompanyOptionItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    company_name: str
    company_code: str
    company_type: str
    status: int


class TransitWarehouseOptionItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    provider_code: str
    provider_name: str
    status: int


class OrderFormOptionsResponse(BaseModel):
    product_lines: list[ConfigOptionItem]
    product_tree: list[ProductTreeNode]
    warehouse_regions: list[ConfigOptionItem]
    local_countries: list[ConfigOptionItem]
    shipping_companies: list[ShippingCompanyOptionItem]
    transit_warehouses: list[TransitWarehouseOptionItem]
    suppliers: list[ConfigOptionItem]

