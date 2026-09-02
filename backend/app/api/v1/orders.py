from datetime import date, datetime, timedelta
from io import BytesIO

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, Query, UploadFile, status
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.core.auth import get_current_user, get_user_role_codes, require_roles, user_has_any_role
from app.core.database import SessionLocal, get_db
from app.models.user import User
from app.models.factory_preorder import FactoryPreorder
from app.schemas.file_attachment import FileAttachmentItem, FileAttachmentListResponse
from app.schemas.order import (
    BatchOrderCreateRequest,
    BatchOrderCreateResponse,
    DuplicateOrderCheckResponse,
    DuplicateOrderItem,
    OrderActionListResponse,
    OrderActionRequest,
    OrderChangeLogItem,
    OrderCreateRequest,
    OrderDetailResponse,
    OrderErpSyncRequest,
    OrderImportParseResponse,
    OrderItemResponse,
    OrderListResponse,
    OrderLogsResponse,
    OrderStatusLogItem,
    OrderSummary,
    OrderTrackingCreateRequest,
    OrderTrackingLogItem,
    OrderTrackingItem,
    OrderTrackingListResponse,
    OrderTrackingUpdateRequest,
    OrderUpdateRequest,
)
from app.services.file_service import (
    ORDER_SCREENSHOT_TYPE,
    ORDER_TRANSFER_SCREENSHOT_TYPE,
    delete_order_attachment,
    get_order_attachment,
    get_order_transfer_screenshot,
    list_order_attachments,
    list_order_files,
    list_order_transfer_screenshots,
    save_order_attachment,
    save_order_transfer_screenshot,
)
from app.services.factory_preorder_service import list_order_factory_preorder_allocations
from app.services.factory_preorder_service import get_order_factory_preorder_context
from app.services.factory_preorder_service import validate_factory_preorder_order_request
from app.services.order_service import (
    apply_order_action,
    can_manage_order_payment_status,
    create_order,
    create_orders_batch,
    create_order_tracking_number,
    ensure_local_order_erp_fields,
    find_duplicate_orders,
    build_order_import_template,
    get_order_by_id,
    get_order_logs,
    get_prefetched_order_items,
    get_order_tracking_number_by_id,
    list_matching_transit_template_names,
    list_order_actions,
    list_order_items,
    list_order_tracking_numbers,
    list_orders,
    parse_order_import_items,
    sync_order_erp_fields,
    sync_order_erp_via_transit_templates,
    sync_order_tracking_number,
    update_order,
    update_order_tracking_number,
)
from app.services.product_catalog_service import list_product_catalog_items_by_inventory
from app.services.user_data_permission_service import (
    filter_product_items_for_user,
    filter_order_items_for_user,
    user_can_view_order,
    user_can_access_factory_preorder,
)


router = APIRouter()

USER_EDITABLE_FIELDS = {
    "order_date",
    "product_name",
    "product_code",
    "goods_name",
    "quantity",
    "color",
    "country",
    "erp_warehouse_region",
    "remark",
    "items",
}
USER_HIDDEN_FIELDS = {
    "supplier_name",
    "order_amount",
    "first_leg_fee_amount",
    "domestic_sea_fee",
    "domestic_land_fee",
    "domestic_fee_unit_price",
    "payment_status",
    "factory_preorder_id",
    "factory_preorder_no",
    "purchase_source",
    "erp_shipping_no",
    "erp_departure_time",
    "erp_storage_no",
}


def _is_admin(user: User) -> bool:
    return user_has_any_role(user, "admin")


def _is_purchaser(user: User) -> bool:
    return user_has_any_role(user, "purchaser")


def _is_user(user: User) -> bool:
    return "user" in get_user_role_codes(user)


def _normalize_sku_lookup(value) -> str:
    return str(value or "").strip().replace(" ", "").lower()


def _can_view_order(user: User, order) -> bool:
    if _is_admin(user) or _is_purchaser(user):
        return True
    return order.submit_user_id == user.id


def _get_order_for_user_or_404(db: Session, order_id: int, user: User, *, hydrate_items: bool = False):
    order = _get_order_or_404(db, order_id, hydrate_items=hydrate_items)
    items = get_prefetched_order_items(order) if hydrate_items else None
    if not user_can_view_order(db, user, order, items=items):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")
    return order


def _assert_can_access_order_item_payload(
    db: Session,
    user: User,
    *,
    country: str,
    erp_warehouse_region: str,
    erp_warehouse_address: str | None,
    product_code: str,
    color: str,
) -> None:
    location_products = list_product_catalog_items_by_inventory(
        db,
        country=country,
        warehouse_region=erp_warehouse_region,
        warehouse_address=erp_warehouse_address,
    )
    product_exists_in_location = any(
        _normalize_sku_lookup(item.product_code) == _normalize_sku_lookup(product_code)
        and _normalize_sku_lookup(item.color) == _normalize_sku_lookup(color)
        for item in location_products
    )
    if not product_exists_in_location:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="SKU permission denied")

    authorized_products = filter_product_items_for_user(
        db,
        user,
        location_products,
        country=country,
        warehouse_region=erp_warehouse_region,
        warehouse_address=erp_warehouse_address,
    )
    can_access = any(
        _normalize_sku_lookup(item.product_code) == _normalize_sku_lookup(product_code)
        and _normalize_sku_lookup(item.color) == _normalize_sku_lookup(color)
        for item in authorized_products
    )
    if not can_access:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="SKU permission denied")


