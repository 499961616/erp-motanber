from datetime import datetime, timedelta

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.erp_stock_sync_job import ErpStockSyncJob
from app.models.inventory_claim import InventoryClaim
from app.models.inventory_stock import InventoryStock
from app.models.order import Order
from app.models.product_catalog import ProductCatalog
from app.models.system_api_config import SystemApiConfig
from app.models.transit_sync_log import TransitSyncLog
from app.schemas.dashboard import (
    DashboardErpExceptionItem,
    DashboardExceptionLists,
    DashboardInventoryHealth,
    DashboardLowStockItem,
    DashboardOrderStatusBreakdownItem,
    DashboardOverviewResponse,
    DashboardPaymentStatusItem,
    DashboardSummary,
    DashboardSyncChannelHealth,
    DashboardSyncHealth,
    DashboardTransitExceptionItem,
)


DEFAULT_LOW_STOCK_THRESHOLD = 10
SYNC_WINDOW_HOURS = 24
ERP_SYNC_ERROR_STATUSES = ("FAILED", "PARTIAL_FAILED")
IN_PROGRESS_EXCLUDED_STATUSES = ("DOMESTIC_FINISHED", "READY_STOCK_DIRECT", "CANCELLED", "VOIDED")
ORDER_STATUS_LABELS = [
    ("CREATED", "已下单"),
    ("SCHEDULING", "排产中"),
    ("IN_PRODUCTION", "生产中"),
    ("WAIT_FACTORY_SHIPMENT", "待工厂发货"),
    ("READY_STOCK_DIRECT", "现货直发"),
    ("FACTORY_SHIPPED", "工厂已发货"),
    ("ARRIVED_DOMESTIC_WAREHOUSE", "已到国内仓"),
    ("OVERSEAS_SHIPPED", "海外已发货"),
    ("OVERSEAS_ARRIVED", "海外已到仓"),
    ("OVERSEAS_WAREHOUSE_CONFIRMED", "海外仓入仓已确认"),
    ("DOMESTIC_FINISHED", "已完成"),
    ("VOID_REQUESTED", "作废申请中"),
    ("VOIDED", "已作废"),
    ("CANCELLED", "已取消"),
]
ERP_STATUS_DEFAULTS = {
    "SUCCESS": 0,
    "RUNNING": 0,
    "PARTIAL_FAILED": 0,
    "FAILED": 0,
}
TRANSIT_STATUS_DEFAULTS = {
    "SUCCESS": 0,
    "NO_MATCH": 0,
    "SKIPPED": 0,
    "IGNORED": 0,
    "FAILED": 0,
}
PAYMENT_STATUS_LABELS = [
    ("UNPAID", "未付款"),
    ("PARTIAL_PAID", "部分付款"),
    ("PAID", "已付款"),
]


def _format_dt(value: datetime | None) -> str | None:
    if value is None:
        return None
    return value.strftime("%Y-%m-%d %H:%M:%S")


def _duration_seconds(started_at: datetime | None, finished_at: datetime | None) -> int | None:
    if started_at is None or finished_at is None:
        return None
    return max(int((finished_at - started_at).total_seconds()), 0)


def _normalize_transit_log_message(message: str | None, sync_status: str | None) -> str | None:
    text = str(message or "").strip()
    if not text:
        return None
    if set(text) <= {"?"}:
        defaults = {
            "RUNNING": "同步中",
            "SUCCESS": "同步成功",
            "NO_MATCH": "未匹配到物流中转仓结果",
            "SKIPPED": "未执行中转仓同步",
            "FAILED": "同步失败",
            "IGNORED": "已忽略",
        }
        return defaults.get(sync_status or "", "同步结果未知")
    return text


def _build_product_catalog_subquery(db: Session):
    return (
        db.query(
            ProductCatalog.product_code.label("product_code"),
            ProductCatalog.color.label("color"),
            func.max(ProductCatalog.product_name).label("product_name"),
        )
        .group_by(ProductCatalog.product_code, ProductCatalog.color)
        .subquery()
    )

