import json
import random
from datetime import datetime, timedelta
from decimal import Decimal, ROUND_HALF_UP
from io import BytesIO

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.models.config_option import ConfigOption
from app.models.order import Order
from app.models.order_item import OrderItem
from app.models.erp_sync_record import ErpSyncRecord
from app.models.order_change_log import OrderChangeLog
from app.models.order_status_log import OrderStatusLog
from app.models.order_tracking_log import OrderTrackingLog
from app.models.order_tracking_no import OrderTrackingNo
from app.models.system_api_config import SystemApiConfig
from app.models.transit_sync_log import TransitSyncLog
from app.schemas.order import (
    BatchOrderCreateRequest,
    OrderActionItem,
    OrderActionRequest,
    OrderCreateRequest,
    OrderErpSyncRequest,
    OrderImportErrorItem,
    OrderImportParsedItem,
    OrderImportParseResponse,
    OrderTrackingCreateRequest,
    OrderTrackingUpdateRequest,
    OrderUpdateRequest,
)
from app.services.baohan_service import lookup_baohan_tracking
from app.services.amyigo_service import lookup_amyigo_tracking
from app.services.best800_service import lookup_best800_tracking
from app.services.factory_preorder_service import (
    apply_factory_preorder_warehouse_receipts,
    release_order_factory_preorders,
    reserve_order_factory_preorders,
    sync_factory_preorder_from_child_order,
    validate_factory_preorder_order_request,
)
from app.services.logistics_service import query_tracking_status
from app.services.mulupost_service import lookup_mulupost_tracking
from app.services.notification_service import create_purchase_confirm_notification, create_status_change_notifications
from app.services.product_catalog_service import list_product_catalog_items_by_inventory
from app.services.user_data_permission_service import apply_order_visibility_filter, filter_product_items_for_user
from app.services.shipping_company_service import get_shipping_company_by_code_or_name
from app.services.system_settings_service import (
    AMYIGO_PROVIDER_CODE,
    BAOHAN_PROVIDER_CODE,
    BEST800_PROVIDER_CODE,
    TRANSIT_WAREHOUSE_CONFIG_TYPE,
    get_active_transit_warehouse_config,
    list_active_transit_warehouse_configs,
)


ORDER_IMPORT_HEADERS = ("产品名称", "SKU", "颜色", "数量", "订单金额", "商品备注")

FIELD_LABELS = {
    "submit_user_name": "提交人姓名",
    "product_name": "产品名称",
    "product_code": "商品编码",
    "goods_name": "商品名称",
    "quantity": "数量",
    "order_item.quantity": "订单商品确认数量",
    "color": "颜色",
    "country": "国家",
    "erp_warehouse_region": "ERP仓库地区",
    "supplier_name": "供应商/工厂",
    "order_amount": "订单金额",
    "first_leg_fee_amount": "头层费用金额",
    "purchase_confirm_status": "采购确认状态",
    "current_status": "当前订单状态",
    "factory_ship_date": "工厂发货日期",
    "domestic_shipping_status": "国内物流签收状态",
    "domestic_sea_fee": "国内海运费用",
    "domestic_land_fee": "国内陆运费用",
    "domestic_fee_unit_price": "国内运费单价",
    "domestic_logistics_company": "国内物流公司",
    "erp_shipping_no": "ERP船运号",
    "erp_departure_time": "ERP开船时间",
    "erp_expected_arrival_time": "ERP预计到港时间",
    "erp_warehouse_arrival_time": "ERP到仓时间",
    "erp_storage_no": "ERP入库单号",
    "remark": "备注",
    "payment_status": "付款状态",
    "is_cancelled": "是否取消",
    "cancel_reason": "取消/作废原因",
    "shipping_company": "快递公司",
    "tracking_status": "物流单号状态",
    "tracking_remark": "物流单号备注",
}

ERP_MANAGED_FIELDS = {
    "erp_shipping_no",
    "erp_departure_time",
    "erp_expected_arrival_time",
    "erp_warehouse_arrival_time",
    "erp_storage_no",
    "first_leg_fee_amount",
}

TRANSIT_SYNC_AUTO_STATUSES = (
    "ARRIVED_DOMESTIC_WAREHOUSE",
    "OVERSEAS_SHIPPED",
)


ORDER_ACTIONS = {
    "CREATED": [
        {"code": "CONFIRM_PURCHASE", "label": "采购确认", "to_status": "CREATED"},
        {"code": "START_SCHEDULING", "label": "进入排产", "to_status": "SCHEDULING"},
        {"code": "MARK_READY_STOCK_DIRECT", "label": "标记现货直发", "to_status": "READY_STOCK_DIRECT"},
        {"code": "CANCEL_ORDER", "label": "取消订单", "to_status": "CANCELLED"},
        {"code": "REQUEST_VOID", "label": "申请作废", "to_status": "VOID_REQUESTED"},
        {"code": "VOID_ORDER", "label": "作废订单", "to_status": "VOIDED"},
    ],
    "SCHEDULING": [
        {"code": "START_PRODUCTION", "label": "进入生产", "to_status": "IN_PRODUCTION"},
        {"code": "CANCEL_ORDER", "label": "取消订单", "to_status": "CANCELLED"},
        {"code": "REQUEST_VOID", "label": "申请作废", "to_status": "VOID_REQUESTED"},
        {"code": "VOID_ORDER", "label": "作废订单", "to_status": "VOIDED"},
    ],
    "IN_PRODUCTION": [
        {"code": "MARK_FACTORY_SHIPPED", "label": "标记工厂已发货", "to_status": "FACTORY_SHIPPED"},
        {"code": "CANCEL_ORDER", "label": "取消订单", "to_status": "CANCELLED"},
        {"code": "REQUEST_VOID", "label": "申请作废", "to_status": "VOID_REQUESTED"},
        {"code": "VOID_ORDER", "label": "作废订单", "to_status": "VOIDED"},
    ],
    "WAIT_FACTORY_SHIPMENT": [
        {"code": "MARK_FACTORY_SHIPPED", "label": "标记工厂已发货", "to_status": "FACTORY_SHIPPED"},
        {"code": "CANCEL_ORDER", "label": "取消订单", "to_status": "CANCELLED"},
        {"code": "REQUEST_VOID", "label": "申请作废", "to_status": "VOID_REQUESTED"},
        {"code": "VOID_ORDER", "label": "作废订单", "to_status": "VOIDED"},
    ],
    "FACTORY_SHIPPED": [
        {"code": "MARK_DOMESTIC_WAREHOUSE_ARRIVED", "label": "标记已到国内仓", "to_status": "ARRIVED_DOMESTIC_WAREHOUSE"},
        {"code": "REQUEST_VOID", "label": "申请作废", "to_status": "VOID_REQUESTED"},
        {"code": "VOID_ORDER", "label": "作废订单", "to_status": "VOIDED"},
    ],
    "ARRIVED_DOMESTIC_WAREHOUSE": [
        {"code": "MARK_OVERSEAS_SHIPPED", "label": "标记已海外发货", "to_status": "OVERSEAS_SHIPPED"},
        {"code": "REQUEST_VOID", "label": "申请作废", "to_status": "VOID_REQUESTED"},
        {"code": "VOID_ORDER", "label": "作废订单", "to_status": "VOIDED"},
    ],
    "OVERSEAS_SHIPPED": [
        {"code": "MARK_OVERSEAS_ARRIVED", "label": "标记已到海外仓", "to_status": "OVERSEAS_ARRIVED"},
        {"code": "REQUEST_VOID", "label": "申请作废", "to_status": "VOID_REQUESTED"},
        {"code": "VOID_ORDER", "label": "作废订单", "to_status": "VOIDED"},
    ],
    "OVERSEAS_ARRIVED": [
        {"code": "CONFIRM_OVERSEAS_WAREHOUSE_RECEIPT", "label": "确认海外仓入仓数量", "to_status": "OVERSEAS_WAREHOUSE_CONFIRMED"},
        {"code": "REQUEST_VOID", "label": "申请作废", "to_status": "VOID_REQUESTED"},
        {"code": "VOID_ORDER", "label": "作废订单", "to_status": "VOIDED"},
    ],
    "OVERSEAS_WAREHOUSE_CONFIRMED": [
        {"code": "MARK_DOMESTIC_FINISHED", "label": "标记订单完成", "to_status": "DOMESTIC_FINISHED"},
        {"code": "REQUEST_VOID", "label": "申请作废", "to_status": "VOID_REQUESTED"},
        {"code": "VOID_ORDER", "label": "作废订单", "to_status": "VOIDED"},
    ],
    "READY_STOCK_DIRECT": [
        {"code": "MARK_DOMESTIC_FINISHED", "label": "标记订单完成", "to_status": "DOMESTIC_FINISHED"},
        {"code": "REQUEST_VOID", "label": "申请作废", "to_status": "VOID_REQUESTED"},
        {"code": "VOID_ORDER", "label": "作废订单", "to_status": "VOIDED"},
    ],
    "DOMESTIC_FINISHED": [
        {"code": "REQUEST_VOID", "label": "申请作废", "to_status": "VOID_REQUESTED"},
        {"code": "VOID_ORDER", "label": "作废订单", "to_status": "VOIDED"},
    ],
    "VOID_REQUESTED": [
        {"code": "VOID_ORDER", "label": "作废订单", "to_status": "VOIDED"},
    ],
}

STATUS_RANK = {
    "CREATED": 1,
    "SCHEDULING": 2,
    "IN_PRODUCTION": 3,
    "WAIT_FACTORY_SHIPMENT": 3,
    "FACTORY_SHIPPED": 4,
    "ARRIVED_DOMESTIC_WAREHOUSE": 5,
    "OVERSEAS_SHIPPED": 6,
    "OVERSEAS_ARRIVED": 7,
    "OVERSEAS_WAREHOUSE_CONFIRMED": 8,
    "DOMESTIC_FINISHED": 9,
    "READY_STOCK_DIRECT": 9,
    "VOID_REQUESTED": 98,
    "VOIDED": 99,
    "CANCELLED": 99,
}

PREFETCHED_ORDER_ITEMS_ATTR = "_prefetched_order_items"

# 正常业务状态流转顺序，用于校验手动流转是否越级。
STATUS_FLOW_RANK = {
    "CREATED": 1,
    "SCHEDULING": 2,
    "IN_PRODUCTION": 3,
    "WAIT_FACTORY_SHIPMENT": 3,
    "FACTORY_SHIPPED": 4,
    "ARRIVED_DOMESTIC_WAREHOUSE": 5,
    "OVERSEAS_SHIPPED": 6,
    "OVERSEAS_ARRIVED": 7,
    "OVERSEAS_WAREHOUSE_CONFIRMED": 8,
    "DOMESTIC_FINISHED": 9,
    "READY_STOCK_DIRECT": 9,
}
# 允许从任意业务状态直接进入的终态/申请态。
TERMINAL_STATUSES = {"VOID_REQUESTED", "VOIDED", "CANCELLED"}


def _validate_manual_status_transition(from_status: str, to_status: str) -> None:
    if to_status not in STATUS_RANK:
        raise ValueError("INVALID_ORDER_STATUS")
    if to_status == "OVERSEAS_WAREHOUSE_CONFIRMED":
        raise ValueError("WAREHOUSE_RECEIPT_ACTION_REQUIRED")
    if to_status in TERMINAL_STATUSES:
        return
    from_rank = STATUS_FLOW_RANK.get(from_status)
    to_rank = STATUS_FLOW_RANK.get(to_status)
    if from_rank is None or to_rank is None:
        raise ValueError("INVALID_ORDER_STATUS_TRANSITION")
    if to_rank - from_rank > 1:
        raise ValueError("INVALID_ORDER_STATUS_TRANSITION")


def _resolve_purchase_confirmation_status(purchase_source: str | None) -> str:
    if purchase_source == "FACTORY_PREORDER":
        return "WAIT_FACTORY_SHIPMENT"
    return "CREATED"