def _assert_factory_preorder_location_contains_items(
    db: Session,
    *,
    country: str,
    erp_warehouse_region: str,
    erp_warehouse_address: str | None,
    items,
) -> None:
    location_products = list_product_catalog_items_by_inventory(
        db,
        country=country,
        warehouse_region=erp_warehouse_region,
        warehouse_address=erp_warehouse_address,
    )
    available_keys = {
        (_normalize_sku_lookup(item.product_code), _normalize_sku_lookup(item.color))
        for item in location_products
    }
    requested_keys = {
        (
            _normalize_sku_lookup(item.get("product_code") if isinstance(item, dict) else item.product_code),
            _normalize_sku_lookup(item.get("color") if isinstance(item, dict) else item.color),
        )
        for item in items
    }
    if not requested_keys or not requested_keys.issubset(available_keys):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="所选国家/仓区不包含当前备货单的全部 SKU",
        )

def _assert_can_access_update_payload(db: Session, user: User, payload: OrderUpdateRequest, order) -> None:
    update_data = payload.model_dump(exclude_unset=True)
    country = update_data.get("country", order.country)
    erp_warehouse_region = update_data.get("erp_warehouse_region", order.erp_warehouse_region)
    erp_warehouse_address = update_data.get("erp_warehouse_address", order.erp_warehouse_address)

    if "items" in update_data and update_data["items"] is not None:
        for item in update_data["items"]:
            _assert_can_access_order_item_payload(
                db,
                user,
                country=country,
                erp_warehouse_region=erp_warehouse_region,
                erp_warehouse_address=erp_warehouse_address,
                product_code=item["product_code"] if isinstance(item, dict) else item.product_code,
                color=item["color"] if isinstance(item, dict) else item.color,
            )
        return

    product_code = update_data.get("product_code", order.product_code)
    color = update_data.get("color", order.color)
    if any(
        field_name in update_data
        for field_name in (
            "country",
            "erp_warehouse_region",
            "erp_warehouse_address",
            "product_code",
            "color",
        )
    ):
        _assert_can_access_order_item_payload(
            db,
            user,
            country=country,
            erp_warehouse_region=erp_warehouse_region,
            erp_warehouse_address=erp_warehouse_address,
            product_code=product_code,
            color=color,
        )


def _assert_can_access_create_payload(db: Session, user: User, payload: OrderCreateRequest) -> None:
    _assert_can_access_order_item_payload(
        db,
        user,
        country=payload.country,
        erp_warehouse_region=payload.erp_warehouse_region,
        erp_warehouse_address=payload.erp_warehouse_address,
        product_code=payload.product_code,
        color=payload.color,
    )


def _assert_can_access_batch_payload(db: Session, user: User, payload: BatchOrderCreateRequest) -> None:
    if payload.factory_preorder_request_id is not None:
        if not user_can_access_factory_preorder(
            db,
            user,
            payload.factory_preorder_request_id,
            country=payload.country,
            requested_items=payload.items,
        ):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="备货单不在当前用户的数据权限范围内")
        try:
            validate_factory_preorder_order_request(
                db,
                payload.factory_preorder_request_id,
                payload.country,
                payload.items,
            )
        except ValueError as exc:
            detail = {
                "PREORDER_REQUEST_NOT_FOUND": "备货单不存在",
                "PREORDER_REQUEST_NOT_ACTIVE": "备货单当前不可申请",
                "PREORDER_REQUEST_COUNTRY_MISMATCH": "订单国家与备货单限制国家不一致",
                "PREORDER_REQUEST_SKU_MISMATCH": "订单商品与备货单商品不一致",
                "PREORDER_REQUEST_QUANTITY_EXCEEDS_AVAILABLE": "申请数量超过备货单可用现货量",
            }.get(str(exc), "备货单申请校验失败")
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=detail) from exc
        _assert_factory_preorder_location_contains_items(
            db,
            country=payload.country,
            erp_warehouse_region=payload.erp_warehouse_region,
            erp_warehouse_address=payload.erp_warehouse_address,
            items=payload.items,
        )
        return

    for item in payload.items:
        _assert_can_access_order_item_payload(
            db,
            user,
            country=payload.country,
            erp_warehouse_region=payload.erp_warehouse_region,
            erp_warehouse_address=payload.erp_warehouse_address,
            product_code=item.product_code,
            color=item.color,
        )