def _apply_order_submit_user_filter(query, submit_user_id: int | None):
    if submit_user_id is not None:
        query = query.filter(Order.submit_user_id == submit_user_id)
    return query


def _apply_inventory_operator_filter(query, inventory_operator_id: int | None):
    if inventory_operator_id is not None:
        query = query.join(
            InventoryClaim,
            InventoryClaim.stock_id == InventoryStock.id,
        ).filter(
            InventoryClaim.operator_id == inventory_operator_id,
            InventoryClaim.dashboard_visible == 1,
        )
    return query


def _build_summary(
    db: Session,
    *,
    start_of_today: datetime,
    sync_window_start: datetime,
    low_stock_threshold: int = DEFAULT_LOW_STOCK_THRESHOLD,
    submit_user_id: int | None = None,
    inventory_operator_id: int | None = None,
) -> DashboardSummary:
    today_order_count = (
        _apply_order_submit_user_filter(
            db.query(func.count(Order.id)).filter(Order.created_at >= start_of_today),
            submit_user_id,
        )
        .scalar()
        or 0
    )
    in_progress_order_count = (
        _apply_order_submit_user_filter(
            db.query(func.count(Order.id)).filter(Order.current_status.notin_(IN_PROGRESS_EXCLUDED_STATUSES)),
            submit_user_id,
        )
        .scalar()
        or 0
    )
    low_stock_count = (
        _apply_inventory_operator_filter(
            db.query(func.count(InventoryStock.id)),
            inventory_operator_id,
        )
        .filter(InventoryStock.current_qty <= low_stock_threshold)
        .scalar()
        or 0
    )
    pending_admin_confirm_order_count = (
        _apply_order_submit_user_filter(
            db.query(func.count(Order.id)).filter(
                Order.current_status == "CREATED",
                Order.purchase_confirm_status == 0,
            ),
            submit_user_id,
        )
        .scalar()
        or 0
    )
    return DashboardSummary(
        today_order_count=today_order_count,
        in_progress_order_count=in_progress_order_count,
        low_stock_count=low_stock_count,
        pending_admin_confirm_order_count=pending_admin_confirm_order_count,
    )


def _build_order_status_breakdown(
    db: Session,
    *,
    order_start_at: datetime | None = None,
    order_end_at: datetime | None = None,
    submit_user_id: int | None = None,
) -> list[DashboardOrderStatusBreakdownItem]:
    query = _apply_order_submit_user_filter(db.query(Order.current_status, func.count(Order.id)), submit_user_id)
    if order_start_at is not None:
        query = query.filter(Order.created_at >= order_start_at)
    if order_end_at is not None:
        query = query.filter(Order.created_at < order_end_at)

    counts_by_status = {status: count for status, count in query.group_by(Order.current_status).all()}
    total_orders = sum(counts_by_status.values())
    items: list[DashboardOrderStatusBreakdownItem] = []

    for status, label in ORDER_STATUS_LABELS:
        count = int(counts_by_status.pop(status, 0) or 0)
        percentage = round((count / total_orders) * 100, 2) if total_orders else 0
        items.append(
            DashboardOrderStatusBreakdownItem(
                status=status,
                label=label,
                count=count,
                percentage=percentage,
            )
        )

    for status in sorted(counts_by_status):
        count = int(counts_by_status[status] or 0)
        percentage = round((count / total_orders) * 100, 2) if total_orders else 0
        items.append(
            DashboardOrderStatusBreakdownItem(
                status=status,
                label=status,
                count=count,
                percentage=percentage,
            )
        )

    return items