def _generate_order_no() -> str:
    return f"ORD{datetime.now().strftime('%Y%m%d%H%M%S%f')[:-3]}{random.randint(1000, 9999)}"


def _normalize_order_import_text(value) -> str:
    return " ".join(str(value or "").strip().split())


def _normalize_order_import_lookup(value) -> str:
    return _normalize_order_import_text(value).replace(" ", "").lower()


def _order_import_lookup_key(product_code: str | None, color: str | None) -> tuple[str, str]:
    return (
        _normalize_order_import_lookup(product_code),
        _normalize_order_import_lookup(color),
    )


def _list_available_order_import_products(
    db: Session,
    *,
    country: str,
    warehouse_region: str,
    warehouse_address: str,
    user=None,
):
    products = list_product_catalog_items_by_inventory(
        db,
        country=country,
        warehouse_region=warehouse_region,
        warehouse_address=warehouse_address,
    )
    if user is not None:
        products = filter_product_items_for_user(
            db,
            user,
            products,
            country=country,
            warehouse_region=warehouse_region,
            warehouse_address=warehouse_address,
        )
    unique_products = {}
    for item in products:
        key = _order_import_lookup_key(item.product_code, item.color)
        unique_products.setdefault(key, item)
    return list(unique_products.values())


def build_order_import_template(
    db: Session,
    *,
    country: str,
    warehouse_region: str,
    warehouse_address: str,
    user=None,
) -> bytes:
    products = _list_available_order_import_products(
        db,
        country=country,
        warehouse_region=warehouse_region,
        warehouse_address=warehouse_address,
        user=user,
    )

    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "批量下单模板"
    reference_sheet = workbook.create_sheet("可选商品")

    header_fill = PatternFill(fill_type="solid", fgColor="D9EAF7")
    ref_fill = PatternFill(fill_type="solid", fgColor="F8FAFC")
    amount_fill = PatternFill(fill_type="solid", fgColor="FEF3C7")

    sheet.append(list(ORDER_IMPORT_HEADERS))
    for cell in sheet[1]:
        cell.font = Font(bold=True)
        cell.fill = header_fill
        cell.alignment = Alignment(horizontal="center", vertical="center")

    for item in products:
        sheet.append([item.product_name, item.product_code, item.color, None, None, None])

    for cell in sheet["D"]:
        if cell.row > 1:
            cell.fill = amount_fill
    for cell in sheet["E"]:
        if cell.row > 1:
            cell.fill = amount_fill

    sheet.freeze_panes = "A2"
    sheet.column_dimensions["A"].width = 28
    sheet.column_dimensions["B"].width = 24
    sheet.column_dimensions["C"].width = 16
    sheet.column_dimensions["D"].width = 12
    sheet.column_dimensions["E"].width = 14
    sheet.column_dimensions["F"].width = 28

    reference_sheet.append(["产品名称", "SKU", "颜色"])
    for cell in reference_sheet[1]:
        cell.font = Font(bold=True)
        cell.fill = ref_fill
        cell.alignment = Alignment(horizontal="center", vertical="center")
    for item in products:
        reference_sheet.append([item.product_name, item.product_code, item.color])
    reference_sheet.column_dimensions["A"].width = 28
    reference_sheet.column_dimensions["B"].width = 24
    reference_sheet.column_dimensions["C"].width = 16

    output = BytesIO()
    workbook.save(output)
    workbook.close()
    return output.getvalue()


def _parse_order_import_quantity(value) -> int:
    normalized = _normalize_order_import_text(value)
    if not normalized:
        raise ValueError("数量不能为空")
    try:
        quantity = int(float(normalized))
    except (TypeError, ValueError) as exc:
        raise ValueError("数量必须是正整数") from exc
    if quantity < 1:
        raise ValueError("数量必须大于 0")
    if normalized not in {str(quantity), f"{quantity}.0", f"+{quantity}"}:
        raise ValueError("数量必须是正整数")
    return quantity


def _parse_order_import_amount(value) -> float | None:
    normalized = _normalize_order_import_text(value)
    if not normalized:
        return None
    try:
        amount = float(normalized)
    except (TypeError, ValueError) as exc:
        raise ValueError("订单金额必须是数字") from exc
    if amount < 0:
        raise ValueError("订单金额不能小于 0")
    return amount


def parse_order_import_items(
    db: Session,
    *,
    file_name: str,
    content: bytes,
    country: str,
    warehouse_region: str,
    warehouse_address: str,
    can_manage_amount: bool,
    user=None,
) -> OrderImportParseResponse:
    if not file_name.lower().endswith(".xlsx"):
        raise ValueError("UNSUPPORTED_IMPORT_FILE")

    try:
        workbook = load_workbook(BytesIO(content), read_only=True, data_only=True)
    except Exception as exc:
        raise ValueError("INVALID_IMPORT_FILE") from exc

    try:
        sheet = workbook[workbook.sheetnames[0]]
        products = _list_available_order_import_products(
            db,
            country=country,
            warehouse_region=warehouse_region,
            warehouse_address=warehouse_address,
            user=user,
        )
        products_by_key = {
            _order_import_lookup_key(item.product_code, item.color): item
            for item in products
        }
        product_keys = set(products_by_key)
        items: list[OrderImportParsedItem] = []
        errors: list[OrderImportErrorItem] = []
        total_count = 0

        for row_no, row in enumerate(sheet.iter_rows(min_row=2, values_only=True), start=2):
            padded = list(row[:6]) + [None] * max(0, 6 - len(row))
            product_name, product_code, color, quantity_value, amount_value, remark_value = padded[:6]
            normalized_name = _normalize_order_import_text(product_name)
            normalized_code = _normalize_order_import_text(product_code)
            normalized_color = _normalize_order_import_text(color)
            normalized_qty = _normalize_order_import_text(quantity_value)
            normalized_amount = _normalize_order_import_text(amount_value)
            normalized_remark = _normalize_order_import_text(remark_value)

            if not any([
                normalized_name,
                normalized_code,
                normalized_color,
                normalized_qty,
                normalized_amount,
                normalized_remark,
            ]):
                continue
            if not normalized_qty and not normalized_amount:
                continue

            total_count += 1
            row_errors: list[str] = []

            if not normalized_name:
                row_errors.append("产品名称不能为空")
            if not normalized_code:
                row_errors.append("SKU不能为空")
            if not normalized_color:
                row_errors.append("颜色不能为空")

            product = products_by_key.get(_order_import_lookup_key(normalized_code, normalized_color))
            if product is None:
                row_errors.append("SKU/颜色不属于当前所选仓库的可下单商品")
            elif _normalize_order_import_lookup(product.product_name) != _normalize_order_import_lookup(normalized_name):
                row_errors.append("产品名称与 SKU/颜色 不匹配")

            quantity = 0
            try:
                quantity = _parse_order_import_quantity(quantity_value)
            except ValueError as exc:
                row_errors.append(str(exc))

            amount = None
            try:
                amount = _parse_order_import_amount(amount_value) if can_manage_amount else None
            except ValueError as exc:
                row_errors.append(str(exc))

            if row_errors:
                errors.append(OrderImportErrorItem(row_no=row_no, message="；".join(row_errors)))
                continue

            items.append(
                OrderImportParsedItem(
                    product_name=product.product_name,
                    product_code=product.product_code,
                    goods_name=product.product_name,
                    color=product.color,
                    quantity=quantity,
                    order_amount=amount,
                    remark=normalized_remark or None,
                )
            )

        return OrderImportParseResponse(
            items=items,
            errors=errors,
            total_count=total_count,
            valid_count=len(items),
            error_count=len(errors),
        )
    finally:
        workbook.close()


def _build_order_summary_from_items(items: list[OrderItem], fallback_order_amount: float | None = None) -> dict:
    if not items:
        return {
            "product_name": "",
            "product_code": "",
            "goods_name": "",
            "quantity": 0,
            "color": "",
            "order_amount": fallback_order_amount,
            "item_count": 0,
            "total_quantity": 0,
        }

    first_item = items[0]
    total_quantity = sum(item.quantity for item in items)
    has_item_amounts = any(item.order_amount is not None for item in items)
    total_amount = (
        sum(float(item.order_amount or 0) for item in items)
        if has_item_amounts
        else fallback_order_amount
    )
    item_count = len(items)
    has_multi_items = item_count > 1

    return {
        "product_name": first_item.product_name if not has_multi_items else f"{first_item.product_name} 等{item_count}件商品",
        "product_code": first_item.product_code if not has_multi_items else f"{first_item.product_code} 等{item_count}项",
        "goods_name": first_item.goods_name if not has_multi_items else f"{first_item.goods_name} 等{item_count}项",
        "quantity": total_quantity,
        "color": first_item.color if not has_multi_items else "多款",
        "order_amount": total_amount if has_multi_items else (first_item.order_amount if first_item.order_amount is not None else fallback_order_amount),
        "item_count": item_count,
        "total_quantity": total_quantity,
    }


def _attach_order_item_summary(
    order: Order,
    items: list[OrderItem],
    *,
    fallback_order_amount: float | None = None,
) -> Order:
    setattr(order, PREFETCHED_ORDER_ITEMS_ATTR, items)
    if not items:
        order.item_count = 1
        order.total_quantity = order.quantity
        return order

    summary = _build_order_summary_from_items(
        items,
        fallback_order_amount=(
            fallback_order_amount
            if fallback_order_amount is not None
            else order.order_amount
        ),
    )
    for field_name in ("product_name", "product_code", "goods_name", "quantity", "color", "order_amount", "item_count", "total_quantity"):
        setattr(order, field_name, summary[field_name])
    return order


def get_prefetched_order_items(order: Order) -> list[OrderItem] | None:
    return getattr(order, PREFETCHED_ORDER_ITEMS_ATTR, None)


def list_order_items(db: Session, order_id: int) -> list[OrderItem]:
    return (
        db.query(OrderItem)
        .filter(OrderItem.order_id == order_id)
        .order_by(OrderItem.id.asc())
        .all()
    )


def _create_order_items(
    db: Session,
    *,
    order_id: int,
    items: list[dict],
):
    created_items: list[OrderItem] = []
    for item in items:
        order_item = OrderItem(
                order_id=order_id,
                product_name=item["product_name"],
                product_code=item["product_code"],
                goods_name=item["goods_name"],
                quantity=item["quantity"],
                color=item["color"],
                order_amount=item.get("order_amount"),
                remark=item.get("remark"),
        )
        db.add(order_item)
        created_items.append(order_item)
    db.flush()
    return created_items


def _replace_order_items(
    db: Session,
    *,
    order_id: int,
    items: list[dict],
    operator_id: int | None,
    operator_name: str | None,
):
    db.query(OrderItem).filter(OrderItem.order_id == order_id).delete()
    _create_order_items(db, order_id=order_id, items=items)


def _normalize_locked_order_item_value(value) -> str:
    return str(value or "").strip().casefold()


def _assert_purchase_confirmed_order_items_unchanged(
    existing_items: list[OrderItem],
    item_updates: list[dict],
) -> None:
    if len(existing_items) != len(item_updates):
        raise ValueError("PURCHASE_CONFIRMED_ITEM_LOCKED")

    for existing_item, item_update in zip(existing_items, item_updates):
        text_fields = ("product_name", "product_code", "goods_name", "color")
        if any(
            _normalize_locked_order_item_value(getattr(existing_item, field_name))
            != _normalize_locked_order_item_value(item_update.get(field_name))
            for field_name in text_fields
        ):
            raise ValueError("PURCHASE_CONFIRMED_ITEM_LOCKED")
        if int(existing_item.quantity) != int(item_update.get("quantity") or 0):
            raise ValueError("PURCHASE_CONFIRMED_ITEM_LOCKED")


def _update_purchase_confirmed_order_items(
    existing_items: list[OrderItem],
    item_updates: list[dict],
) -> None:
    for existing_item, item_update in zip(existing_items, item_updates):
        existing_item.order_amount = item_update.get("order_amount")
        existing_item.remark = item_update.get("remark")