def _assert_can_edit_order(user: User, order):
    if _is_admin(user) or _is_purchaser(user):
        return
    if order.submit_user_id != user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Permission denied")
    if order.purchase_confirm_status != 0:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="采购确认后用户不可修改订单")
    if order.is_cancelled == 1 or order.current_status in {"CANCELLED", "VOIDED"}:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="已取消订单不可修改")


def _assert_can_manage_tracking(order):
    if order.purchase_confirm_status != 1:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="请先完成采购确认，再新增或修改物流单号")


def _can_user_edit_order(user: User, order) -> bool:
    if _is_admin(user) or _is_purchaser(user):
        return order.current_status not in {"CANCELLED", "VOIDED"}
    return (
        order.submit_user_id == user.id
        and order.purchase_confirm_status == 0
        and order.is_cancelled == 0
        and order.current_status not in {"CANCELLED", "VOIDED"}
    )


def _assert_can_manage_payment(db: Session, user: User, order):
    if not (_is_admin(user) or _is_purchaser(user)):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Permission denied")
    if order.is_cancelled == 1 or order.current_status == "CANCELLED":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Cancelled orders cannot update payment info")
    if not can_manage_order_payment_status(order):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Only orders after purchase confirmation can update payment info")


def _sanitize_order_detail_payload(payload: dict, user: User) -> dict:
    if _is_admin(user) or _is_purchaser(user):
        return payload
    sanitized = payload.copy()
    for field_name in USER_HIDDEN_FIELDS:
        sanitized[field_name] = None
    sanitized["transfer_screenshot_files"] = []
    sanitized["factory_preorder_allocations"] = []
    sanitized["factory_preorder_context"] = None
    return sanitized


def _normalize_create_payload(payload: OrderCreateRequest, user: User) -> OrderCreateRequest:
    if _is_admin(user) or _is_purchaser(user):
        return payload
    data = payload.model_dump()
    data["submit_user_id"] = user.id
    data["submit_user_name"] = user.real_name or user.username
    data["supplier_name"] = None
    data["first_leg_fee_amount"] = None
    data["order_amount"] = None
    data["purchase_confirm_status"] = 0
    data["factory_ship_date"] = None
    data["domestic_shipping_status"] = None
    data["domestic_sea_fee"] = None
    data["domestic_land_fee"] = None
    data["domestic_fee_unit_price"] = None
    data["domestic_logistics_company"] = None
    data["erp_shipping_no"] = None
    data["erp_departure_time"] = None
    data["erp_expected_arrival_time"] = None
    data["erp_warehouse_arrival_time"] = None
    data["erp_storage_no"] = None
    data["payment_status"] = None
    data["is_cancelled"] = 0
    data["cancel_reason"] = None
    data["created_by"] = user.id
    return OrderCreateRequest(**data)


def _normalize_batch_create_payload(payload: BatchOrderCreateRequest, user: User) -> BatchOrderCreateRequest:
    if _is_admin(user) or _is_purchaser(user):
        return payload
    data = payload.model_dump()
    data["submit_user_id"] = user.id
    data["submit_user_name"] = user.real_name or user.username
    data["supplier_name"] = None
    data["first_leg_fee_amount"] = None
    data["purchase_confirm_status"] = 0
    data["factory_ship_date"] = None
    data["domestic_shipping_status"] = None
    data["domestic_sea_fee"] = None
    data["domestic_land_fee"] = None
    data["domestic_fee_unit_price"] = None
    data["domestic_logistics_company"] = None
    data["erp_shipping_no"] = None
    data["erp_departure_time"] = None
    data["erp_expected_arrival_time"] = None
    data["erp_warehouse_arrival_time"] = None
    data["erp_storage_no"] = None
    data["payment_status"] = None
    data["is_cancelled"] = 0
    data["cancel_reason"] = None
    data["created_by"] = user.id
    data["items"] = [
        {
            **item,
            "order_amount": None,
        }
        for item in data["items"]
    ]
    return BatchOrderCreateRequest(**data)


def _normalize_update_payload(db: Session, payload: OrderUpdateRequest, user: User, order) -> OrderUpdateRequest:
    update_data = payload.model_dump(exclude_unset=True)
    if "payment_status" in update_data:
        _assert_can_manage_payment(db, user, order)
    _assert_can_access_update_payload(db, user, payload, order)
    if _is_admin(user) or _is_purchaser(user):
        update_data["updated_by"] = user.id
        update_data["updated_by_name"] = user.real_name or user.username
        return OrderUpdateRequest(**update_data)

    _assert_can_edit_order(user, order)
    disallowed_fields = [
        field_name
        for field_name in update_data
        if field_name not in USER_EDITABLE_FIELDS and field_name not in {"updated_by", "updated_by_name"}
    ]
    if disallowed_fields:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="当前角色不能修改这些字段")
    update_data["updated_by"] = user.id
    update_data["updated_by_name"] = user.real_name or user.username
    return OrderUpdateRequest(**update_data)