def _build_payment_status_overview(
    db: Session,
    *,
    submit_user_id: int | None = None,
) -> list[DashboardPaymentStatusItem]:
    query = _apply_order_submit_user_filter(db.query(Order.payment_status, func.count(Order.id)), submit_user_id)
    counts_by_status = {
        (status or "UNPAID"): int(count or 0)
        for status, count in query.group_by(Order.payment_status).all()
    }
    total_orders = sum(counts_by_status.values())
    items: list[DashboardPaymentStatusItem] = []

    for status, label in PAYMENT_STATUS_LABELS:
        count = counts_by_status.pop(status, 0)
        percentage = round((count / total_orders) * 100, 2) if total_orders else 0
        items.append(
            DashboardPaymentStatusItem(
                status=status,
                label=label,
                count=count,
                percentage=percentage,
            )
        )

    for status in sorted(counts_by_status):
        count = counts_by_status[status]
        percentage = round((count / total_orders) * 100, 2) if total_orders else 0
        items.append(
            DashboardPaymentStatusItem(
                status=status,
                label=status,
                count=count,
                percentage=percentage,
            )
        )

    return items


def _build_inventory_health(
    db: Session,
    *,
    low_stock_threshold: int = DEFAULT_LOW_STOCK_THRESHOLD,
    low_stock_page: int = 1,
    low_stock_page_size: int = 10,
    inventory_operator_id: int | None = None,
) -> DashboardInventoryHealth:
    total_current_qty, total_in_transit_qty = (
        _apply_inventory_operator_filter(
            db.query(
                func.coalesce(func.sum(InventoryStock.current_qty), 0),
                func.coalesce(func.sum(InventoryStock.in_transit_qty), 0),
            ),
            inventory_operator_id,
        )
        .one()
    )

    product_sq = _build_product_catalog_subquery(db)
    low_stock_query = (
        _apply_inventory_operator_filter(
            db.query(InventoryStock, product_sq.c.product_name)
            .outerjoin(
                product_sq,
                (product_sq.c.product_code == InventoryStock.product_code)
                & (product_sq.c.color == InventoryStock.color),
            ),
            inventory_operator_id,
        )
        .filter(InventoryStock.current_qty <= low_stock_threshold)
        .order_by(
            InventoryStock.current_qty.asc(),
            InventoryStock.in_transit_qty.asc(),
            InventoryStock.updated_at.asc(),
            InventoryStock.id.asc(),
        )
    )
    low_stock_total = low_stock_query.count()
    low_stock_rows = (
        low_stock_query
        .offset((low_stock_page - 1) * low_stock_page_size)
        .limit(low_stock_page_size)
        .all()
    )

    return DashboardInventoryHealth(
        total_current_qty=int(total_current_qty or 0),
        total_in_transit_qty=int(total_in_transit_qty or 0),
        low_stock_total=int(low_stock_total or 0),
        low_stock_page=low_stock_page,
        low_stock_page_size=low_stock_page_size,
        low_stock_items=[
            DashboardLowStockItem(
                product_name=product_name or stock.product_code,
                product_code=stock.product_code,
                color=stock.color,
                country=stock.country,
                warehouse_region=stock.warehouse_region,
                current_qty=stock.current_qty,
                in_transit_qty=stock.in_transit_qty,
            )
            for stock, product_name in low_stock_rows
        ],
    )


def _group_status_counts(rows, defaults: dict[str, int]) -> dict[str, int]:
    counts = dict(defaults)
    for status, count in rows:
        counts[str(status)] = int(count or 0)
    return counts


def _build_sync_health(db: Session, *, sync_window_start: datetime) -> DashboardSyncHealth:
    erp_rows = (
        db.query(ErpStockSyncJob.status, func.count(ErpStockSyncJob.id))
        .filter(ErpStockSyncJob.started_at >= sync_window_start)
        .group_by(ErpStockSyncJob.status)
        .all()
    )
    transit_rows = (
        db.query(TransitSyncLog.sync_status, func.count(TransitSyncLog.id))
        .filter(TransitSyncLog.started_at >= sync_window_start)
        .group_by(TransitSyncLog.sync_status)
        .all()
    )
    return DashboardSyncHealth(
        erp=DashboardSyncChannelHealth(status_counts=_group_status_counts(erp_rows, ERP_STATUS_DEFAULTS)),
        transit=DashboardSyncChannelHealth(status_counts=_group_status_counts(transit_rows, TRANSIT_STATUS_DEFAULTS)),
    )


