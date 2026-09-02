from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field


class FactoryPreorderItemCreate(BaseModel):
    product_name: str = Field(..., min_length=1, max_length=100)
    product_code: str = Field(..., min_length=1, max_length=100)
    goods_name: str | None = Field(None, max_length=200)
    color: str = Field(..., min_length=1, max_length=50)
    planned_qty: int = Field(..., ge=1)
    unit_price: float | None = Field(None, ge=0)
    remark: str | None = Field(None, max_length=500)


class FactoryPreorderCreateRequest(BaseModel):
    supplier_name: str = Field(..., min_length=1, max_length=100)
    country: str | None = Field(None, max_length=50)
    preorder_date: date
    expected_completion_date: date | None = None
    currency: str = Field(default="CNY", min_length=1, max_length=10)
    total_amount: float | None = Field(None, ge=0)
    remark: str | None = Field(None, max_length=500)
    items: list[FactoryPreorderItemCreate] = Field(..., min_length=1)


class FactoryPreorderItemUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: int
    unit_price: float | None = Field(None, ge=0)
    remark: str | None = Field(None, max_length=500)


class FactoryPreorderUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    supplier_name: str = Field(..., min_length=1, max_length=100)
    country: str | None = Field(None, max_length=50)
    preorder_date: date
    expected_completion_date: date | None = None
    total_amount: float | None = Field(None, ge=0)
    remark: str | None = Field(None, max_length=500)
    items: list[FactoryPreorderItemUpdate] = Field(..., min_length=1)


class FactoryPreorderItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    preorder_id: int
    product_name: str
    product_code: str
    goods_name: str | None = None
    color: str
    planned_qty: int
    produced_qty: int
    stopped_qty: int = 0
    reserved_qty: int
    shipped_qty: int
    warehouse_received_qty: int = 0
    warehouse_received_amount: float | None = None
    available_qty: int
    remaining_production_qty: int
    stoppable_qty: int = 0
    unit_price: float | None = None
    remark: str | None = None
    created_at: datetime
    updated_at: datetime


class FactoryPreorderProductionCreateRequest(BaseModel):
    preorder_item_id: int
    quantity: int = Field(..., ge=1)
    completed_at: datetime
    remark: str | None = Field(None, max_length=500)


class FactoryPreorderStopCreateRequest(BaseModel):
    quantity: int = Field(..., ge=1)
    reason: str = Field(..., min_length=1, max_length=100)
    remark: str | None = Field(None, max_length=500)


class FactoryPreorderStopResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    preorder_id: int
    preorder_item_id: int
    quantity: int
    reason: str
    remark: str | None = None
    operator_name: str | None = None
    created_at: datetime


class FactoryPreorderReleaseRequest(BaseModel):
    available_qty: int = Field(..., ge=0)
    remark: str | None = Field(None, max_length=500)


class FactoryPreorderProductionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    preorder_id: int
    preorder_no: str | None = None
    supplier_name: str | None = None
    preorder_item_id: int
    quantity: int
    completed_at: datetime
    remark: str | None = None
    operator_name: str | None = None
    created_at: datetime


class FactoryPreorderPaymentCreateRequest(BaseModel):
    payment_type: str = Field(..., pattern="^(PREPAYMENT|BALANCE|REFUND)$")
    amount: float = Field(..., gt=0)
    paid_at: datetime
    payment_method: str | None = Field(None, max_length=50)
    reference_no: str | None = Field(None, max_length=100)
    remark: str | None = Field(None, max_length=500)


class FactoryPreorderPaymentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    preorder_id: int
    payment_type: str
    amount: float
    paid_at: datetime
    payment_method: str | None = None
    reference_no: str | None = None
    remark: str | None = None
    operator_name: str | None = None
    created_at: datetime


class FactoryPreorderAllocationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    preorder_id: int
    preorder_no: str | None = None
    supplier_name: str | None = None
    preorder_item_id: int
    order_id: int
    order_item_id: int
    order_no: str | None = None
    allocated_qty: int
    shipped_qty: int
    warehouse_received_qty: int | None = None
    remaining_qty: int
    status: str
    product_code: str
    color: str
    warehouse_region: str | None = None
    warehouse_address: str | None = None
    created_at: datetime
    updated_at: datetime