def _assert_purchase_confirmed_order_summary_unchanged(order: Order, update_data: dict) -> None:
    for field_name in ("product_name", "product_code", "goods_name", "color"):
        if field_name not in update_data:
            continue
        if _normalize_locked_order_item_value(getattr(order, field_name)) != _normalize_locked_order_item_value(
            update_data[field_name]
        ):
            raise ValueError("PURCHASE_CONFIRMED_ITEM_LOCKED")

    if "quantity" in update_data and int(update_data["quantity"]) != int(order.quantity):
        raise ValueError("PURCHASE_CONFIRMED_ITEM_LOCKED")


def _assert_factory_preorder_request_summary_unchanged(order: Order, update_data: dict) -> None:
    for field_name in ("product_name", "product_code", "goods_name", "color", "country"):
        if field_name not in update_data:
            continue
        if _normalize_locked_order_item_value(getattr(order, field_name)) != _normalize_locked_order_item_value(
            update_data[field_name]
        ):
            raise ValueError("FACTORY_PREORDER_REQUEST_ITEM_LOCKED")


def _assert_factory_preorder_request_items_unchanged(
    existing_items: list[OrderItem],
    item_updates: list[dict],
) -> None:
    if len(existing_items) != len(item_updates):
        raise ValueError("FACTORY_PREORDER_REQUEST_ITEM_LOCKED")
    for existing_item, item_update in zip(existing_items, item_updates):
        if any(
            _normalize_locked_order_item_value(getattr(existing_item, field_name))
            != _normalize_locked_order_item_value(item_update.get(field_name))
            for field_name in ("product_name", "product_code", "goods_name", "color")
        ):
            raise ValueError("FACTORY_PREORDER_REQUEST_ITEM_LOCKED")


def _assert_order_item_amounts_present(order_items: list[OrderItem]) -> None:
    if order_items and any(item.order_amount is None or float(item.order_amount) <= 0 for item in order_items):
        raise ValueError("ORDER_ITEM_AMOUNT_REQUIRED")


def _apply_purchase_confirmation_quantity_adjustments(
    order_items: list[OrderItem],
    adjustments: list,
    *,
    operator_id: int | None,
    operator_name: str | None,
) -> int:
    items_by_id = {int(item.id): item for item in order_items}
    seen_item_ids: set[int] = set()
    for request in adjustments:
        item_id = int(request.order_item_id)
        if item_id in seen_item_ids:
            raise ValueError("DUPLICATE_ORDER_ITEM_QUANTITY_ADJUSTMENT")
        seen_item_ids.add(item_id)
        order_item = items_by_id.get(item_id)
        if order_item is None:
            raise ValueError("ORDER_ITEM_NOT_FOUND")
        confirmed_quantity = int(request.quantity)
        current_quantity = int(order_item.quantity or 0)
        if confirmed_quantity == current_quantity:
            continue
        reason = (request.quantity_change_reason or "").strip()
        if order_item.original_quantity is None:
            order_item.original_quantity = current_quantity
        order_item.quantity = confirmed_quantity
        order_item.quantity_change_reason = reason or None
        order_item.quantity_changed_by = operator_id
        order_item.quantity_changed_by_name = operator_name
        order_item.quantity_changed_at = datetime.now()
    return sum(int(item.quantity or 0) for item in order_items)


def _apply_overseas_warehouse_receipts(order_items: list[OrderItem], receipts: list) -> None:
    items_by_id = {int(item.id): item for item in order_items}
    received_by_id: dict[int, int] = {}
    for request in receipts:
        item_id = int(request.order_item_id)
        if item_id in received_by_id:
            raise ValueError("DUPLICATE_WAREHOUSE_RECEIPT_ITEM")
        if item_id not in items_by_id:
            raise ValueError("ORDER_ITEM_NOT_FOUND")
        received_by_id[item_id] = int(request.received_qty)
    if set(received_by_id) != set(items_by_id):
        raise ValueError("WAREHOUSE_RECEIPTS_INCOMPLETE")
    for item_id, received_qty in received_by_id.items():
        order_item = items_by_id[item_id]
        previous_quantity = int(order_item.quantity or 0)
        previous_amount = order_item.order_amount
        order_item.warehouse_receipt_previous_qty = previous_quantity
        order_item.overseas_warehouse_received_qty = received_qty
        order_item.quantity = received_qty
        if previous_amount is not None:
            if previous_quantity <= 0:
                raise ValueError("WAREHOUSE_RECEIPT_UNIT_PRICE_UNAVAILABLE")
            unit_price = Decimal(str(previous_amount)) / Decimal(previous_quantity)
            order_item.order_amount = (unit_price * Decimal(received_qty)).quantize(
                Decimal("0.01"),
                rounding=ROUND_HALF_UP,
            )


def hydrate_order_item_summary(db: Session, order: Order) -> Order:
    items = list_order_items(db, order.id)
    return _attach_order_item_summary(order, items, fallback_order_amount=order.order_amount)


def hydrate_order_item_summaries(db: Session, orders: list[Order]) -> list[Order]:
    if not orders:
        return orders

    order_ids = [order.id for order in orders]
    grouped_items: dict[int, list[OrderItem]] = {}
    items = (
        db.query(OrderItem)
        .filter(OrderItem.order_id.in_(order_ids))
        .order_by(OrderItem.order_id.asc(), OrderItem.id.asc())
        .all()
    )
    for item in items:
        grouped_items.setdefault(item.order_id, []).append(item)

    for order in orders:
        order_items = grouped_items.get(order.id, [])
        _attach_order_item_summary(order, order_items, fallback_order_amount=order.order_amount)
    return orders


def _get_available_action_dicts(current_status: str | None) -> list[dict]:
    if not current_status:
        return []
    return ORDER_ACTIONS.get(current_status, [])


def _has_tracking_numbers(db: Session, order_id: int) -> bool:
    return (
        db.query(OrderTrackingNo.id)
        .filter(OrderTrackingNo.order_id == order_id)
        .first()
        is not None
    )


def _all_tracking_numbers_signed(db: Session, order_id: int) -> bool:
    tracking_items = (
        db.query(OrderTrackingNo.tracking_status)
        .filter(
            OrderTrackingNo.order_id == order_id,
            OrderTrackingNo.is_deleted == 0,
        )
        .all()
    )
    if not tracking_items:
        return False
    return all(item.tracking_status == "\u5df2\u7b7e\u6536" for item in tracking_items)


def _apply_all_tracking_signed_status_flow(
    db: Session,
    *,
    order: Order,
    tracking_status: str | None,
    operator_id: int | None,
    operator_name: str | None,
    trigger_type: str,
):
    if tracking_status != "\u5df2\u7b7e\u6536":
        return

    if not _all_tracking_numbers_signed(db, order.id):
        return

    if STATUS_RANK.get(order.current_status, 0) < STATUS_RANK["ARRIVED_DOMESTIC_WAREHOUSE"]:
        _move_order_to_status(
            db,
            order=order,
            new_status="ARRIVED_DOMESTIC_WAREHOUSE",
            operator_id=operator_id,
            operator_name=operator_name,
            trigger_type=trigger_type,
            remark="\u672c\u5355\u6240\u6709\u7269\u6d41\u5355\u53f7\u5747\u5df2\u7b7e\u6536\uff0c\u81ea\u52a8\u66f4\u65b0\u4e3a\u5df2\u5230\u56fd\u5185\u4ed3",
        )

def _is_cross_border_region(warehouse_region: str | None) -> bool:
    return "跨境" in (warehouse_region or "")


def can_manage_order_payment_status(order: Order) -> bool:
    if order.purchase_confirm_status == 1:
        return True
    if _is_cross_border_region(order.erp_warehouse_region):
        return order.current_status == "ARRIVED_DOMESTIC_WAREHOUSE"
    return order.current_status == "DOMESTIC_FINISHED"


def _is_local_region(warehouse_region: str | None) -> bool:
    return "本土" in (warehouse_region or "")


def _parse_transit_config_regions(warehouse_region: str | None) -> list[str]:
    normalized = str(warehouse_region or "").strip()
    if not normalized:
        return []
    return [item.strip() for item in normalized.split(",") if item.strip()]


def _list_matching_transit_configs(
    db: Session,
    *,
    warehouse_region: str | None,
    allow_fallback_to_default: bool = True,
) -> list[SystemApiConfig]:
    configs = list_active_transit_warehouse_configs(db)
    normalized_region = str(warehouse_region or "").strip()
    if not normalized_region:
        if not allow_fallback_to_default:
            return []
        return [item for item in configs if not _parse_transit_config_regions(item.warehouse_region)]

    matched = [
        item
        for item in configs
        if normalized_region in _parse_transit_config_regions(item.warehouse_region)
    ]
    if matched:
        return matched
    if not allow_fallback_to_default:
        return []
    return [item for item in configs if not _parse_transit_config_regions(item.warehouse_region)]


def list_matching_transit_template_names(
    db: Session,
    *,
    warehouse_region: str | None,
    allow_fallback_to_default: bool = True,
) -> list[str]:
    names: list[str] = []
    for item in _list_matching_transit_configs(
        db,
        warehouse_region=warehouse_region,
        allow_fallback_to_default=allow_fallback_to_default,
    ):
        name = str(item.provider_name or "").strip()
        if name and name not in names:
            names.append(name)
    return names


def _get_first_tracking_number(db: Session, order_id: int) -> OrderTrackingNo | None:
    return (
        db.query(OrderTrackingNo)
        .filter(
            OrderTrackingNo.order_id == order_id,
            OrderTrackingNo.is_deleted == 0,
        )
        .order_by(OrderTrackingNo.created_at.asc(), OrderTrackingNo.id.asc())
        .first()
    )


def _list_sync_tracking_numbers(db: Session, order_id: int) -> list[OrderTrackingNo]:
    return (
        db.query(OrderTrackingNo)
        .filter(
            OrderTrackingNo.order_id == order_id,
            OrderTrackingNo.is_deleted == 0,
        )
        .order_by(OrderTrackingNo.updated_at.desc(), OrderTrackingNo.created_at.desc(), OrderTrackingNo.id.desc())
        .all()
    )


def _tracking_matches_transit_config(tracking: OrderTrackingNo, transit_config: SystemApiConfig) -> bool:
    code = str(tracking.transit_warehouse_code or "").strip().lower()
    if not code:
        return False
    return code in {
        str(transit_config.id).strip().lower(),
        str(transit_config.provider_code or "").strip().lower(),
    }


def _resolve_tracking_transit_config(db: Session, tracking: OrderTrackingNo | None) -> SystemApiConfig | None:
    code = str(getattr(tracking, "transit_warehouse_code", None) or "").strip()
    if not code:
        return None
    query = db.query(SystemApiConfig).filter(
        SystemApiConfig.config_type == TRANSIT_WAREHOUSE_CONFIG_TYPE,
        SystemApiConfig.status == 1,
    )
    if code.isdigit():
        item = query.filter(SystemApiConfig.id == int(code)).first()
        if item is not None:
            return item
    return query.filter(SystemApiConfig.provider_code == code).order_by(SystemApiConfig.id.asc()).first()


def _get_tracking_number_for_transit_config(
    db: Session,
    order_id: int,
    transit_config: SystemApiConfig | None = None,
) -> OrderTrackingNo | None:
    tracking_numbers = _list_sync_tracking_numbers(db, order_id)
    if not tracking_numbers:
        return None
    if transit_config is not None:
        assigned = [item for item in tracking_numbers if str(item.transit_warehouse_code or "").strip()]
        for item in assigned:
            if _tracking_matches_transit_config(item, transit_config):
                return item
        return None if assigned else tracking_numbers[0]
    for item in tracking_numbers:
        if str(item.transit_warehouse_code or "").strip():
            return item
    return tracking_numbers[0]


