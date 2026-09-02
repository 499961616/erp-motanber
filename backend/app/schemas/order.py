from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.file_attachment import FileAttachmentItem


class OrderBase(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    order_no: str
    submit_user_id: int
    submit_user_name: str
    order_date: datetime
    product_name: str
    product_code: str
    goods_name: str
    quantity: int
    color: str
    country: str
    erp_warehouse_region: str
    erp_warehouse_address: str | None = None
    supplier_name: str | None = None
    requested_factory_preorder_id: int | None = None
    factory_preorder_id: int | None = None
    factory_preorder_no: str | None = None
    purchase_source: str | None = None
    order_amount: float | None = None
    first_leg_fee_amount: float | None = None
    purchase_confirm_status: int
    current_status: str
    factory_ship_date: datetime | None = None
    domestic_shipping_status: str | None = None
    domestic_sea_fee: float | None = None
    domestic_land_fee: float | None = None
    domestic_fee_unit_price: float | None = None
    domestic_logistics_company: str | None = None
    erp_shipping_no: str | None = None
    erp_departure_time: datetime | None = None
    erp_expected_arrival_time: datetime | None = None
    erp_warehouse_arrival_time: datetime | None = None
    erp_storage_no: str | None = None
    remark: str | None = None
    payment_status: str | None = None
    is_cancelled: int
    cancel_reason: str | None = None


class OrderSummary(OrderBase):
    id: int
    item_count: int = 1
    total_quantity: int | None = None
    created_at: datetime
    updated_at: datetime


class OrderItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    order_id: int
    product_name: str
    product_code: str
    goods_name: str
    quantity: int
    overseas_warehouse_received_qty: int | None = None
    warehouse_receipt_previous_qty: int | None = None
    original_quantity: int | None = None
    quantity_change_reason: str | None = None
    quantity_changed_by_name: str | None = None
    quantity_changed_at: datetime | None = None
    color: str
    order_amount: float | None = None
    remark: str | None = None
    created_at: datetime
    updated_at: datetime


class OrderStatusLogItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    from_status: str | None = None
    to_status: str
    trigger_type: str
    trigger_by: int | None = None
    trigger_by_name: str | None = None
    trigger_remark: str | None = None
    created_at: datetime


class OrderChangeLogItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    field_name: str
    field_label: str
    old_value: str | None = None
    new_value: str | None = None
    changed_by: int | None = None
    changed_by_name: str | None = None
    created_at: datetime


class OrderTrackingItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    order_id: int
    tracking_no: str
    shipping_company: str | None = None
    transit_warehouse_code: str | None = None
    tracking_status: str | None = None
    tracking_remark: str | None = None
    logistics_remark: str | None = None
    signed_at: datetime | None = None
    updated_at: datetime
    created_at: datetime


class OrderTrackingCreateRequest(BaseModel):
    tracking_no: str = Field(..., max_length=100)
    shipping_company: str | None = Field(None, max_length=100)
    transit_warehouse_code: str | None = Field(None, max_length=50)
    tracking_status: str | None = Field(default="待揽收", max_length=50)
    tracking_remark: str | None = Field(None, max_length=255)
    logistics_remark: str | None = Field(None, max_length=255)
    factory_ship_date: datetime | None = None
    signed_at: datetime | None = None
    created_by: int | None = None
    created_by_name: str | None = Field(None, max_length=50)


class OrderTrackingUpdateRequest(BaseModel):
    shipping_company: str | None = Field(None, max_length=100)
    transit_warehouse_code: str | None = Field(None, max_length=50)
    tracking_status: str | None = Field(None, max_length=50)
    tracking_remark: str | None = Field(None, max_length=255)
    logistics_remark: str | None = Field(None, max_length=255)
    signed_at: datetime | None = None
    updated_by: int | None = None
    updated_by_name: str | None = Field(None, max_length=50)


class OrderTrackingLogItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    order_id: int
    tracking_id: int
    action_type: str
    old_status: str | None = None
    new_status: str | None = None
    old_remark: str | None = None
    new_remark: str | None = None
    old_signed_at: datetime | None = None
    new_signed_at: datetime | None = None
    operator_id: int | None = None
    operator_name: str | None = None
    source_payload: str | None = None
    created_at: datetime


class OrderErpSyncRequest(BaseModel):
    erp_shipping_no: str | None = Field(None, max_length=100)
    erp_departure_time: datetime | None = None
    erp_expected_arrival_time: datetime | None = None
    erp_warehouse_arrival_time: datetime | None = None
    erp_storage_no: str | None = Field(None, max_length=100)
    first_leg_fee_amount: float | None = Field(None, ge=0)
    sync_type: str = Field(default="API", max_length=50)
    source_type: str = Field(default="ERP", max_length=50)
    operator_id: int | None = None
    operator_name: str | None = Field(None, max_length=50)


class OrderLogsResponse(BaseModel):
    status_logs: list[OrderStatusLogItem]
    status_logs_total: int
    status_logs_page: int
    status_logs_page_size: int
    change_logs: list[OrderChangeLogItem]
    change_logs_total: int
    change_logs_page: int
    change_logs_page_size: int
    tracking_logs: list[OrderTrackingLogItem]
    tracking_logs_total: int
    tracking_logs_page: int
    tracking_logs_page_size: int


class OrderTrackingListResponse(BaseModel):
    items: list[OrderTrackingItem]


class OrderListResponse(BaseModel):
    items: list[OrderSummary]
    total: int
    page: int
    page_size: int


class DuplicateOrderItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    order_no: str
    product_code: str
    goods_name: str
    color: str
    country: str
    current_status: str
    submit_user_name: str
    quantity: int
    created_at: datetime


class DuplicateOrderCheckResponse(BaseModel):
    has_duplicates: bool
    total: int
    items: list[DuplicateOrderItem]


class OrderFactoryPreorderAllocationRequest(BaseModel):
    order_item_id: int
    preorder_item_id: int
    quantity: int = Field(..., ge=1)
    available_qty: int | None = Field(None, ge=0)
    quantity_change_reason: str | None = Field(None, max_length=500)


class OrderPurchaseQuantityAdjustmentRequest(BaseModel):
    order_item_id: int
    quantity: int = Field(..., ge=1)
    quantity_change_reason: str | None = Field(None, max_length=500)


class OrderWarehouseReceiptItemRequest(BaseModel):
    order_item_id: int
    received_qty: int = Field(..., ge=0)


class OrderActionRequest(BaseModel):
    operator_id: int | None = None
    operator_name: str | None = Field(None, max_length=50)
    remark: str | None = Field(None, max_length=255)
    factory_preorder_allocations: list[OrderFactoryPreorderAllocationRequest] = Field(default_factory=list)
    quantity_adjustments: list[OrderPurchaseQuantityAdjustmentRequest] = Field(default_factory=list)
    warehouse_receipts: list[OrderWarehouseReceiptItemRequest] = Field(default_factory=list)


class OrderCreateRequest(BaseModel):
    order_no: str | None = Field(None, max_length=50)
    submit_user_id: int
    submit_user_name: str = Field(..., max_length=50)
    order_date: datetime | None = None
    product_name: str = Field(..., max_length=100)
    product_code: str = Field(..., max_length=100)
    goods_name: str = Field(..., max_length=200)
    quantity: int = Field(..., ge=1)
    color: str = Field(..., max_length=50)
    country: str = Field(..., max_length=50)
    erp_warehouse_region: str = Field(..., max_length=100)
    erp_warehouse_address: str | None = Field(None, max_length=120)
    supplier_name: str | None = Field(None, max_length=100)
    order_amount: float | None = None
    first_leg_fee_amount: float | None = None
    purchase_confirm_status: int = 0
    current_status: str = "CREATED"
    factory_ship_date: datetime | None = None
    domestic_shipping_status: str | None = Field(None, max_length=50)
    domestic_sea_fee: float | None = None
    domestic_land_fee: float | None = None
    domestic_fee_unit_price: float | None = None
    domestic_logistics_company: str | None = Field(None, max_length=100)
    erp_shipping_no: str | None = Field(None, max_length=100)
    erp_departure_time: datetime | None = None
    erp_expected_arrival_time: datetime | None = None
    erp_warehouse_arrival_time: datetime | None = None
    erp_storage_no: str | None = Field(None, max_length=100)
    remark: str | None = Field(None, max_length=500)
    payment_status: str | None = Field(None, max_length=50)
    is_cancelled: int = 0
    cancel_reason: str | None = Field(None, max_length=255)
    created_by: int | None = None


class BatchOrderItemRequest(BaseModel):
    product_name: str = Field(..., max_length=100)
    product_code: str = Field(..., max_length=100)
    goods_name: str | None = Field(None, max_length=200)
    quantity: int = Field(..., ge=1)
    color: str = Field(..., max_length=50)
    order_amount: float | None = None
    remark: str | None = Field(None, max_length=500)


class BatchOrderCreateRequest(BaseModel):
    factory_preorder_request_id: int | None = None
    submit_user_id: int
    submit_user_name: str = Field(..., max_length=50)
    order_date: datetime | None = None
    country: str = Field(..., max_length=50)
    erp_warehouse_region: str = Field(..., max_length=100)
    erp_warehouse_address: str | None = Field(None, max_length=120)
    supplier_name: str | None = Field(None, max_length=100)
    first_leg_fee_amount: float | None = None
    purchase_confirm_status: int = 0
    current_status: str = "CREATED"
    factory_ship_date: datetime | None = None
    domestic_shipping_status: str | None = Field(None, max_length=50)
    domestic_sea_fee: float | None = None
    domestic_land_fee: float | None = None
    domestic_fee_unit_price: float | None = None
    domestic_logistics_company: str | None = Field(None, max_length=100)
    erp_shipping_no: str | None = Field(None, max_length=100)
    erp_departure_time: datetime | None = None
    erp_expected_arrival_time: datetime | None = None
    erp_warehouse_arrival_time: datetime | None = None
    erp_storage_no: str | None = Field(None, max_length=100)
    remark: str | None = Field(None, max_length=500)
    payment_status: str | None = Field(None, max_length=50)
    is_cancelled: int = 0
    cancel_reason: str | None = Field(None, max_length=255)
    created_by: int | None = None
    items: list[BatchOrderItemRequest] = Field(..., min_length=1)


class OrderUpdateRequest(BaseModel):
    submit_user_name: str | None = Field(None, max_length=50)
    product_name: str | None = Field(None, max_length=100)
    product_code: str | None = Field(None, max_length=100)
    goods_name: str | None = Field(None, max_length=200)
    quantity: int | None = Field(None, ge=1)
    color: str | None = Field(None, max_length=50)
    country: str | None = Field(None, max_length=50)
    erp_warehouse_region: str | None = Field(None, max_length=100)
    erp_warehouse_address: str | None = Field(None, max_length=120)
    supplier_name: str | None = Field(None, max_length=100)
    order_amount: float | None = None
    first_leg_fee_amount: float | None = None
    purchase_confirm_status: int | None = None
    current_status: str | None = Field(None, max_length=50)
    factory_ship_date: datetime | None = None
    domestic_shipping_status: str | None = Field(None, max_length=50)
    domestic_sea_fee: float | None = None
    domestic_land_fee: float | None = None
    domestic_fee_unit_price: float | None = None
    domestic_logistics_company: str | None = Field(None, max_length=100)
    erp_shipping_no: str | None = Field(None, max_length=100)
    erp_departure_time: datetime | None = None
    erp_expected_arrival_time: datetime | None = None
    erp_warehouse_arrival_time: datetime | None = None
    erp_storage_no: str | None = Field(None, max_length=100)
    remark: str | None = Field(None, max_length=500)
    payment_status: str | None = Field(None, max_length=50)
    is_cancelled: int | None = None
    cancel_reason: str | None = Field(None, max_length=255)
    items: list[BatchOrderItemRequest] | None = None
    updated_by: int | None = None
    updated_by_name: str | None = Field(None, max_length=50)


class OrderActionItem(BaseModel):
    code: str
    label: str
    to_status: str


class OrderActionListResponse(BaseModel):
    items: list[OrderActionItem]


class OrderDetailResponse(OrderSummary):
    created_by: int | None = None
    updated_by: int | None = None
    matched_transit_template_names: list[str] = Field(default_factory=list)
    screenshot_files: list[FileAttachmentItem] = Field(default_factory=list)
    transfer_screenshot_files: list[FileAttachmentItem] = Field(default_factory=list)
    order_items: list[OrderItemResponse] = Field(default_factory=list)
    tracking_numbers: list[OrderTrackingItem] = Field(default_factory=list)
    available_actions: list[OrderActionItem] = Field(default_factory=list)
    factory_preorder_allocations: list[dict] = Field(default_factory=list)
    factory_preorder_context: dict | None = None


class BatchOrderCreateResponse(BaseModel):
    item: OrderDetailResponse


class OrderImportParsedItem(BaseModel):
    product_name: str
    product_code: str
    goods_name: str
    color: str
    quantity: int
    order_amount: float | None = None
    remark: str | None = None


class OrderImportErrorItem(BaseModel):
    row_no: int
    message: str


class OrderImportParseResponse(BaseModel):
    items: list[OrderImportParsedItem]
    errors: list[OrderImportErrorItem]
    total_count: int
    valid_count: int
    error_count: int