def _build_exception_lists(db: Session, *, sync_window_start: datetime) -> DashboardExceptionLists:
    erp_rows = (
        db.query(ErpStockSyncJob, SystemApiConfig.provider_name)
        .outerjoin(SystemApiConfig, SystemApiConfig.id == ErpStockSyncJob.config_id)
        .filter(
            ErpStockSyncJob.started_at >= sync_window_start,
            ErpStockSyncJob.status.in_(ERP_SYNC_ERROR_STATUSES),
        )
        .order_by(ErpStockSyncJob.started_at.desc(), ErpStockSyncJob.id.desc())
        .limit(5)
        .all()
    )
    transit_rows = (
        db.query(TransitSyncLog)
        .filter(
            TransitSyncLog.started_at >= sync_window_start,
            TransitSyncLog.sync_status == "FAILED",
        )
        .order_by(TransitSyncLog.started_at.desc(), TransitSyncLog.id.desc())
        .limit(5)
        .all()
    )

    erp_recent_failed_jobs = [
        DashboardErpExceptionItem(
            id=job.id,
            config_id=job.config_id,
            provider_name=provider_name or f"ERP #{job.config_id}",
            trigger_type=job.trigger_type,
            status=job.status,
            started_at=_format_dt(job.started_at),
            finished_at=_format_dt(job.finished_at),
            duration_seconds=_duration_seconds(job.started_at, job.finished_at),
            total_rows=job.total_rows,
            failed_rows=job.failed_rows,
            error_message=job.error_message,
        )
        for job, provider_name in erp_rows
    ]
    transit_recent_failed_logs = [
        DashboardTransitExceptionItem(
            id=item.id,
            config_id=item.config_id,
            order_id=item.order_id,
            order_no=item.order_no,
            provider_name=item.provider_name,
            warehouse_region=item.warehouse_region,
            tracking_no=item.tracking_no,
            erp_shipping_no=item.erp_shipping_no,
            trigger_type=item.trigger_type,
            sync_status=item.sync_status,
            started_at=_format_dt(item.started_at),
            finished_at=_format_dt(item.finished_at),
            duration_seconds=_duration_seconds(item.started_at, item.finished_at),
            message=_normalize_transit_log_message(item.message, item.sync_status),
        )
        for item in transit_rows
    ]
    return DashboardExceptionLists(
        erp_recent_failed_jobs=erp_recent_failed_jobs,
        transit_recent_failed_logs=transit_recent_failed_logs,
    )


def get_dashboard_overview(
    db: Session,
    *,
    order_start_at: datetime | None = None,
    order_end_at: datetime | None = None,
    submit_user_id: int | None = None,
    inventory_operator_id: int | None = None,
    low_stock_threshold: int = DEFAULT_LOW_STOCK_THRESHOLD,
    low_stock_page: int = 1,
    low_stock_page_size: int = 10,
) -> DashboardOverviewResponse:
    now = datetime.now()
    start_of_today = now.replace(hour=0, minute=0, second=0, microsecond=0)
    sync_window_start = now - timedelta(hours=SYNC_WINDOW_HOURS)
    return DashboardOverviewResponse(
        summary=_build_summary(
            db,
            start_of_today=start_of_today,
            sync_window_start=sync_window_start,
            low_stock_threshold=low_stock_threshold,
            submit_user_id=submit_user_id,
            inventory_operator_id=inventory_operator_id,
        ),
        payment_status_overview=_build_payment_status_overview(
            db,
            submit_user_id=submit_user_id,
        ),
        order_status_breakdown=_build_order_status_breakdown(
            db,
            order_start_at=order_start_at,
            order_end_at=order_end_at,
            submit_user_id=submit_user_id,
        ),
        inventory_health=_build_inventory_health(
            db,
            low_stock_threshold=low_stock_threshold,
            low_stock_page=low_stock_page,
            low_stock_page_size=low_stock_page_size,
            inventory_operator_id=inventory_operator_id,
        ),
        sync_health=_build_sync_health(db, sync_window_start=sync_window_start),
        exception_lists=_build_exception_lists(db, sync_window_start=sync_window_start),
    )