def _parse_transit_datetime(value: str | None) -> datetime | None:
    normalized = str(value or "").strip()
    if not normalized:
        return None
    for fmt in (
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%d %H:%M",
        "%Y/%m/%d %H:%M:%S",
        "%Y/%m/%d %H:%M",
        "%Y-%m-%d",
        "%Y/%m/%d",
    ):
        try:
            return datetime.strptime(normalized, fmt)
        except ValueError:
            continue
    return None


def _has_recent_transit_sync(db: Session, order_id: int, interval_minutes: int, config_id: int | None) -> bool:
    if interval_minutes <= 0 or config_id is None:
        return False
    latest_record = (
        db.query(TransitSyncLog)
        .filter(
            TransitSyncLog.order_id == order_id,
            TransitSyncLog.config_id == config_id,
            TransitSyncLog.sync_status.in_(("SUCCESS", "NO_MATCH")),
        )
        .order_by(TransitSyncLog.started_at.desc(), TransitSyncLog.id.desc())
        .first()
    )
    if latest_record is None:
        return False
    return latest_record.started_at >= datetime.now() - timedelta(minutes=interval_minutes)


def _get_transit_source_type(provider_code: str | None) -> str:
    normalized = str(provider_code or "").strip().lower()
    if normalized == BEST800_PROVIDER_CODE:
        return "BEST800"
    if normalized == BAOHAN_PROVIDER_CODE:
        return "BAOHAN"
    if normalized == AMYIGO_PROVIDER_CODE:
        return "AMYIGO"
    return "MULUPOST"


def _list_candidate_orders_for_transit_sync(
    db: Session,
    *,
    transit_config: SystemApiConfig,
) -> list[Order]:
    query = db.query(Order).filter(Order.current_status.in_(TRANSIT_SYNC_AUTO_STATUSES))
    config_regions = _parse_transit_config_regions(transit_config.warehouse_region)
    if config_regions:
        query = query.filter(Order.erp_warehouse_region.in_(config_regions))
    return query.order_by(Order.updated_at.asc(), Order.id.asc()).all()


def run_transit_warehouse_config_sync(
    db: Session,
    *,
    transit_config: SystemApiConfig,
    trigger_type: str = "AUTO",
    operator_id: int | None = None,
    operator_name: str | None = None,
) -> int:
    candidate_orders = _list_candidate_orders_for_transit_sync(db, transit_config=transit_config)
    target_order_ids: list[int] = []

    for order in candidate_orders:
        first_tracking = _get_tracking_number_for_transit_config(db, order.id, transit_config)
        if first_tracking is None or not (first_tracking.tracking_no or "").strip():
            ensure_local_order_erp_fields(
                db,
                order.id,
                force=False,
                trigger_type=trigger_type,
                operator_id=operator_id,
                operator_name=operator_name,
                transit_config=transit_config,
            )
            continue

        target_order_ids.append(order.id)

    for order_id in target_order_ids:
        ensure_local_order_erp_fields(
            db,
            order_id,
            force=False,
            trigger_type=trigger_type,
            operator_id=operator_id,
            operator_name=operator_name,
            transit_config=transit_config,
        )
    return len(target_order_ids)


def _resolve_country_by_warehouse_region(db: Session, warehouse_region: str | None) -> str | None:
    region_value = (warehouse_region or "").strip()
    if not region_value:
        return None

    option = (
        db.query(ConfigOption)
        .filter(
            ConfigOption.config_type == "warehouse_region",
            ConfigOption.config_value == region_value,
        )
        .first()
    )
    resolved_country = (option.country_value or "").strip() if option else ""
    return resolved_country or None


def _normalize_order_country(
    db: Session,
    *,
    warehouse_region: str | None,
    country: str | None,
) -> str:
    resolved_country = _resolve_country_by_warehouse_region(db, warehouse_region)
    if resolved_country:
        return resolved_country
    return (country or "").strip()


def list_order_actions(order: Order | None) -> list[OrderActionItem]:
    if order is None:
        return []
    actions = _get_available_action_dicts(order.current_status)
    if order.purchase_confirm_status == 1:
        actions = [item for item in actions if item["code"] != "CONFIRM_PURCHASE"]
    else:
        actions = [
            item
            for item in actions
            if item["code"] not in {"START_SCHEDULING", "MARK_READY_STOCK_DIRECT"}
        ]
    if order.current_status == "ARRIVED_DOMESTIC_WAREHOUSE" and _is_cross_border_region(order.erp_warehouse_region):
        actions = [item for item in actions if item["code"] in {"REQUEST_VOID", "VOID_ORDER"}]
    return [OrderActionItem.model_validate(item) for item in actions]


def _create_change_log(
    db: Session,
    *,
    order_id: int,
    field_name: str,
    old_value,
    new_value,
    changed_by: int | None,
    changed_by_name: str | None,
):
    db.add(
        OrderChangeLog(
            order_id=order_id,
            field_name=field_name,
            field_label=FIELD_LABELS.get(field_name, field_name),
            old_value=None if old_value is None else str(old_value),
            new_value=None if new_value is None else str(new_value),
            changed_by=changed_by,
            changed_by_name=changed_by_name,
        )
    )


def _create_tracking_log(
    db: Session,
    *,
    order_id: int,
    tracking_id: int,
    action_type: str,
    old_status: str | None,
    new_status: str | None,
    old_remark: str | None,
    new_remark: str | None,
    old_signed_at: datetime | None,
    new_signed_at: datetime | None,
    operator_id: int | None,
    operator_name: str | None,
    source_payload: dict | str | None = None,
):
    payload = source_payload
    if isinstance(source_payload, dict):
        payload = json.dumps(source_payload, ensure_ascii=False)
    db.add(
        OrderTrackingLog(
            order_id=order_id,
            tracking_id=tracking_id,
            action_type=action_type,
            old_status=old_status,
            new_status=new_status,
            old_remark=old_remark,
            new_remark=new_remark,
            old_signed_at=old_signed_at,
            new_signed_at=new_signed_at,
            operator_id=operator_id,
            operator_name=operator_name,
            source_payload=payload,
        )
    )


def _create_status_log(
    db: Session,
    *,
    order: Order,
    from_status: str | None,
    to_status: str | None,
    trigger_type: str,
    trigger_by: int | None,
    trigger_by_name: str | None,
    trigger_remark: str | None,
):
    db.add(
        OrderStatusLog(
            order_id=order.id,
            from_status=from_status,
            to_status=to_status,
            trigger_type=trigger_type,
            trigger_by=trigger_by,
            trigger_by_name=trigger_by_name,
            trigger_remark=trigger_remark,
        )
    )
    create_status_change_notifications(
        db,
        order=order,
        from_status=from_status,
        to_status=to_status,
        trigger_by=trigger_by,
        trigger_by_name=trigger_by_name,
        trigger_type=trigger_type,
        trigger_remark=trigger_remark,
    )


def _create_erp_sync_record(
    db: Session,
    *,
    order_id: int,
    sync_type: str,
    field_name: str,
    field_value,
    sync_status: str,
    source_type: str,
    is_manual_override: int,
    operator_id: int | None,
    error_message: str | None = None,
):
    db.add(
        ErpSyncRecord(
            order_id=order_id,
            sync_type=sync_type,
            field_name=field_name,
            field_value=None if field_value is None else str(field_value),
            sync_status=sync_status,
            source_type=source_type,
            is_manual_override=is_manual_override,
            error_message=error_message,
            operator_id=operator_id,
        )
    )


def _truncate_transit_log_message(message: str | None, max_length: int = 500) -> str | None:
    text = str(message or "").strip()
    if not text:
        return None
    if len(text) <= max_length:
        return text
    return f"{text[: max_length - 3]}..."


def _create_transit_sync_log(
    db: Session,
    *,
    config_id: int | None,
    order: Order,
    provider_code: str | None,
    provider_name: str | None,
    tracking_no: str | None,
    erp_shipping_no: str | None,
    trigger_type: str,
    sync_status: str,
    message: str | None,
    source_payload: dict | str | None,
    operator_id: int | None,
    operator_name: str | None,
    started_at: datetime,
    finished_at: datetime | None = None,
    finish_immediately: bool = True,
):
    payload = source_payload
    if isinstance(source_payload, dict):
        payload = json.dumps(source_payload, ensure_ascii=False)
    log = TransitSyncLog(
        config_id=config_id,
        order_id=order.id,
        order_no=order.order_no,
        provider_code=provider_code,
        provider_name=provider_name,
        warehouse_region=order.erp_warehouse_region,
        tracking_no=tracking_no,
        erp_shipping_no=erp_shipping_no,
        trigger_type=trigger_type,
        sync_status=sync_status,
        message=_truncate_transit_log_message(message),
        source_payload=payload,
        operator_id=operator_id,
        operator_name=operator_name,
        started_at=started_at,
        finished_at=(finished_at if finished_at is not None else datetime.now()) if finish_immediately else None,
    )
    db.add(log)
    return log


def _finish_transit_sync_log(
    log: TransitSyncLog,
    *,
    sync_status: str,
    message: str | None,
    erp_shipping_no: str | None = None,
    source_payload: dict | str | None = None,
):
    payload = source_payload
    if isinstance(source_payload, dict):
        payload = json.dumps(source_payload, ensure_ascii=False)
    log.sync_status = sync_status
    log.message = _truncate_transit_log_message(message)
    log.erp_shipping_no = erp_shipping_no
    log.source_payload = payload
    log.finished_at = datetime.now()


def _has_manual_override(db: Session, order_id: int, field_name: str) -> bool:
    record = (
        db.query(ErpSyncRecord)
        .filter(
            ErpSyncRecord.order_id == order_id,
            ErpSyncRecord.field_name == field_name,
            ErpSyncRecord.is_manual_override == 1,
            ErpSyncRecord.sync_status == "SUCCESS",
        )
        .order_by(ErpSyncRecord.sync_time.desc(), ErpSyncRecord.id.desc())
        .first()
    )
    return record is not None


def _update_order_shipping_status(
    db: Session,
    *,
    order: Order,
    tracking_status: str | None,
    operator_id: int | None,
    operator_name: str | None,
):
    if tracking_status == order.domestic_shipping_status:
        return
    _create_change_log(
        db,
        order_id=order.id,
        field_name="domestic_shipping_status",
        old_value=order.domestic_shipping_status,
        new_value=tracking_status,
        changed_by=operator_id,
        changed_by_name=operator_name,
    )
    order.domestic_shipping_status = tracking_status


def _promote_order_to_factory_shipped(
    db: Session,
    *,
    order: Order,
    operator_id: int | None,
    operator_name: str | None,
    remark: str,
):
    old_status = order.current_status
    if STATUS_RANK.get(old_status, 0) >= STATUS_RANK["FACTORY_SHIPPED"]:
        sync_factory_preorder_from_child_order(
            db,
            order.id,
            operator_id=operator_id,
            operator_name=operator_name,
        )
        return

    order.current_status = "FACTORY_SHIPPED"
    _create_change_log(
        db,
        order_id=order.id,
        field_name="current_status",
        old_value=old_status,
        new_value=order.current_status,
        changed_by=operator_id,
        changed_by_name=operator_name,
    )
    _create_status_log(
        db,
        order=order,
        from_status=old_status,
        to_status=order.current_status,
        trigger_type="LOGISTICS",
        trigger_by=operator_id,
        trigger_by_name=operator_name,
        trigger_remark=remark,
    )
    sync_factory_preorder_from_child_order(
        db,
        order.id,
        operator_id=operator_id,
        operator_name=operator_name,
    )


def _should_default_payment_status_to_unpaid(order: Order, new_status: str) -> bool:
    if (order.payment_status or "").strip():
        return False
    if order.purchase_confirm_status == 1:
        return True
    if new_status == "DOMESTIC_FINISHED":
        return True
    return new_status == "ARRIVED_DOMESTIC_WAREHOUSE" and _is_cross_border_region(order.erp_warehouse_region)


