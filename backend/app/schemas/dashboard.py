from pydantic import BaseModel, Field


class DashboardSummary(BaseModel):
    today_order_count: int = 0
    in_progress_order_count: int = 0
    low_stock_count: int = 0
    sync_issue_count_24h: int = 0
    pending_admin_confirm_order_count: int = 0


class DashboardPaymentStatusItem(BaseModel):
    status: str
    label: str
    count: int = 0
    percentage: float = 0


class DashboardOrderStatusBreakdownItem(BaseModel):
    status: str
    label: str
    count: int = 0
    percentage: float = 0


class DashboardLowStockItem(BaseModel):
    product_name: str
    product_code: str
    color: str
    country: str
    warehouse_region: str
    current_qty: int
    in_transit_qty: int


class DashboardInventoryHealth(BaseModel):
    total_current_qty: int = 0
    total_in_transit_qty: int = 0
    low_stock_total: int = 0
    low_stock_page: int = 1
    low_stock_page_size: int = 10
    low_stock_items: list[DashboardLowStockItem] = Field(default_factory=list)


class DashboardSyncChannelHealth(BaseModel):
    status_counts: dict[str, int] = Field(default_factory=dict)


class DashboardSyncHealth(BaseModel):
    erp: DashboardSyncChannelHealth
    transit: DashboardSyncChannelHealth


class DashboardErpExceptionItem(BaseModel):
    id: int
    config_id: int
    provider_name: str
    trigger_type: str
    status: str
    started_at: str | None = None
    finished_at: str | None = None
    duration_seconds: int | None = None
    total_rows: int = 0
    failed_rows: int = 0
    error_message: str | None = None


class DashboardTransitExceptionItem(BaseModel):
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
    started_at: str | None = None
    finished_at: str | None = None
    duration_seconds: int | None = None
    message: str | None = None


class DashboardExceptionLists(BaseModel):
    erp_recent_failed_jobs: list[DashboardErpExceptionItem] = Field(default_factory=list)
    transit_recent_failed_logs: list[DashboardTransitExceptionItem] = Field(default_factory=list)


class DashboardOverviewResponse(BaseModel):
    summary: DashboardSummary
    payment_status_overview: list[DashboardPaymentStatusItem] = Field(default_factory=list)
    order_status_breakdown: list[DashboardOrderStatusBreakdownItem] = Field(default_factory=list)
    inventory_health: DashboardInventoryHealth
    sync_health: DashboardSyncHealth
    exception_lists: DashboardExceptionLists
