from datetime import date, datetime, timedelta

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, Query, UploadFile, status
from sqlalchemy.orm import Session

from app.core.auth import get_current_user, get_user_role_codes, require_roles, user_has_any_role
from app.core.database import SessionLocal, get_db
from app.models.user import User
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
from app.services.order_service import (
    apply_order_action,
    create_order,
    create_orders_batch,
    create_order_tracking_number,
    ensure_local_order_erp_fields,
    find_duplicate_orders,
    get_order_by_id,
    get_order_logs,
    get_prefetched_order_items,
    get_order_tracking_number_by_id,
    list_matching_transit_template_names,
    list_order_actions,
    list_order_items,
    list_order_tracking_numbers,
    list_orders,
    sync_order_erp_fields,
    sync_order_erp_via_transit_templates,
    sync_order_tracking_number,
    update_order,
    update_order_tracking_number,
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
    "domestic_sea_fee",
    "domestic_land_fee",
    "domestic_fee_unit_price",
    "payment_status",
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


def _can_view_order(user: User, order) -> bool:
    if _is_admin(user) or _is_purchaser(user):
        return True
    return order.submit_user_id == user.id


def _get_order_for_user_or_404(db: Session, order_id: int, user: User, *, hydrate_items: bool = False):
    order = _get_order_or_404(db, order_id, hydrate_items=hydrate_items)
    if not _can_view_order(user, order):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")
    return order


def _assert_can_edit_order(user: User, order):
    if _is_admin(user) or _is_purchaser(user):
        return
    if order.submit_user_id != user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Permission denied")
    if order.purchase_confirm_status != 0:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="采购确认后用户不可修改订单")
    if order.is_cancelled == 1 or order.current_status == "CANCELLED":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="已取消订单不可修改")


def _assert_can_manage_tracking(order):
    if order.purchase_confirm_status != 1:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="请先完成采购确认，再新增或修改物流单号")


def _can_user_edit_order(user: User, order) -> bool:
    if _is_admin(user) or _is_purchaser(user):
        return order.current_status != "CANCELLED"
    return (
        order.submit_user_id == user.id
        and order.purchase_confirm_status == 0
        and order.is_cancelled == 0
        and order.current_status != "CANCELLED"
    )


def _assert_can_manage_payment(user: User, order):
    if not (_is_admin(user) or _is_purchaser(user)):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Permission denied")
    if order.is_cancelled == 1 or order.current_status == "CANCELLED":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Cancelled orders cannot update payment info")
    is_cross_border = "跨境" in str(order.erp_warehouse_region or "")
    can_manage_payment = (
        (is_cross_border and order.current_status == "ARRIVED_DOMESTIC_WAREHOUSE")
        or ((not is_cross_border) and order.current_status == "DOMESTIC_FINISHED")
    )
    if not can_manage_payment:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Only completed orders can update payment info")


def _sanitize_order_detail_payload(payload: dict, user: User) -> dict:
    if _is_admin(user) or _is_purchaser(user):
        return payload
    sanitized = payload.copy()
    for field_name in USER_HIDDEN_FIELDS:
        sanitized[field_name] = None
    sanitized["transfer_screenshot_files"] = []
    return sanitized


def _normalize_create_payload(payload: OrderCreateRequest, user: User) -> OrderCreateRequest:
    if _is_admin(user) or _is_purchaser(user):
        return payload
    data = payload.model_dump()
    data["submit_user_id"] = user.id
    data["submit_user_name"] = user.real_name or user.username
    data["supplier_name"] = None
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


def _normalize_update_payload(payload: OrderUpdateRequest, user: User, order) -> OrderUpdateRequest:
    update_data = payload.model_dump(exclude_unset=True)
    if "payment_status" in update_data:
        _assert_can_manage_payment(user, order)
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
    if _is_admin(user) or _is_purchaser(user):
        return items
    if not _can_user_edit_order(user, order):
        return []
    return [item for item in items if item.code == "CANCEL_ORDER"]


def _build_order_detail_response(db: Session, order, user: User) -> OrderDetailResponse:
    payload = OrderDetailResponse.model_validate(order).model_dump()
    prefetched_order_items = get_prefetched_order_items(order)
    order_items = prefetched_order_items if prefetched_order_items is not None else list_order_items(db, order.id)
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
        product_code=product_code.strip(),
        color=color.strip(),
        country=country.strip(),
    )
    return DuplicateOrderCheckResponse(
        has_duplicates=total > 0,
        total=total,
        items=[DuplicateOrderItem.model_validate(item) for item in items],
    )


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

    effective_submit_user_id = submit_user_id
    if not (_is_admin(user) or _is_purchaser(user)):
        effective_submit_user_id = user.id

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
        submit_user_id=effective_submit_user_id,
    )
    return OrderListResponse(
        items=[OrderSummary.model_validate(_sanitize_order_detail_payload(OrderSummary.model_validate(item).model_dump(), user)) for item in items],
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
    if action_code == "CANCEL_ORDER":
        _assert_can_edit_order(user, order)
    elif not (_is_admin(user) or _is_purchaser(user)):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Permission denied")

    normalized_payload = OrderActionRequest(
        operator_id=user.id,
        operator_name=user.real_name or user.username,
        remark=payload.remark,
    )
    try:
        order = apply_order_action(db, order_id, action_code, normalized_payload)
    except ValueError as exc:
        detail = "Invalid order action"
        if str(exc) == "PURCHASE_CONFIRM_REQUIRED":
            detail = "请先完成采购确认，再进入排产或标记现货直发"
        elif str(exc) == "SUPPLIER_REQUIRED":
            detail = "采购确认前请先填写供应商/工厂"
        elif str(exc) == "ORDER_AMOUNT_REQUIRED":
            detail = "采购确认前请先填写订单金额"
        elif str(exc) == "TRACKING_NO_REQUIRED":
            detail = "还未填写物流单号，请先新增物流单号"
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
    _assert_can_manage_payment(user, order)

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
    _assert_can_manage_payment(user, order)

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
    order = create_order(db, _normalize_create_payload(payload, user))
    return _build_order_detail_response(db, order, user)


@router.post("/batch", response_model=BatchOrderCreateResponse, status_code=status.HTTP_201_CREATED)
def create_orders_batch_api(
    payload: BatchOrderCreateRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    order = create_orders_batch(db, _normalize_batch_create_payload(payload, user))
    return BatchOrderCreateResponse(item=_build_order_detail_response(db, order, user))


@router.put("/{order_id}", response_model=OrderDetailResponse)
def update_order_api(order_id: int, payload: OrderUpdateRequest, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    order_record = _get_order_for_user_or_404(db, order_id, user)
    order = update_order(db, order_id, _normalize_update_payload(payload, user, order_record))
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
