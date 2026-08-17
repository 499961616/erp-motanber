from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


InventoryChangeType = Literal["INITIAL", "IN", "OUT", "ADJUST"]


class InventoryClaimUserItem(BaseModel):
    operator_id: int
    operator_name: str | None = None
    dashboard_visible: int = 1
    claimed_at: datetime | None = None


class InventoryStockItem(BaseModel):
    id: int
    product_name: str
    product_code: str
    color: str
    country: str
    warehouse_region: str
    external_warehouse_name: str
    current_qty: int
    in_transit_qty: int
    claimed_by_id: int | None = None
    claimed_by_name: str | None = None
    claimed_at: datetime | None = None
    claimed_users: list["InventoryClaimUserItem"] = Field(default_factory=list)
    is_claimed_by_current_user: bool = False
    dashboard_visible: int = 1
    remark: str | None = None
    created_at: datetime
    updated_at: datetime


class InventoryStockListResponse(BaseModel):
    items: list[InventoryStockItem]
    total: int
    page: int
    page_size: int


class InventoryStockCreateRequest(BaseModel):
    product_code: str = Field(..., min_length=1, max_length=100)
    color: str = Field(..., min_length=1, max_length=50)
    country: str = Field(..., min_length=1, max_length=50)
    warehouse_region: str = Field(..., min_length=1, max_length=100)
    external_warehouse_name: str | None = Field(default=None, max_length=120)
    initial_qty: int = Field(default=0, ge=0)
    initial_in_transit_qty: int = Field(default=0, ge=0)
    remark: str | None = Field(default=None, max_length=255)


class InventoryStockUpdateRequest(BaseModel):
    product_code: str = Field(..., min_length=1, max_length=100)
    color: str = Field(..., min_length=1, max_length=50)
    country: str = Field(..., min_length=1, max_length=50)
    warehouse_region: str = Field(..., min_length=1, max_length=100)
    external_warehouse_name: str | None = Field(default=None, max_length=120)
    remark: str | None = Field(default=None, max_length=255)


class InventoryAdjustmentRequest(BaseModel):
    change_type: InventoryChangeType
    change_qty: int
    remark: str | None = Field(default=None, max_length=255)

    @model_validator(mode="after")
    def validate_change_qty(self):
        if self.change_type in {"IN", "OUT"} and self.change_qty <= 0:
            raise ValueError("change_qty must be greater than 0 for IN/OUT")
        if self.change_type == "ADJUST" and self.change_qty == 0:
            raise ValueError("change_qty cannot be 0 for ADJUST")
        return self


class InventoryTransactionItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    stock_id: int
    country: str
    warehouse_region: str
    external_warehouse_name: str
    product_code: str
    color: str
    change_type: InventoryChangeType
    change_qty: int
    before_qty: int
    after_qty: int
    biz_remark: str | None = None
    operator_id: int | None = None
    operator_name: str | None = None
    created_at: datetime


class InventoryTransactionListResponse(BaseModel):
    items: list[InventoryTransactionItem]


class InventoryBatchClaimRequest(BaseModel):
    stock_ids: list[int] = Field(..., min_length=1)


class InventoryBatchClaimResponse(BaseModel):
    claimed_count: int
    skipped_count: int


class InventoryBatchUnclaimResponse(BaseModel):
    unclaimed_count: int
    skipped_count: int


class InventoryDashboardVisibilityRequest(BaseModel):
    dashboard_visible: bool = True


class InventoryImportResponse(BaseModel):
    created_count: int
    skipped_count: int
    total_count: int


class InventoryImportResult(BaseModel):
    created_count: int = 0
    skipped_count: int = 0
    total_count: int = 0