def _get_order_or_404(db: Session, order_id: int, *, hydrate_items: bool = False):
    order = get_order_by_id(db, order_id, hydrate_items=hydrate_items)
    if order is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")
    return order


def _get_visible_order_actions(order, user: User):
    items = list_order_actions(order)
    if _is_admin(user):
        return [
            item
            for item in items
            if item.code != "REQUEST_VOID" and order.current_status not in {"CANCELLED", "VOIDED"}
        ]
    if _is_purchaser(user):
        return [
            item
            for item in items
            if item.code != "VOID_ORDER" and order.current_status not in {"CANCELLED", "VOIDED", "VOID_REQUESTED"}
        ]
    if not _can_user_edit_order(user, order):
        return []
    return [item for item in items if item.code == "CANCEL_ORDER"]


def _build_order_detail_response(db: Session, order, user: User) -> OrderDetailResponse:
    payload = OrderDetailResponse.model_validate(order).model_dump()
    prefetched_order_items = get_prefetched_order_items(order)
    order_items = prefetched_order_items if prefetched_order_items is not None else list_order_items(db, order.id)
    order_items = filter_order_items_for_user(db, user, order, order_items)
    attachments = list_order_files(db, order.id)
    payload["matched_transit_template_names"] = list_matching_transit_template_names(
        db,
        warehouse_region=getattr(order, "erp_warehouse_region", None),
        allow_fallback_to_default=False,
    )
    payload["screenshot_files"] = [
        FileAttachmentItem.model_validate(item)
        for item in attachments
        if item.file_type == ORDER_SCREENSHOT_TYPE
    ]
    payload["transfer_screenshot_files"] = [
        FileAttachmentItem.model_validate(item)
        for item in attachments
        if item.file_type == ORDER_TRANSFER_SCREENSHOT_TYPE
    ]
    payload["order_items"] = [
        OrderItemResponse.model_validate(item)
        for item in order_items
    ]
    payload["tracking_numbers"] = [
        OrderTrackingItem.model_validate(item)
        for item in list_order_tracking_numbers(db, order.id)
    ]
    payload["available_actions"] = _get_visible_order_actions(order, user)
    payload["factory_preorder_allocations"] = [
        item.model_dump() for item in list_order_factory_preorder_allocations(db, order.id)
    ] if (_is_admin(user) or _is_purchaser(user)) else []
    payload["factory_preorder_context"] = (
        get_order_factory_preorder_context(db, order.id)
        if (_is_admin(user) or _is_purchaser(user))
        else None
    )
    payload["factory_preorder_no"] = (
        payload["factory_preorder_context"].get("preorder_no")
        if payload["factory_preorder_context"]
        else None
    )
    return OrderDetailResponse(**_sanitize_order_detail_payload(payload, user))


def _run_local_erp_sync_background(
    order_id: int,
    *,
    force: bool,
    trigger_type: str,
    operator_id: int | None,
    operator_name: str | None,
    ignore_manual_override: bool = False,
):
    db = SessionLocal()
    try:
        ensure_local_order_erp_fields(
            db,
            order_id,
            force=force,
            trigger_type=trigger_type,
            operator_id=operator_id,
            operator_name=operator_name,
            ignore_manual_override=ignore_manual_override,
        )
    finally:
        db.close()