def _apply_default_unpaid_payment_status(
    db: Session,
    *,
    order: Order,
    new_status: str,
    operator_id: int | None,
    operator_name: str | None,
):
    if not _should_default_payment_status_to_unpaid(order, new_status):
        return
    _create_change_log(
        db,
        order_id=order.id,
        field_name="payment_status",
        old_value=order.payment_status,
        new_value="UNPAID",
        changed_by=operator_id,
        changed_by_name=operator_name,
    )
    order.payment_status = "UNPAID"


def _move_order_to_status(
    db: Session,
    *,
    order: Order,
    new_status: str,
    operator_id: int | None,
    operator_name: str | None,
    trigger_type: str,
    remark: str,
):
    old_status = order.current_status
    if old_status == new_status:
        sync_factory_preorder_from_child_order(
            db,
            order.id,
            operator_id=operator_id,
            operator_name=operator_name,
        )
        return

    order.current_status = new_status
    _create_change_log(
        db,
        order_id=order.id,
        field_name="current_status",
        old_value=old_status,
        new_value=new_status,
        changed_by=operator_id,
        changed_by_name=operator_name,
    )
    _apply_default_unpaid_payment_status(
        db,
        order=order,
        new_status=new_status,
        operator_id=operator_id,
        operator_name=operator_name,
    )
    _create_status_log(
        db,
        order=order,
        from_status=old_status,
        to_status=new_status,
        trigger_type=trigger_type,
        trigger_by=operator_id,
        trigger_by_name=operator_name,
        trigger_remark=remark,
    )
    sync_factory_preorder_from_child_order(
        db,
        order.id,
        operator_id=operator_id,
        operator_name=operator_name,
    )


def _apply_post_sign_status_flow(
    db: Session,
    *,
    order: Order,
    tracking_status: str | None,
    operator_id: int | None,
    operator_name: str | None,
    trigger_type: str,
):
    if tracking_status != "已签收":
        return

    if STATUS_RANK.get(order.current_status, 0) < STATUS_RANK["ARRIVED_DOMESTIC_WAREHOUSE"]:
        _move_order_to_status(
            db,
            order=order,
            new_status="ARRIVED_DOMESTIC_WAREHOUSE",
            operator_id=operator_id,
            operator_name=operator_name,
            trigger_type=trigger_type,
            remark="物流已签收，自动更新为已到国内仓",
        )



def _apply_storage_no_status_flow(
    db: Session,
    *,
    order: Order,
    operator_id: int | None,
    operator_name: str | None,
    trigger_type: str,
):
    if not order.erp_storage_no:
        return
    if not _is_local_region(order.erp_warehouse_region):
        return
    if STATUS_RANK.get(order.current_status, 0) < STATUS_RANK["OVERSEAS_ARRIVED"]:
        _move_order_to_status(
            db,
            order=order,
            new_status="OVERSEAS_ARRIVED",
            operator_id=operator_id,
            operator_name=operator_name,
            trigger_type=trigger_type,
            remark="检测到ERP入库单号，自动更新为海外已到仓",
        )


def _apply_departure_time_status_flow(
    db: Session,
    *,
    order: Order,
    operator_id: int | None,
    operator_name: str | None,
    trigger_type: str,
):
    if order.erp_departure_time is None:
        return
    if not _is_local_region(order.erp_warehouse_region):
        return
    if STATUS_RANK.get(order.current_status, 0) >= STATUS_RANK["OVERSEAS_SHIPPED"]:
        return
    _move_order_to_status(
        db,
        order=order,
        new_status="OVERSEAS_SHIPPED",
        operator_id=operator_id,
        operator_name=operator_name,
        trigger_type=trigger_type,
        remark="检测到ERP开船时间，自动更新为海外已发货",
    )


def _apply_warehouse_arrival_time_status_flow(
    db: Session,
    *,
    order: Order,
    operator_id: int | None,
    operator_name: str | None,
    trigger_type: str,
):
    if order.erp_warehouse_arrival_time is None:
        return
    if not _is_local_region(order.erp_warehouse_region):
        return
    if order.erp_warehouse_arrival_time.date() > datetime.now().date():
        return
    if STATUS_RANK.get(order.current_status, 0) >= STATUS_RANK["OVERSEAS_ARRIVED"]:
        return
    _move_order_to_status(
        db,
        order=order,
        new_status="OVERSEAS_ARRIVED",
        operator_id=operator_id,
        operator_name=operator_name,
        trigger_type=trigger_type,
        remark="检测到ERP到仓时间不晚于同步当天，自动更新为海外已到仓",
    )