class FactoryPreorderShipmentItemCreate(BaseModel):
    preorder_item_id: int
    allocation_id: int | None = None
    quantity: int = Field(..., ge=1)


class FactoryPreorderShipmentCreateRequest(BaseModel):
    order_id: int | None = None
    country: str | None = Field(None, max_length=50)
    warehouse_region: str = Field(..., min_length=1, max_length=100)
    warehouse_address: str | None = Field(None, max_length=120)
    domestic_sea_fee: float | None = Field(None, ge=0)
    tracking_no: str | None = Field(None, max_length=100)
    shipping_company: str | None = Field(None, max_length=100)
    shipped_at: datetime
    remark: str | None = Field(None, max_length=500)
    items: list[FactoryPreorderShipmentItemCreate] = Field(..., min_length=1)


class FactoryPreorderShipmentItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    shipment_id: int
    preorder_item_id: int
    allocation_id: int | None = None
    quantity: int
    created_at: datetime


class FactoryPreorderShipmentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    shipment_no: str
    preorder_id: int
    order_id: int | None = None
    shipment_type: str
    country: str | None = None
    warehouse_region: str
    warehouse_address: str | None = None
    tracking_no: str | None = None
    shipping_company: str | None = None
    shipped_at: datetime
    remark: str | None = None
    operator_name: str | None = None
    created_at: datetime
    items: list[FactoryPreorderShipmentItemResponse] = Field(default_factory=list)


class FactoryPreorderResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    preorder_no: str
    supplier_name: str
    country: str | None = None
    preorder_date: date
    expected_completion_date: date | None = None
    currency: str
    total_amount: float | None = None
    adjusted_total_amount: float | None = None
    warehouse_received_amount: float | None = None
    total_paid_amount: float | None = None
    prepaid_amount: float | None = None
    payment_status: str | None = None
    status: str
    auto_paid: int | None = 0
    auto_paid_at: datetime | None = None
    remark: str | None = None
    created_by_name: str | None = None
    updated_by_name: str | None = None
    created_at: datetime
    updated_at: datetime
    items: list[FactoryPreorderItemResponse] = Field(default_factory=list)


class FactoryPreorderDetailResponse(FactoryPreorderResponse):
    identity_fields_locked: bool = False
    productions: list[FactoryPreorderProductionResponse] | None = Field(default_factory=list)
    stops: list[FactoryPreorderStopResponse] | None = Field(default_factory=list)
    payments: list[FactoryPreorderPaymentResponse] | None = Field(default_factory=list)
    allocations: list[FactoryPreorderAllocationResponse] | None = Field(default_factory=list)
    shipments: list[FactoryPreorderShipmentResponse] | None = Field(default_factory=list)
    child_orders: list[dict] | None = Field(default_factory=list)


class FactoryPreorderListResponse(BaseModel):
    total: int
    page: int
    page_size: int
    items: list[FactoryPreorderResponse]


class FactoryPreorderWarehouseOption(BaseModel):
    country: str
    warehouse_region: str
    warehouse_address: str


class FactoryPreorderAvailableOption(BaseModel):
    preorder_id: int
    preorder_no: str
    preorder_item_id: int
    supplier_name: str
    country: str | None = None
    product_code: str
    color: str
    planned_qty: int
    produced_qty: int
    stopped_qty: int = 0
    reserved_qty: int
    shipped_qty: int
    available_qty: int
    remaining_production_qty: int
    unit_price: float | None = None
    expected_completion_date: date | None = None
    payment_status: str


class OrderFactoryPreorderAvailabilityItem(BaseModel):
    order_item_id: int
    product_name: str
    product_code: str
    color: str
    quantity: int
    options: list[FactoryPreorderAvailableOption]


class OrderFactoryPreorderAvailabilityResponse(BaseModel):
    order_id: int
    order_no: str
    supplier_name: str | None = None
    items: list[OrderFactoryPreorderAvailabilityItem]