@router.get("/duplicate-check", response_model=DuplicateOrderCheckResponse)
def check_duplicate_orders(
    product_code: str = Query(..., min_length=1),
    color: str = Query(..., min_length=1),
    country: str = Query(..., min_length=1),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    items, total = find_duplicate_orders(
        db,
        user=user,
        product_code=product_code.strip(),
        color=color.strip(),
        country=country.strip(),
    )
    return DuplicateOrderCheckResponse(
        has_duplicates=total > 0,
        total=total,
        items=[DuplicateOrderItem.model_validate(item) for item in items],
    )


@router.get("/import-template")
def download_order_import_template(
    country: str = Query(..., min_length=1),
    erp_warehouse_region: str = Query(..., min_length=1),
    erp_warehouse_address: str = Query(..., min_length=1),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    content = build_order_import_template(
        db,
        country=country.strip(),
        warehouse_region=erp_warehouse_region.strip(),
        warehouse_address=erp_warehouse_address.strip(),
        user=user,
    )
    headers = {
        "Content-Disposition": 'attachment; filename="order-import-template.xlsx"',
    }
    return StreamingResponse(
        BytesIO(content),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers=headers,
    )


@router.post("/import", response_model=OrderImportParseResponse)
async def import_order_items_from_excel(
    country: str = Form(...),
    erp_warehouse_region: str = Form(...),
    erp_warehouse_address: str = Form(...),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    content = await file.read()
    try:
        return parse_order_import_items(
            db,
            file_name=file.filename or "",
            content=content,
            country=country.strip(),
            warehouse_region=erp_warehouse_region.strip(),
            warehouse_address=erp_warehouse_address.strip(),
            can_manage_amount=_is_admin(user) or _is_purchaser(user),
            user=user,
        )
    except ValueError as exc:
        error_key = str(exc)
        if error_key == "UNSUPPORTED_IMPORT_FILE":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Only .xlsx files are supported",
            ) from exc
        if error_key == "INVALID_IMPORT_FILE":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="The import file could not be parsed",
            ) from exc
        raise


@router.get("", response_model=OrderListResponse)
def get_orders(
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=100),
    keyword: str | None = Query(None),
    current_status: str | None = Query(None),
    current_statuses: str | None = Query(None),
    purchase_confirm_status: int | None = Query(None),
    payment_status: str | None = Query(None),
    country: str | None = Query(None),
    erp_warehouse_region: str | None = Query(None),
    order_start_date: date | None = Query(None),
    order_end_date: date | None = Query(None),
    submit_user_id: int | None = Query(None),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    if order_start_date and order_end_date and order_start_date > order_end_date:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="开始日期不能大于结束日期")

    items, total = list_orders(
        db=db,
        page=page,
        page_size=page_size,
        keyword=keyword,
        current_status=current_status,
        current_statuses=[item.strip() for item in str(current_statuses or "").split(",") if item.strip()] if current_statuses else None,
        purchase_confirm_status=purchase_confirm_status,
        payment_status=payment_status,
        country=country,
        erp_warehouse_region=erp_warehouse_region,
        order_start_date=datetime.combine(order_start_date, datetime.min.time()) if order_start_date else None,
        order_end_date=(
            datetime.combine(order_end_date, datetime.min.time()) + timedelta(days=1)
            if order_end_date
            else None
        ),
        submit_user_id=submit_user_id if _is_admin(user) else None,
        visibility_user=user,
    )
    preorder_ids = {
        item.factory_preorder_id for item in items if item.factory_preorder_id is not None
    }
    preorder_no_by_id = {
        preorder.id: preorder.preorder_no
        for preorder in db.query(FactoryPreorder).filter(FactoryPreorder.id.in_(preorder_ids)).all()
    } if preorder_ids and (_is_admin(user) or _is_purchaser(user)) else {}
    response_items = []
    for item in items:
        item_payload = OrderSummary.model_validate(item).model_dump()
        item_payload["factory_preorder_no"] = preorder_no_by_id.get(item.factory_preorder_id)
        response_items.append(
            OrderSummary.model_validate(_sanitize_order_detail_payload(item_payload, user))
        )
    return OrderListResponse(
        items=response_items,
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/{order_id}", response_model=OrderDetailResponse)
def get_order(order_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    order = _get_order_for_user_or_404(db, order_id, user, hydrate_items=True)
    return _build_order_detail_response(db, order, user)


@router.get("/{order_id}/logs", response_model=OrderLogsResponse)
def get_order_logs_api(
    order_id: int,
    status_page: int = Query(1, ge=1),
    status_page_size: int = Query(5, ge=1, le=50),
    change_page: int = Query(1, ge=1),
    change_page_size: int = Query(5, ge=1, le=50),
    tracking_page: int = Query(1, ge=1),
    tracking_page_size: int = Query(5, ge=1, le=50),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    _get_order_for_user_or_404(db, order_id, user)
    (status_logs, status_total), (change_logs, change_total), (tracking_logs, tracking_total) = get_order_logs(
        db,
        order_id,
        status_page=status_page,
        status_page_size=status_page_size,
        change_page=change_page,
        change_page_size=change_page_size,
        tracking_page=tracking_page,
        tracking_page_size=tracking_page_size,
    )
    return OrderLogsResponse(
        status_logs=[OrderStatusLogItem.model_validate(item) for item in status_logs],
        status_logs_total=status_total,
        status_logs_page=status_page,
        status_logs_page_size=status_page_size,
        change_logs=[OrderChangeLogItem.model_validate(item) for item in change_logs],
        change_logs_total=change_total,
        change_logs_page=change_page,
        change_logs_page_size=change_page_size,
        tracking_logs=[OrderTrackingLogItem.model_validate(item) for item in tracking_logs],
        tracking_logs_total=tracking_total,
        tracking_logs_page=tracking_page,
        tracking_logs_page_size=tracking_page_size,
    )


@router.get("/{order_id}/actions", response_model=OrderActionListResponse)
def get_order_actions(order_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    order = _get_order_for_user_or_404(db, order_id, user)
    return OrderActionListResponse(items=_get_visible_order_actions(order, user))


@router.post("/{order_id}/actions/{action_code}", response_model=OrderDetailResponse)
def apply_order_action_api(
    order_id: int,
    action_code: str,
    payload: OrderActionRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    order = _get_order_for_user_or_404(db, order_id, user)
    if action_code == "VOID_ORDER":
        if not _is_admin(user):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only admin can void orders")
    elif action_code == "REQUEST_VOID":
        if not _is_purchaser(user):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only purchaser can request order void")
        if not (payload.remark or "").strip():
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="请填写作废原因")
    elif action_code == "CANCEL_ORDER":
        _assert_can_edit_order(user, order)
    elif not (_is_admin(user) or _is_purchaser(user)):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Permission denied")

    normalized_payload = OrderActionRequest(
        operator_id=user.id,
        operator_name=user.real_name or user.username,
        remark=payload.remark,
        factory_preorder_allocations=payload.factory_preorder_allocations,
        quantity_adjustments=payload.quantity_adjustments,
        warehouse_receipts=payload.warehouse_receipts,
    )
    try:
        order = apply_order_action(db, order_id, action_code, normalized_payload)
    except ValueError as exc:
        db.rollback()
        detail = "Invalid order action"
        if str(exc) == "PURCHASE_CONFIRM_REQUIRED":
            detail = "请先完成采购确认，再进入排产或标记现货直发"
        elif str(exc) == "SUPPLIER_REQUIRED":
            detail = "采购确认前请先填写供应商/工厂"
        elif str(exc) == "ORDER_AMOUNT_REQUIRED":
            detail = "采购确认前请先填写订单金额"
        elif str(exc) == "ORDER_ITEM_AMOUNT_REQUIRED":
            detail = "采购确认前请填写每个商品的产品总金额"
        elif str(exc) == "FIRST_LEG_FEE_AMOUNT_REQUIRED":
            detail = "采购确认前请先填写头层费用金额"
        elif str(exc) == "TRACKING_NO_REQUIRED":
            detail = "还未填写物流单号，请先新增物流单号"
        elif str(exc) == "VOID_REASON_REQUIRED":
            detail = "请填写作废原因"
        elif str(exc) == "PREORDER_AVAILABLE_NOT_ENOUGH":
            detail = "工厂备货可分配数量不足，请刷新后重新选择"
        elif str(exc) == "AVAILABLE_EXCEEDS_PLANNED_BALANCE":
            detail = "填写的工厂现货超过预付单剩余可备货数量"
        elif str(exc) == "PREORDER_SUPPLIER_MISMATCH":
            detail = "一个业务订单只能使用同一厂家，请勿混合不同厂家的备货单"
        elif str(exc) == "PREORDER_PARENT_MISMATCH":
            detail = "一个业务订单只能绑定一张工厂备货单"
        elif str(exc) == "PREORDER_COUNTRY_MISMATCH":
            detail = "所选工厂备货单与订单国家/地区不一致"
        elif str(exc) == "PREORDER_SKU_MISMATCH":
            detail = "所选工厂备货 SKU 与订单商品不一致"
        elif str(exc) in {"PREORDER_ITEM_NOT_FOUND", "PREORDER_NOT_ACTIVE"}:
            detail = "所选工厂备货记录不存在或已不可用"
        elif str(exc) == "ALLOCATION_EXCEEDS_ORDER_QUANTITY":
            detail = "备货分配数量不能超过订单商品数量"
        elif str(exc) == "DUPLICATE_ORDER_ITEM_ALLOCATION":
            detail = "同一订单商品不能重复分配同一备货来源"
        elif str(exc) == "DUPLICATE_ORDER_ITEM_QUANTITY_ADJUSTMENT":
            detail = "同一订单商品不能重复提交确认数量"
        elif str(exc) == "QUANTITY_CHANGE_REASON_REQUIRED":
            detail = "采购修改订单数量时必须填写修改原因"
        elif str(exc) == "DUPLICATE_WAREHOUSE_RECEIPT_ITEM":
            detail = "同一订单商品不能重复提交入仓数量"
        elif str(exc) == "WAREHOUSE_RECEIPTS_INCOMPLETE":
            detail = "请确认订单内每个商品的海外仓入仓数量"
        elif str(exc) == "ORDER_ITEM_NOT_FOUND":
            detail = "提交的订单商品不存在，请刷新后重试"
        elif str(exc) == "PREORDER_PARENT_CONFLICT":
            detail = "一个业务订单只能引用一个工厂备货父单，请统一选择同一备货单"
        elif str(exc) == "PREORDER_REQUEST_ALLOCATION_REQUIRED":
            detail = "该订单由备货单发起，采购确认时必须使用申请的备货父单"
        elif str(exc) == "PREORDER_REQUEST_PARENT_MISMATCH":
            detail = "所选备货来源与运营申请的父备货单不一致"
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=detail) from exc

    if order is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")

    if action_code in {"MARK_DOMESTIC_WAREHOUSE_ARRIVED", "MARK_OVERSEAS_SHIPPED"}:
        background_tasks.add_task(
            _run_local_erp_sync_background,
            order.id,
            force=True,
            trigger_type="ACTION",
            operator_id=user.id,
            operator_name=user.real_name or user.username,
        )

    return _build_order_detail_response(db, order, user)


@router.get("/{order_id}/tracking-numbers", response_model=OrderTrackingListResponse)
def get_order_tracking_numbers(order_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    _get_order_for_user_or_404(db, order_id, user)
    items = list_order_tracking_numbers(db, order_id)
    return OrderTrackingListResponse(items=[OrderTrackingItem.model_validate(item) for item in items])


@router.post(
    "/{order_id}/tracking-numbers",
    response_model=OrderTrackingItem,
    status_code=status.HTTP_201_CREATED,
)
def create_order_tracking_number_api(
    order_id: int,
    payload: OrderTrackingCreateRequest,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("admin", "purchaser")),
):
    order = _get_order_for_user_or_404(db, order_id, user)
    _assert_can_manage_tracking(order)
    try:
        tracking = create_order_tracking_number(
            db,
            order_id,
            OrderTrackingCreateRequest(
                **payload.model_dump(exclude={"created_by", "created_by_name"}),
                created_by=user.id,
                created_by_name=user.real_name or user.username,
            ),
        )
    except ValueError as exc:
        detail = "创建物流单号失败"
        if str(exc) == "ORDER_CANCELLED_TRACKING_FORBIDDEN":
            detail = "订单已取消或作废，无法新增物流单号"
        elif str(exc) == "DUPLICATE_TRACKING_NO":
            detail = "该物流单号已存在，请勿重复添加"
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=detail) from exc
    if tracking is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")
    return OrderTrackingItem.model_validate(tracking)


@router.put(
    "/{order_id}/tracking-numbers/{tracking_id}",
    response_model=OrderTrackingItem,
)
def update_order_tracking_number_api(
    order_id: int,
    tracking_id: int,
    payload: OrderTrackingUpdateRequest,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("admin", "purchaser")),
):
    order = _get_order_for_user_or_404(db, order_id, user)
    _assert_can_manage_tracking(order)
    tracking = update_order_tracking_number(
        db,
        order_id,
        tracking_id,
        OrderTrackingUpdateRequest(
            **payload.model_dump(exclude={"updated_by", "updated_by_name"}),
            updated_by=user.id,
            updated_by_name=user.real_name or user.username,
        ),
    )
    if tracking is None:
        if get_order_by_id(db, order_id, hydrate_items=False) is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tracking number not found")
    return OrderTrackingItem.model_validate(tracking)


@router.post(
    "/{order_id}/tracking-numbers/{tracking_id}/sync",
    response_model=OrderTrackingItem,
)
def sync_order_tracking_number_api(
    order_id: int,
    tracking_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("admin", "purchaser")),
):
    order = _get_order_for_user_or_404(db, order_id, user)
    _assert_can_manage_tracking(order)
    tracking = get_order_tracking_number_by_id(db, order_id, tracking_id)
    if tracking is None:
        if get_order_by_id(db, order_id, hydrate_items=False) is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tracking number not found")

    try:
        updated = sync_order_tracking_number(
            db,
            order_id,
            tracking_id,
            operator_id=user.id,
            operator_name=user.real_name or user.username,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    return OrderTrackingItem.model_validate(updated)


@router.get("/{order_id}/attachments", response_model=FileAttachmentListResponse)
def get_order_attachments(order_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    _get_order_for_user_or_404(db, order_id, user)
    items = list_order_attachments(db, order_id)
    return FileAttachmentListResponse(items=[FileAttachmentItem.model_validate(item) for item in items])


@router.post("/{order_id}/attachments", response_model=FileAttachmentItem, status_code=status.HTTP_201_CREATED)
def upload_order_attachment(
    order_id: int,
    file: UploadFile = File(...),
    uploaded_by: int | None = Form(None),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    order = _get_order_for_user_or_404(db, order_id, user)
    _assert_can_edit_order(user, order)

    if not (file.content_type or "").startswith("image/"):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Only image uploads are supported")

    attachment = save_order_attachment(db, order_id=order_id, file=file, uploaded_by=user.id)
    return FileAttachmentItem.model_validate(attachment)


@router.get("/{order_id}/transfer-screenshots", response_model=FileAttachmentListResponse)
def get_order_transfer_screenshots_api(
    order_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    _get_order_for_user_or_404(db, order_id, user)
    items = list_order_transfer_screenshots(db, order_id)
    return FileAttachmentListResponse(items=[FileAttachmentItem.model_validate(item) for item in items])


@router.post("/{order_id}/transfer-screenshots", response_model=FileAttachmentItem, status_code=status.HTTP_201_CREATED)
def upload_order_transfer_screenshot_api(
    order_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    order = _get_order_for_user_or_404(db, order_id, user)
    _assert_can_manage_payment(db, user, order)

    if not (file.content_type or "").startswith("image/"):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Only image uploads are supported")

    attachment = save_order_transfer_screenshot(db, order_id=order_id, file=file, uploaded_by=user.id)
    return FileAttachmentItem.model_validate(attachment)


@router.delete("/{order_id}/transfer-screenshots/{attachment_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_order_transfer_screenshot_api(
    order_id: int,
    attachment_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    order = _get_order_for_user_or_404(db, order_id, user)
    _assert_can_manage_payment(db, user, order)

    attachment = get_order_transfer_screenshot(db, order_id, attachment_id)
    if attachment is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Attachment not found")
    delete_order_attachment(db, attachment)


@router.delete("/{order_id}/attachments/{attachment_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_order_attachment_api(
    order_id: int,
    attachment_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    order = _get_order_for_user_or_404(db, order_id, user)
    _assert_can_edit_order(user, order)
    attachment = get_order_attachment(db, order_id, attachment_id)
    if attachment is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Attachment not found")
    delete_order_attachment(db, attachment)


@router.post("", response_model=OrderDetailResponse, status_code=status.HTTP_201_CREATED)
def create_order_api(payload: OrderCreateRequest, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    _assert_can_access_create_payload(db, user, payload)
    try:
        order = create_order(db, _normalize_create_payload(payload, user))
    except ValueError as exc:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="创建订单失败") from exc
    return _build_order_detail_response(db, order, user)


@router.post("/batch", response_model=BatchOrderCreateResponse, status_code=status.HTTP_201_CREATED)
def create_orders_batch_api(
    payload: BatchOrderCreateRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    _assert_can_access_batch_payload(db, user, payload)
    try:
        order = create_orders_batch(db, _normalize_batch_create_payload(payload, user))
    except ValueError as exc:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="创建订单失败") from exc
    return BatchOrderCreateResponse(item=_build_order_detail_response(db, order, user))


@router.put("/{order_id}", response_model=OrderDetailResponse)
def update_order_api(order_id: int, payload: OrderUpdateRequest, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    order_record = _get_order_for_user_or_404(db, order_id, user)
    try:
        order = update_order(db, order_id, _normalize_update_payload(db, payload, user, order_record))
    except ValueError as exc:
        db.rollback()
        detail = "更新订单失败"
        if str(exc) == "INVALID_ORDER_STATUS":
            detail = "订单状态非法，请选择有效的状态值"
        elif str(exc) == "INVALID_ORDER_STATUS_TRANSITION":
            detail = "订单状态流转不合法，禁止越级或非法跳转"
        elif str(exc) == "WAREHOUSE_RECEIPT_ACTION_REQUIRED":
            detail = "请通过“确认海外仓入仓数量”操作推进订单状态"
        elif str(exc) == "PURCHASE_CONFIRMED_ITEM_LOCKED":
            detail = "采购已确认，商品、SKU、颜色和数量不可通过普通编辑修改"
        elif str(exc) == "FACTORY_PREORDER_REQUEST_ITEM_LOCKED":
            detail = "备货申请订单的商品、SKU、颜色和国家不可修改"
        elif str(exc) == "PREORDER_REQUEST_QUANTITY_EXCEEDS_AVAILABLE":
            detail = "申请数量超过备货单当前可发货数量"
        elif str(exc) in {"PREORDER_REQUEST_NOT_FOUND", "PREORDER_REQUEST_NOT_ACTIVE"}:
            detail = "申请的备货单不存在或当前不可用"
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=detail) from exc
    if order is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")
    return _build_order_detail_response(db, order, user)


@router.post("/{order_id}/erp-sync", response_model=OrderDetailResponse)
def sync_order_erp_fields_api(
    order_id: int,
    payload: OrderErpSyncRequest,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("admin", "purchaser")),
):
    _get_order_for_user_or_404(db, order_id, user)
    sync_data = payload.model_dump(
        exclude={"sync_type", "source_type", "operator_id", "operator_name"},
        exclude_unset=True,
    )
    try:
        if not sync_data:
            order = sync_order_erp_via_transit_templates(
                db,
                order_id,
                operator_id=user.id,
                operator_name=user.real_name or user.username,
            )
        else:
            order = sync_order_erp_fields(
                db,
                order_id,
                OrderErpSyncRequest(
                    **payload.model_dump(exclude={"operator_id", "operator_name"}, exclude_unset=True),
                    operator_id=user.id,
                    operator_name=user.real_name or user.username,
                ),
                ignore_manual_override=True,
            )
    except ValueError as exc:
        detail = "ERP同步失败"
        if str(exc) == "TRANSIT_SYNC_STATUS_UNSUPPORTED":
            detail = "当前订单状态不支持ERP同步"
        elif str(exc) == "TRANSIT_SYNC_WAREHOUSE_REGION_REQUIRED":
            detail = "订单缺少ERP仓库地区，无法匹配物流中转模板"
        elif str(exc) == "TRANSIT_SYNC_CONFIG_NOT_FOUND":
            detail = "未找到匹配当前ERP仓库地区的物流中转模板"
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=detail) from exc
    if order is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")
    return _build_order_detail_response(db, order, user)