def list_orders(
    db: Session,
    page: int,
    page_size: int,
    keyword: str | None = None,
    current_status: str | None = None,
    current_statuses: list[str] | None = None,
    purchase_confirm_status: int | None = None,
    payment_status: str | None = None,
    country: str | None = None,
    erp_warehouse_region: str | None = None,
    order_start_date: datetime | None = None,
    order_end_date: datetime | None = None,
    submit_user_id: int | None = None,
    visibility_user=None,
):
    query = db.query(Order)
    if visibility_user is not None:
        query = apply_order_visibility_filter(query, visibility_user)

    if keyword:
        keyword_like = f"%{keyword}%"
        item_order_ids = (
            db.query(OrderItem.order_id)
            .filter(
                or_(
                    OrderItem.product_name.like(keyword_like),
                    OrderItem.product_code.like(keyword_like),
                    OrderItem.goods_name.like(keyword_like),
                    OrderItem.color.like(keyword_like),
                )
            )
            .distinct()
        )
        query = query.filter(
            or_(
                Order.order_no.like(keyword_like),
                Order.submit_user_name.like(keyword_like),
                Order.product_name.like(keyword_like),
                Order.product_code.like(keyword_like),
                Order.goods_name.like(keyword_like),
                Order.id.in_(item_order_ids),
            )
        )

    if current_statuses:
        query = query.filter(Order.current_status.in_(current_statuses))
    elif current_status:
        query = query.filter(Order.current_status == current_status)

    if purchase_confirm_status is not None:
        query = query.filter(Order.purchase_confirm_status == purchase_confirm_status)

    if payment_status:
        query = query.filter(Order.payment_status == payment_status)

    if country:
        query = query.filter(Order.country == country)

    if erp_warehouse_region:
        query = query.filter(Order.erp_warehouse_region == erp_warehouse_region)

    if order_start_date:
        query = query.filter(Order.order_date >= order_start_date)

    if order_end_date:
        query = query.filter(Order.order_date < order_end_date)

    if submit_user_id:
        query = query.filter(Order.submit_user_id == submit_user_id)

    total = query.count()
    items = (
        query.order_by(Order.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return hydrate_order_item_summaries(db, items), total


def get_order_by_id(db: Session, order_id: int, *, hydrate_items: bool = True) -> Order | None:
    order = db.query(Order).filter(Order.id == order_id).first()
    if order is None:
        return None
    if hydrate_items:
        return hydrate_order_item_summary(db, order)
    return order


def find_duplicate_orders(
    db: Session,
    *,
    user,
    product_code: str,
    color: str,
    country: str,
    limit: int = 5,
) -> tuple[list[Order], int]:
    item_order_ids = (
        db.query(OrderItem.order_id)
        .join(Order, Order.id == OrderItem.order_id)
        .filter(
            OrderItem.product_code == product_code,
            OrderItem.color == color,
            Order.country == country,
            Order.is_cancelled == 0,
        )
        .distinct()
        .subquery()
    )
    query = (
        db.query(Order)
        .filter(Order.id.in_(item_order_ids))
        .order_by(Order.created_at.desc(), Order.id.desc())
    )
    query = apply_order_visibility_filter(query, user)
    orders = hydrate_order_item_summaries(db, query.limit(limit).all())
    total = len(orders) if len(orders) < limit else query.count()
    return orders, total


def _fetch_log_page(query, page: int, page_size: int):
    offset = (page - 1) * page_size
    items = query.offset(offset).limit(page_size).all()
    if len(items) < page_size and (page == 1 or items):
        return items, offset + len(items)
    return items, query.order_by(None).count()


def get_order_logs(
    db: Session,
    order_id: int,
    *,
    status_page: int = 1,
    status_page_size: int = 5,
    change_page: int = 1,
    change_page_size: int = 5,
    tracking_page: int = 1,
    tracking_page_size: int = 5,
) -> tuple[tuple[list[OrderStatusLog], int], tuple[list[OrderChangeLog], int], tuple[list[OrderTrackingLog], int]]:
    status_query = (
        db.query(OrderStatusLog)
        .filter(OrderStatusLog.order_id == order_id)
        .order_by(OrderStatusLog.created_at.desc(), OrderStatusLog.id.desc())
    )
    change_query = (
        db.query(OrderChangeLog)
        .filter(OrderChangeLog.order_id == order_id)
        .order_by(OrderChangeLog.created_at.desc(), OrderChangeLog.id.desc())
    )
    tracking_query = (
        db.query(OrderTrackingLog)
        .filter(OrderTrackingLog.order_id == order_id)
        .order_by(OrderTrackingLog.created_at.desc(), OrderTrackingLog.id.desc())
    )
    return (
        _fetch_log_page(status_query, status_page, status_page_size),
        _fetch_log_page(change_query, change_page, change_page_size),
        _fetch_log_page(tracking_query, tracking_page, tracking_page_size),
    )


def list_order_tracking_numbers(db: Session, order_id: int) -> list[OrderTrackingNo]:
    return (
        db.query(OrderTrackingNo)
        .filter(OrderTrackingNo.order_id == order_id, OrderTrackingNo.is_deleted == 0)
        .order_by(OrderTrackingNo.created_at.desc(), OrderTrackingNo.id.desc())
        .all()
    )


def create_order_tracking_number(
    db: Session,
    order_id: int,
    payload: OrderTrackingCreateRequest,
) -> OrderTrackingNo | None:
    locked_order = db.query(Order).filter(Order.id == order_id).with_for_update().first()
    if locked_order is None:
        return None
    order = hydrate_order_item_summary(db, locked_order)

    if order.current_status in {"CANCELLED", "VOIDED"}:
        raise ValueError("ORDER_CANCELLED_TRACKING_FORBIDDEN")

    existing_tracking = (
        db.query(OrderTrackingNo)
        .filter(
            OrderTrackingNo.order_id == order_id,
            OrderTrackingNo.tracking_no == payload.tracking_no,
            OrderTrackingNo.is_deleted == 0,
        )
        .first()
    )
    if existing_tracking is not None:
        raise ValueError("DUPLICATE_TRACKING_NO")

    factory_ship_date = payload.factory_ship_date or order.factory_ship_date
    if order.factory_ship_date != factory_ship_date:
        _create_change_log(
            db,
            order_id=order.id,
            field_name="factory_ship_date",
            old_value=order.factory_ship_date,
            new_value=factory_ship_date,
            changed_by=payload.created_by,
            changed_by_name=payload.created_by_name,
        )
        order.factory_ship_date = factory_ship_date

    tracking = OrderTrackingNo(
        order_id=order_id,
        tracking_no=payload.tracking_no,
        shipping_company=payload.shipping_company,
        transit_warehouse_code=payload.transit_warehouse_code,
        tracking_status=payload.tracking_status,
        tracking_remark=payload.tracking_remark,
        logistics_remark=payload.logistics_remark,
        signed_at=payload.signed_at,
        created_by=payload.created_by,
        updated_by=payload.created_by,
    )
    db.add(tracking)
    db.flush()

    _create_tracking_log(
        db,
        order_id=order_id,
        tracking_id=tracking.id,
        action_type="CREATE",
        old_status=None,
        new_status=tracking.tracking_status,
        old_remark=None,
        new_remark=tracking.tracking_remark,
        old_signed_at=None,
        new_signed_at=tracking.signed_at,
        operator_id=payload.created_by,
        operator_name=payload.created_by_name,
        source_payload={"tracking_no": payload.tracking_no},
    )
    _promote_order_to_factory_shipped(
        db,
        order=order,
        operator_id=payload.created_by,
        operator_name=payload.created_by_name,
        remark="新增物流单号自动更新为工厂已发货",
    )
    _update_order_shipping_status(
        db,
        order=order,
        tracking_status=tracking.tracking_status,
        operator_id=payload.created_by,
        operator_name=payload.created_by_name,
    )
    _apply_all_tracking_signed_status_flow(
        db,
        order=order,
        tracking_status=tracking.tracking_status,
        operator_id=payload.created_by,
        operator_name=payload.created_by_name,
        trigger_type="LOGISTICS",
    )
    db.commit()
    db.refresh(tracking)
    return tracking


def get_order_tracking_number_by_id(db: Session, order_id: int, tracking_id: int) -> OrderTrackingNo | None:
    return (
        db.query(OrderTrackingNo)
        .filter(
            OrderTrackingNo.order_id == order_id,
            OrderTrackingNo.id == tracking_id,
            OrderTrackingNo.is_deleted == 0,
        )
        .first()
    )


def update_order_tracking_number(
    db: Session,
    order_id: int,
    tracking_id: int,
    payload: OrderTrackingUpdateRequest,
) -> OrderTrackingNo | None:
    locked_order = db.query(Order).filter(Order.id == order_id).with_for_update().first()
    if locked_order is None:
        return None
    order = hydrate_order_item_summary(db, locked_order)

    tracking = get_order_tracking_number_by_id(db, order_id, tracking_id)
    if tracking is None:
        return None

    old_status = tracking.tracking_status
    old_remark = tracking.tracking_remark
    old_signed_at = tracking.signed_at

    if "shipping_company" in payload.model_fields_set:
        tracking.shipping_company = payload.shipping_company
    if "transit_warehouse_code" in payload.model_fields_set:
        tracking.transit_warehouse_code = payload.transit_warehouse_code
    if payload.tracking_status is not None:
        tracking.tracking_status = payload.tracking_status
    if "tracking_remark" in payload.model_fields_set:
        tracking.tracking_remark = payload.tracking_remark
    if "logistics_remark" in payload.model_fields_set:
        tracking.logistics_remark = payload.logistics_remark
    if "signed_at" in payload.model_fields_set:
        tracking.signed_at = payload.signed_at

    if payload.updated_by is not None:
        tracking.updated_by = payload.updated_by

    _create_tracking_log(
        db,
        order_id=order_id,
        tracking_id=tracking.id,
        action_type="MANUAL_UPDATE",
        old_status=old_status,
        new_status=tracking.tracking_status,
        old_remark=old_remark,
        new_remark=tracking.tracking_remark,
        old_signed_at=old_signed_at,
        new_signed_at=tracking.signed_at,
        operator_id=payload.updated_by,
        operator_name=payload.updated_by_name,
    )
    _update_order_shipping_status(
        db,
        order=order,
        tracking_status=tracking.tracking_status,
        operator_id=payload.updated_by,
        operator_name=payload.updated_by_name,
    )
    _apply_all_tracking_signed_status_flow(
        db,
        order=order,
        tracking_status=tracking.tracking_status,
        operator_id=payload.updated_by,
        operator_name=payload.updated_by_name,
        trigger_type="MANUAL",
    )

    db.commit()
    db.refresh(tracking)
    return tracking


def sync_order_tracking_number(
    db: Session,
    order_id: int,
    tracking_id: int,
    *,
    operator_id: int | None = None,
    operator_name: str | None = None,
) -> OrderTrackingNo | None:
    order = get_order_by_id(db, order_id)
    if order is None:
        return None

    tracking = get_order_tracking_number_by_id(db, order_id, tracking_id)
    if tracking is None:
        return None

    company = get_shipping_company_by_code_or_name(db, tracking.shipping_company)
    sync_result = query_tracking_status(
        db,
        company.company_code if company is not None else tracking.shipping_company,
        tracking.tracking_no,
        tracking.tracking_status,
    )
    old_status = tracking.tracking_status
    old_remark = tracking.tracking_remark
    old_signed_at = tracking.signed_at

    tracking.tracking_status = sync_result.tracking_status
    tracking.tracking_remark = sync_result.tracking_remark or tracking.tracking_remark
    if sync_result.signed_at is not None:
        tracking.signed_at = sync_result.signed_at
    if operator_id is not None:
        tracking.updated_by = operator_id

    _create_tracking_log(
        db,
        order_id=order_id,
        tracking_id=tracking.id,
        action_type="API_SYNC",
        old_status=old_status,
        new_status=tracking.tracking_status,
        old_remark=old_remark,
        new_remark=tracking.tracking_remark,
        old_signed_at=old_signed_at,
        new_signed_at=tracking.signed_at,
        operator_id=operator_id,
        operator_name=operator_name,
        source_payload=sync_result.source_payload,
    )
    _update_order_shipping_status(
        db,
        order=order,
        tracking_status=tracking.tracking_status,
        operator_id=operator_id,
        operator_name=operator_name,
    )
    _apply_all_tracking_signed_status_flow(
        db,
        order=order,
        tracking_status=tracking.tracking_status,
        operator_id=operator_id,
        operator_name=operator_name,
        trigger_type="LOGISTICS",
    )

    db.commit()
    db.refresh(tracking)
    return tracking


def create_order(db: Session, payload: OrderCreateRequest) -> Order:
    normalized_country = _normalize_order_country(
        db,
        warehouse_region=payload.erp_warehouse_region,
        country=payload.country,
    )
    order = Order(
        order_no=payload.order_no or _generate_order_no(),
        submit_user_id=payload.submit_user_id,
        submit_user_name=payload.submit_user_name,
        order_date=payload.order_date or datetime.now(),
        product_name=payload.product_name,
        product_code=payload.product_code,
        goods_name=payload.goods_name,
        quantity=payload.quantity,
        color=payload.color,
        country=normalized_country,
        erp_warehouse_region=payload.erp_warehouse_region,
        erp_warehouse_address=payload.erp_warehouse_address,
        supplier_name=payload.supplier_name,
        order_amount=payload.order_amount,
        first_leg_fee_amount=payload.first_leg_fee_amount,
        purchase_confirm_status=payload.purchase_confirm_status,
        current_status=payload.current_status,
        factory_ship_date=payload.factory_ship_date,
        domestic_shipping_status=payload.domestic_shipping_status,
        domestic_sea_fee=payload.domestic_sea_fee,
        domestic_land_fee=payload.domestic_land_fee,
        domestic_fee_unit_price=payload.domestic_fee_unit_price,
        domestic_logistics_company=payload.domestic_logistics_company,
        erp_shipping_no=payload.erp_shipping_no,
        erp_departure_time=payload.erp_departure_time,
        erp_expected_arrival_time=payload.erp_expected_arrival_time,
        erp_warehouse_arrival_time=payload.erp_warehouse_arrival_time,
        erp_storage_no=payload.erp_storage_no,
        remark=payload.remark,
        payment_status=payload.payment_status,
        is_cancelled=payload.is_cancelled,
        cancel_reason=payload.cancel_reason,
        created_by=payload.created_by or payload.submit_user_id,
        updated_by=payload.created_by or payload.submit_user_id,
    )
    db.add(order)
    db.flush()
    created_items = _create_order_items(
        db,
        order_id=order.id,
        items=[
            {
                "product_name": payload.product_name,
                "product_code": payload.product_code,
                "goods_name": payload.goods_name,
                "quantity": payload.quantity,
                "color": payload.color,
                "order_amount": payload.order_amount,
                "remark": payload.remark,
            }
        ],
    )

    _create_status_log(
        db,
        order=order,
        from_status=None,
        to_status=order.current_status,
        trigger_type="MANUAL",
        trigger_by=payload.created_by or payload.submit_user_id,
        trigger_by_name=payload.submit_user_name,
        trigger_remark="创建订单",
    )

    db.commit()
    db.refresh(order)
    return hydrate_order_item_summary(db, order)


def create_orders_batch(db: Session, payload: BatchOrderCreateRequest) -> Order:
    summary_items = [
        {
            "product_name": item.product_name,
            "product_code": item.product_code,
            "goods_name": item.goods_name or item.product_name,
            "quantity": item.quantity,
            "color": item.color,
            "order_amount": item.order_amount,
            "remark": item.remark if item.remark is not None else payload.remark,
        }
        for item in payload.items
    ]
    summary = _build_order_summary_from_items(
        [
            OrderItem(
                order_id=0,
                product_name=item["product_name"],
                product_code=item["product_code"],
                goods_name=item["goods_name"],
                quantity=item["quantity"],
                color=item["color"],
                order_amount=item["order_amount"],
                remark=item["remark"],
            )
            for item in summary_items
        ]
    )
    normalized_country = _normalize_order_country(
        db,
        warehouse_region=payload.erp_warehouse_region,
        country=payload.country,
    )
    order = Order(
        order_no=_generate_order_no(),
        submit_user_id=payload.submit_user_id,
        submit_user_name=payload.submit_user_name,
        order_date=payload.order_date or datetime.now(),
        product_name=summary["product_name"],
        product_code=summary["product_code"],
        goods_name=summary["goods_name"],
        quantity=summary["quantity"],
        color=summary["color"],
        country=normalized_country,
        erp_warehouse_region=payload.erp_warehouse_region,
        erp_warehouse_address=payload.erp_warehouse_address,
        supplier_name=payload.supplier_name,
        requested_factory_preorder_id=payload.factory_preorder_request_id,
        order_amount=summary["order_amount"],
        first_leg_fee_amount=payload.first_leg_fee_amount,
        purchase_confirm_status=payload.purchase_confirm_status,
        current_status=payload.current_status,
        factory_ship_date=payload.factory_ship_date,
        domestic_shipping_status=payload.domestic_shipping_status,
        domestic_sea_fee=payload.domestic_sea_fee,
        domestic_land_fee=payload.domestic_land_fee,
        domestic_fee_unit_price=payload.domestic_fee_unit_price,
        domestic_logistics_company=payload.domestic_logistics_company,
        erp_shipping_no=payload.erp_shipping_no,
        erp_departure_time=payload.erp_departure_time,
        erp_expected_arrival_time=payload.erp_expected_arrival_time,
        erp_warehouse_arrival_time=payload.erp_warehouse_arrival_time,
        erp_storage_no=payload.erp_storage_no,
        remark=payload.remark,
        payment_status=payload.payment_status,
        is_cancelled=payload.is_cancelled,
        cancel_reason=payload.cancel_reason,
        created_by=payload.created_by or payload.submit_user_id,
        updated_by=payload.created_by or payload.submit_user_id,
    )
    db.add(order)
    db.flush()
    _create_order_items(db, order_id=order.id, items=summary_items)

    _create_status_log(
        db,
        order=order,
        from_status=None,
        to_status=order.current_status,
        trigger_type="MANUAL",
        trigger_by=payload.created_by or payload.submit_user_id,
        trigger_by_name=payload.submit_user_name,
        trigger_remark="创建多商品订单",
    )

    db.commit()
    db.refresh(order)
    return hydrate_order_item_summary(db, order)


def update_order(db: Session, order_id: int, payload: OrderUpdateRequest) -> Order | None:
    order = get_order_by_id(db, order_id)
    if order is None:
        return None

    update_data = payload.model_dump(exclude_unset=True)
    updated_by = update_data.pop("updated_by", None)
    updated_by_name = update_data.pop("updated_by_name", None)
    item_updates = update_data.pop("items", None)
    old_status = order.current_status
    purchase_confirmed_items: list[OrderItem] | None = None

    if order.requested_factory_preorder_id is not None and order.purchase_confirm_status == 0:
        _assert_factory_preorder_request_summary_unchanged(order, update_data)
        if item_updates is None:
            current_items = list_order_items(db, order.id)
            if len(current_items) != 1 and "quantity" in update_data:
                raise ValueError("FACTORY_PREORDER_REQUEST_ITEM_LOCKED")
            requested_items = [
                {
                    "product_code": item.product_code,
                    "color": item.color,
                    "quantity": update_data.get("quantity", item.quantity) if len(current_items) == 1 else item.quantity,
                }
                for item in current_items
            ]
            validate_factory_preorder_order_request(
                db,
                order.requested_factory_preorder_id,
                update_data.get("country", order.country),
                requested_items,
            )

    if order.purchase_confirm_status == 1 and item_updates is None:
        _assert_purchase_confirmed_order_summary_unchanged(order, update_data)

    if "current_status" in update_data and update_data["current_status"] != old_status:
        _validate_manual_status_transition(old_status, update_data["current_status"])

    if "erp_warehouse_region" in update_data:
        update_data["country"] = _normalize_order_country(
            db,
            warehouse_region=update_data.get("erp_warehouse_region"),
            country=update_data.get("country", order.country),
        )

    if item_updates is not None:
        normalized_items = [
            {
                "product_name": item["product_name"],
                "product_code": item["product_code"],
                "goods_name": item.get("goods_name") or item["product_name"],
                "quantity": int(item["quantity"]),
                "color": item["color"],
                "order_amount": item.get("order_amount"),
                "remark": item.get("remark"),
            }
            for item in item_updates
        ]
        if order.purchase_confirm_status == 1:
            purchase_confirmed_items = list_order_items(db, order.id)
            _assert_purchase_confirmed_order_items_unchanged(purchase_confirmed_items, normalized_items)
            normalized_items = [
                {
                    "product_name": existing_item.product_name,
                    "product_code": existing_item.product_code,
                    "goods_name": existing_item.goods_name,
                    "quantity": existing_item.quantity,
                    "color": existing_item.color,
                    "order_amount": item_update.get("order_amount"),
                    "remark": item_update.get("remark"),
                }
                for existing_item, item_update in zip(purchase_confirmed_items, normalized_items)
            ]
        elif order.requested_factory_preorder_id is not None:
            _assert_factory_preorder_request_items_unchanged(
                list_order_items(db, order.id),
                normalized_items,
            )
            validate_factory_preorder_order_request(
                db,
                order.requested_factory_preorder_id,
                update_data.get("country", order.country),
                normalized_items,
            )
        summary = _build_order_summary_from_items(
            [
                OrderItem(
                    order_id=order.id,
                    product_name=item["product_name"],
                    product_code=item["product_code"],
                    goods_name=item["goods_name"],
                    quantity=item["quantity"],
                    color=item["color"],
                    order_amount=item["order_amount"],
                    remark=item["remark"],
                )
                for item in normalized_items
            ]
        )
        update_data["product_name"] = summary["product_name"]
        update_data["product_code"] = summary["product_code"]
        update_data["goods_name"] = summary["goods_name"]
        update_data["quantity"] = summary["quantity"]
        update_data["color"] = summary["color"]
        if "order_amount" not in update_data:
            update_data["order_amount"] = summary["order_amount"]
    elif "order_amount" in update_data:
        existing_items = list_order_items(db, order.id)
        if len(existing_items) == 1:
            existing_items[0].order_amount = update_data["order_amount"]

    for field_name, new_value in update_data.items():
        old_value = getattr(order, field_name)
        if old_value == new_value:
            continue

        setattr(order, field_name, new_value)
        _create_change_log(
            db,
            order_id=order.id,
            field_name=field_name,
            old_value=old_value,
            new_value=new_value,
            changed_by=updated_by,
            changed_by_name=updated_by_name,
        )
        if field_name in ERP_MANAGED_FIELDS:
            _create_erp_sync_record(
                db,
                order_id=order.id,
                sync_type="MANUAL",
                field_name=field_name,
                field_value=new_value,
                sync_status="SUCCESS",
                source_type="MANUAL",
                is_manual_override=1,
                operator_id=updated_by,
            )

    if item_updates is not None:
        if purchase_confirmed_items is not None:
            _update_purchase_confirmed_order_items(purchase_confirmed_items, normalized_items)
        else:
            _replace_order_items(
                db,
                order_id=order.id,
                items=normalized_items,
                operator_id=updated_by,
                operator_name=updated_by_name,
            )

    if updated_by is not None:
        order.updated_by = updated_by

    if "current_status" in update_data and update_data["current_status"] != old_status:
        _create_status_log(
            db,
            order=order,
            from_status=old_status,
            to_status=order.current_status,
            trigger_type="MANUAL",
            trigger_by=updated_by,
            trigger_by_name=updated_by_name,
            trigger_remark="更新订单状态",
        )

    if order.current_status in {"CANCELLED", "VOIDED"} or order.is_cancelled == 1:
        if order.is_cancelled != 1:
            _create_change_log(
                db,
                order_id=order.id,
                field_name="is_cancelled",
                old_value=order.is_cancelled,
                new_value=1,
                changed_by=updated_by,
                changed_by_name=updated_by_name,
            )
            order.is_cancelled = 1
        release_order_factory_preorders(db, order.id)

    if "erp_storage_no" in update_data and update_data["erp_storage_no"]:
        _apply_storage_no_status_flow(
            db,
            order=order,
            operator_id=updated_by,
            operator_name=updated_by_name,
            trigger_type="ERP" if updated_by is None else "MANUAL",
        )
    if "erp_departure_time" in update_data and update_data["erp_departure_time"]:
        _apply_departure_time_status_flow(
            db,
            order=order,
            operator_id=updated_by,
            operator_name=updated_by_name,
            trigger_type="ERP" if updated_by is None else "MANUAL",
        )
    if "erp_warehouse_arrival_time" in update_data and update_data["erp_warehouse_arrival_time"]:
        _apply_warehouse_arrival_time_status_flow(
            db,
            order=order,
            operator_id=updated_by,
            operator_name=updated_by_name,
            trigger_type="ERP" if updated_by is None else "MANUAL",
        )

    if order.factory_preorder_id is not None:
        sync_factory_preorder_from_child_order(
            db,
            order.id,
            operator_id=updated_by,
            operator_name=updated_by_name,
        )

    db.commit()
    db.refresh(order)
    return hydrate_order_item_summary(db, order)


def sync_order_erp_fields(
    db: Session,
    order_id: int,
    payload: OrderErpSyncRequest,
    *,
    ignore_manual_override: bool = False,
) -> Order | None:
    order = get_order_by_id(db, order_id)
    if order is None:
        return None

    sync_data = payload.model_dump(
        exclude={"sync_type", "source_type", "operator_id", "operator_name"},
        exclude_unset=True,
    )

    if not sync_data:
        return ensure_local_order_erp_fields(
            db,
            order_id,
            force=True,
            trigger_type="MANUAL",
            operator_id=payload.operator_id,
            operator_name=payload.operator_name,
            ignore_manual_override=True,
        )

    for field_name, new_value in sync_data.items():
        if field_name not in ERP_MANAGED_FIELDS:
            continue

        if not ignore_manual_override and _has_manual_override(db, order.id, field_name):
            _create_erp_sync_record(
                db,
                order_id=order.id,
                sync_type=payload.sync_type,
                field_name=field_name,
                field_value=new_value,
                sync_status="IGNORED",
                source_type=payload.source_type,
                is_manual_override=0,
                operator_id=payload.operator_id,
                error_message="字段已被人工补录锁定，忽略ERP同步覆盖",
            )
            continue

        old_value = getattr(order, field_name)
        if old_value != new_value:
            setattr(order, field_name, new_value)
            _create_change_log(
                db,
                order_id=order.id,
                field_name=field_name,
                old_value=old_value,
                new_value=new_value,
                changed_by=payload.operator_id,
                changed_by_name=payload.operator_name,
            )

        _create_erp_sync_record(
            db,
            order_id=order.id,
            sync_type=payload.sync_type,
            field_name=field_name,
            field_value=new_value,
            sync_status="SUCCESS",
            source_type=payload.source_type,
            is_manual_override=0,
            operator_id=payload.operator_id,
        )

    if payload.operator_id is not None:
        order.updated_by = payload.operator_id

    _apply_storage_no_status_flow(
        db,
        order=order,
        operator_id=payload.operator_id,
        operator_name=payload.operator_name,
        trigger_type=payload.source_type,
    )
    _apply_departure_time_status_flow(
        db,
        order=order,
        operator_id=payload.operator_id,
        operator_name=payload.operator_name,
        trigger_type=payload.source_type,
    )
    _apply_warehouse_arrival_time_status_flow(
        db,
        order=order,
        operator_id=payload.operator_id,
        operator_name=payload.operator_name,
        trigger_type=payload.source_type,
    )

    db.commit()
    db.refresh(order)
    return order


def ensure_local_order_erp_fields(
    db: Session,
    order_id: int,
    *,
    force: bool = False,
    trigger_type: str = "AUTO",
    operator_id: int | None = None,
    operator_name: str | None = None,
    ignore_manual_override: bool = False,
    transit_config: SystemApiConfig | None = None,
) -> Order | None:
    order = get_order_by_id(db, order_id)
    if order is None:
        return None
    started_at = datetime.now()
    # Scheduled transit sync now targets both ARRIVED_DOMESTIC_WAREHOUSE and OVERSEAS_SHIPPED.
    # Scheduled transit sync should also cover orders that are already overseas shipped.
    is_manual_sync = trigger_type == "MANUAL" or order.current_status in TRANSIT_SYNC_AUTO_STATUSES

    def log_skipped(message: str):
        if trigger_type == "AUTO":
            return
        _create_transit_sync_log(
            db,
            config_id=None,
            order=order,
            provider_code=None,
            provider_name=None,
            tracking_no=None,
            erp_shipping_no=None,
            trigger_type=trigger_type,
            sync_status="SKIPPED",
            message=message,
            source_payload=None,
            operator_id=operator_id,
            operator_name=operator_name,
            started_at=started_at,
        )
        db.commit()

    if not is_manual_sync and order.current_status not in TRANSIT_SYNC_AUTO_STATUSES:
        log_skipped("当前订单状态未命中物流中转仓自动同步范围，未执行中转仓同步")
        return order

    first_tracking = _get_tracking_number_for_transit_config(db, order.id, transit_config)
    if first_tracking is None or not (first_tracking.tracking_no or "").strip():
        log_skipped("订单缺少可用于当前中转仓的物流单号，未执行中转仓同步")
        return order

    selected_transit_config = transit_config or _resolve_tracking_transit_config(db, first_tracking) or get_active_transit_warehouse_config(
        db,
        provider_code=None,
        warehouse_region=order.erp_warehouse_region,
    )
    if selected_transit_config is None:
        log_skipped("未找到可用的物流中转仓模板，未执行中转仓同步")
        return order

    interval_minutes = int(selected_transit_config.polling_interval_minutes or 0)
    source_type = _get_transit_source_type(selected_transit_config.provider_code)
    if not force and _has_recent_transit_sync(db, order.id, interval_minutes, selected_transit_config.id):
        log_skipped("距离上次同步时间过近，本次跳过")
        return order

    running_log = _create_transit_sync_log(
        db,
        config_id=selected_transit_config.id,
        order=order,
        provider_code=selected_transit_config.provider_code,
        provider_name=selected_transit_config.provider_name,
        tracking_no=first_tracking.tracking_no,
        erp_shipping_no=None,
        trigger_type=trigger_type,
        sync_status="RUNNING",
        message="\u540c\u6b65\u4e2d",
        source_payload={"tracking_id": first_tracking.id},
        operator_id=operator_id,
        operator_name=operator_name,
        started_at=started_at,
        finish_immediately=False,
    )
    db.commit()

    try:
        if selected_transit_config.provider_code == BEST800_PROVIDER_CODE:
            lookup_result = lookup_best800_tracking(db, selected_transit_config, first_tracking.tracking_no)
        elif selected_transit_config.provider_code == BAOHAN_PROVIDER_CODE:
            lookup_result = lookup_baohan_tracking(selected_transit_config, first_tracking.tracking_no)
        elif selected_transit_config.provider_code == AMYIGO_PROVIDER_CODE:
            lookup_result = lookup_amyigo_tracking(db, selected_transit_config, first_tracking.tracking_no)
        else:
            lookup_result = lookup_mulupost_tracking(selected_transit_config, first_tracking.tracking_no)
    except Exception as exc:  # noqa: BLE001
        _finish_transit_sync_log(
            running_log,
            sync_status="FAILED",
            message=str(exc),
        )
        db.commit()
        return order

    sync_fields = dict(
        erp_shipping_no=lookup_result.shipping_no if lookup_result.matched else None,
        erp_departure_time=_parse_transit_datetime(
            lookup_result.estimated_departure or lookup_result.departure_time
        ) if lookup_result.matched else None,
        erp_expected_arrival_time=_parse_transit_datetime(
            lookup_result.estimated_arrival
        ) if lookup_result.matched else None,
        erp_warehouse_arrival_time=_parse_transit_datetime(
            lookup_result.delivered_time
        ) if lookup_result.matched else None,
        sync_type="AUTO",
        source_type=source_type,
        operator_id=operator_id,
        operator_name=operator_name,
    )
    freight_fee = getattr(lookup_result, "freight_fee", None)
    if lookup_result.matched and freight_fee is not None:
        sync_fields["first_leg_fee_amount"] = freight_fee
    payload = OrderErpSyncRequest(**sync_fields)
    synced_order = sync_order_erp_fields(
        db,
        order.id,
        payload,
        ignore_manual_override=ignore_manual_override,
    )
    sync_message = (
        "同步成功"
        if lookup_result.matched
        else f"\u672a\u5339\u914d\u5230 {selected_transit_config.provider_name or selected_transit_config.provider_code} \u7ed3\u679c\uff0c\u5df2\u6e05\u7a7a\u5bf9\u5e94 ERP \u5b57\u6bb5"
    )
    _finish_transit_sync_log(
        running_log,
        sync_status="SUCCESS" if lookup_result.matched else "NO_MATCH",
        message=sync_message,
        erp_shipping_no=lookup_result.shipping_no if lookup_result.matched else None,
        source_payload={
            "matched": lookup_result.matched,
            "shipping_no": lookup_result.shipping_no,
            "estimated_departure": lookup_result.estimated_departure,
            "departure_time": lookup_result.departure_time,
            "estimated_arrival": lookup_result.estimated_arrival,
            "delivered_time": lookup_result.delivered_time,
            "tracking_events": getattr(lookup_result, "tracking_events", None),
            "shipping_channel": getattr(lookup_result, "shipping_channel", None),
            "freight_fee": freight_fee,
        },
    )
    db.commit()
    if synced_order is not None:
        db.refresh(synced_order)
    return synced_order or order


def sync_order_erp_via_transit_templates(
    db: Session,
    order_id: int,
    *,
    operator_id: int | None = None,
    operator_name: str | None = None,
) -> Order | None:
    order = get_order_by_id(db, order_id)
    if order is None:
        return None

    if order.current_status not in TRANSIT_SYNC_AUTO_STATUSES:
        raise ValueError("TRANSIT_SYNC_STATUS_UNSUPPORTED")

    sync_tracking = _get_tracking_number_for_transit_config(db, order.id)
    selected_transit_config = _resolve_tracking_transit_config(db, sync_tracking)

    if selected_transit_config is None:
        warehouse_region = str(order.erp_warehouse_region or "").strip()
        if not warehouse_region:
            raise ValueError("TRANSIT_SYNC_WAREHOUSE_REGION_REQUIRED")

        transit_configs = _list_matching_transit_configs(
            db,
            warehouse_region=warehouse_region,
            allow_fallback_to_default=False,
        )
        if not transit_configs:
            raise ValueError("TRANSIT_SYNC_CONFIG_NOT_FOUND")
        selected_transit_config = transit_configs[0]

    return ensure_local_order_erp_fields(
        db,
        order.id,
        force=True,
        trigger_type="ERP",
        operator_id=operator_id,
        operator_name=operator_name,
        ignore_manual_override=True,
        transit_config=selected_transit_config,
    ) or order


def apply_order_action(
    db: Session,
    order_id: int,
    action_code: str,
    payload: OrderActionRequest,
) -> Order | None:
    locked_order = db.query(Order).filter(Order.id == order_id).with_for_update().first()
    if locked_order is None:
        return None
    order = hydrate_order_item_summary(db, locked_order)

    action = next(
        (item for item in _get_available_action_dicts(order.current_status) if item["code"] == action_code),
        None,
    )
    if action is None:
        raise ValueError("INVALID_ORDER_ACTION")

    old_status = order.current_status
    new_status = action["to_status"]

    if action_code == "CONFIRM_PURCHASE":
        if not payload.factory_preorder_allocations and not (order.supplier_name or "").strip():
            raise ValueError("SUPPLIER_REQUIRED")
        if order.order_amount is None or float(order.order_amount) <= 0:
            raise ValueError("ORDER_AMOUNT_REQUIRED")
        _assert_order_item_amounts_present(list_order_items(db, order.id))
        if order.purchase_confirm_status != 1:
            purchase_items = list_order_items(db, order.id)
            old_order_quantity = int(order.quantity or 0)
            order.quantity = _apply_purchase_confirmation_quantity_adjustments(
                purchase_items,
                payload.quantity_adjustments,
                operator_id=payload.operator_id,
                operator_name=payload.operator_name,
            )
            if old_order_quantity != int(order.quantity or 0):
                _create_change_log(
                    db,
                    order_id=order.id,
                    field_name="quantity",
                    old_value=old_order_quantity,
                    new_value=order.quantity,
                    changed_by=payload.operator_id,
                    changed_by_name=payload.operator_name,
                )
            old_supplier_name = order.supplier_name
            factory_preorder_id, purchase_source = reserve_order_factory_preorders(
                db,
                order,
                payload.factory_preorder_allocations,
                operator_id=payload.operator_id,
                operator_name=payload.operator_name,
            )
            order.factory_preorder_id = factory_preorder_id
            order.purchase_source = purchase_source
            purchase_confirm_status = _resolve_purchase_confirmation_status(purchase_source)
            if old_supplier_name != order.supplier_name:
                _create_change_log(
                    db,
                    order_id=order.id,
                    field_name="supplier_name",
                    old_value=old_supplier_name,
                    new_value=order.supplier_name,
                    changed_by=payload.operator_id,
                    changed_by_name=payload.operator_name,
                )
            _create_change_log(
                db,
                order_id=order.id,
                field_name="purchase_confirm_status",
                old_value=order.purchase_confirm_status,
                new_value=1,
                changed_by=payload.operator_id,
                changed_by_name=payload.operator_name,
            )
            order.purchase_confirm_status = 1
            if order.current_status != purchase_confirm_status:
                purchase_confirm_old_status = order.current_status
                order.current_status = purchase_confirm_status
                _create_change_log(
                    db,
                    order_id=order.id,
                    field_name="current_status",
                    old_value=purchase_confirm_old_status,
                    new_value=purchase_confirm_status,
                    changed_by=payload.operator_id,
                    changed_by_name=payload.operator_name,
                )
                _create_status_log(
                    db,
                    order=order,
                    from_status=purchase_confirm_old_status,
                    to_status=purchase_confirm_status,
                    trigger_type="ACTION",
                    trigger_by=payload.operator_id,
                    trigger_by_name=payload.operator_name,
                    trigger_remark="采购确认使用工厂备货，跳过排产与生产",
                )
            _apply_default_unpaid_payment_status(
                db,
                order=order,
                new_status=order.current_status,
                operator_id=payload.operator_id,
                operator_name=payload.operator_name,
            )
            create_purchase_confirm_notification(
                db,
                order=order,
                operator_id=payload.operator_id,
                operator_name=payload.operator_name,
            )
        if payload.operator_id is not None:
            order.updated_by = payload.operator_id
        sync_factory_preorder_from_child_order(
            db,
            order.id,
            operator_id=payload.operator_id,
            operator_name=payload.operator_name,
        )
        db.commit()
        db.refresh(order)
        return order

    if action_code in {"START_SCHEDULING", "MARK_READY_STOCK_DIRECT"} and order.purchase_confirm_status != 1:
        raise ValueError("PURCHASE_CONFIRM_REQUIRED")

    if action_code in {"MARK_FACTORY_SHIPPED", "MARK_READY_STOCK_DIRECT"} and not _has_tracking_numbers(db, order.id):
        raise ValueError("TRACKING_NO_REQUIRED")

    if action_code == "MARK_OVERSEAS_SHIPPED" and not _is_local_region(order.erp_warehouse_region):
        raise ValueError("INVALID_ORDER_ACTION")

    if action_code == "REQUEST_VOID" and not (payload.remark or "").strip():
        raise ValueError("VOID_REASON_REQUIRED")

    if action_code == "CONFIRM_OVERSEAS_WAREHOUSE_RECEIPT":
        receipt_items = list_order_items(db, order.id)
        old_order_quantity = int(order.quantity or 0)
        old_order_amount = order.order_amount
        _apply_overseas_warehouse_receipts(receipt_items, payload.warehouse_receipts)
        apply_factory_preorder_warehouse_receipts(db, receipt_items)
        _attach_order_item_summary(order, receipt_items, fallback_order_amount=order.order_amount)
        if old_order_quantity != int(order.quantity or 0):
            _create_change_log(
                db,
                order_id=order.id,
                field_name="quantity",
                old_value=old_order_quantity,
                new_value=order.quantity,
                changed_by=payload.operator_id,
                changed_by_name=payload.operator_name,
            )
        if old_order_amount != order.order_amount:
            _create_change_log(
                db,
                order_id=order.id,
                field_name="order_amount",
                old_value=old_order_amount,
                new_value=order.order_amount,
                changed_by=payload.operator_id,
                changed_by_name=payload.operator_name,
            )

    if old_status != new_status:
        order.current_status = new_status
        _create_change_log(
            db,
            order_id=order.id,
            field_name="current_status",
            old_value=old_status,
            new_value=new_status,
            changed_by=payload.operator_id,
            changed_by_name=payload.operator_name,
        )

    _apply_default_unpaid_payment_status(
        db,
        order=order,
        new_status=new_status,
        operator_id=payload.operator_id,
        operator_name=payload.operator_name,
    )

    if new_status in {"CANCELLED", "VOIDED"}:
        if order.is_cancelled != 1:
            _create_change_log(
                db,
                order_id=order.id,
                field_name="is_cancelled",
                old_value=order.is_cancelled,
                new_value=1,
                changed_by=payload.operator_id,
                changed_by_name=payload.operator_name,
            )
        order.is_cancelled = 1

    if action_code in {"CANCEL_ORDER", "REQUEST_VOID", "VOID_ORDER"}:
        if payload.remark and payload.remark != order.cancel_reason:
            _create_change_log(
                db,
                order_id=order.id,
                field_name="cancel_reason",
                old_value=order.cancel_reason,
                new_value=payload.remark,
                changed_by=payload.operator_id,
                changed_by_name=payload.operator_name,
            )
            order.cancel_reason = payload.remark

    if action_code in {"CANCEL_ORDER", "VOID_ORDER"}:
        release_order_factory_preorders(db, order.id)

    if payload.operator_id is not None:
        order.updated_by = payload.operator_id

    _create_status_log(
        db,
        order=order,
        from_status=old_status,
        to_status=new_status,
        trigger_type="ACTION",
        trigger_by=payload.operator_id,
        trigger_by_name=payload.operator_name,
        trigger_remark=action["label"] if not payload.remark else f'{action["label"]}: {payload.remark}',
    )

    if action_code == "MARK_OVERSEAS_ARRIVED":
        _apply_storage_no_status_flow(
            db,
            order=order,
            operator_id=payload.operator_id,
            operator_name=payload.operator_name,
            trigger_type="ACTION",
        )

    sync_factory_preorder_from_child_order(
        db,
        order.id,
        operator_id=payload.operator_id,
        operator_name=payload.operator_name,
    )

    db.commit()
    db.refresh(order)
    return order
