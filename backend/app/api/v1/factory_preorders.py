from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.orm import Session

from app.core.auth import require_roles, user_has_any_role
from app.core.database import get_db
from app.models.user import User
from app.schemas.factory_preorder import (
    FactoryPreorderCreateRequest,
    FactoryPreorderDetailResponse,
    FactoryPreorderListResponse,
    FactoryPreorderPaymentCreateRequest,
    FactoryPreorderReleaseRequest,
    FactoryPreorderProductionCreateRequest,
    FactoryPreorderStopCreateRequest,
    FactoryPreorderShipmentCreateRequest,
    FactoryPreorderUpdateRequest,
    FactoryPreorderWarehouseOption,
    OrderFactoryPreorderAvailabilityResponse,
)
from app.services.factory_preorder_service import (
    create_factory_preorder,
    create_factory_preorder_shipment,
    delete_factory_preorder,
    get_factory_preorder_detail,
    get_order_factory_preorder_availability,
    list_factory_preorders,
    record_factory_preorder_payment,
    record_factory_preorder_production,
    release_factory_preorder_item,
    stop_factory_preorder_item,
    update_factory_preorder,
)
from app.services.product_catalog_service import list_common_inventory_locations_for_products
from app.services.user_data_permission_service import (
    filter_factory_preorder_items_for_user,
    user_can_access_factory_preorder,
)


router = APIRouter()
factory_preorder_user = require_roles("admin", "purchaser")
factory_preorder_viewer = require_roles("admin", "purchaser", "user")


def _operator_name(user: User) -> str:
    return user.real_name or user.username


def _redact_preorder_financials(result):
    data = result.model_dump()
    for field in (
        "total_amount",
        "adjusted_total_amount",
        "total_paid_amount",
        "prepaid_amount",
        "payment_status",
        "auto_paid",
        "auto_paid_at",
    ):
        data[field] = None
    for item in data.get("items", []):
        item["unit_price"] = None
    return data


def _readonly_preorder_list(result: FactoryPreorderListResponse) -> FactoryPreorderListResponse:
    data = result.model_dump()
    data["items"] = [_redact_preorder_financials(item) for item in result.items]
    return FactoryPreorderListResponse(**data)


def _readonly_preorder_detail(result: FactoryPreorderDetailResponse) -> FactoryPreorderDetailResponse:
    data = _redact_preorder_financials(result)
    for field in ("productions", "stops", "payments", "allocations", "shipments", "child_orders"):
        data[field] = None
    return FactoryPreorderDetailResponse(**data)


def _raise_business_error(exc: ValueError) -> None:
    messages = {
        "DUPLICATE_PREORDER_SKU": "同一备货单内不能重复添加相同 SKU 和颜色",
        "PREORDER_NOT_ACTIVE": "当前备货单状态不允许执行此操作",
        "PREORDER_ITEM_NOT_FOUND": "未找到备货 SKU 明细",
        "PRODUCTION_EXCEEDS_PLANNED": "本次生产完成数量超过剩余待生产数量",
        "STOP_EXCEEDS_PENDING_PRODUCTION": "中止数量超过当前可中止的待生产数量；锁单、现货、生产中或已发货数量不能中止",
        "STOP_REASON_REQUIRED": "请选择或填写中止原因",
        "ALLOCATION_NOT_AVAILABLE": "订单备货锁定已失效或已全部发货",
        "SHIPMENT_EXCEEDS_AVAILABLE": "本次发货数量超过当前可发数量",
        "SHIPMENT_ORDER_CONFLICT": "同一发货批次不能包含不同业务订单",
        "DUPLICATE_SHIPMENT_ITEM": "同一发货批次不能重复提交同一个 SKU/订单分配",
        "ORDER_ID_REQUIRES_ALLOCATION": "订单发货必须选择对应的订单锁定记录",
        "SPOT_ORDER_COUNTRY_REQUIRED": "创建现货订单必须选择国家",
        "SPOT_ORDER_SINGLE_ITEM_REQUIRED": "每次只能为一个 SKU 创建现货订单",
        "AVAILABLE_EXCEEDS_PLANNED_BALANCE": "现货量不能超过下定量扣除订单锁定和已发货后的余额",
        "PREORDER_LINKED_FIELDS_LOCKED": "备货单已关联申请或子订单，不能修改供应商和国家",
        "PREORDER_UPDATE_ITEM_MISMATCH": "提交的 SKU 明细与当前备货单不一致",
        "PREORDER_DELETE_LINKED": "备货单已绑定申请订单、子订单或库存分配，不能删除",
        "PREORDER_DELETE_CHANGED": "备货单已有现货量、生产、付款、发货或状态变更，不能删除",
    }
    raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail=messages.get(str(exc), "工厂备货操作失败"),
    ) from exc


@router.get("", response_model=FactoryPreorderListResponse, response_model_exclude_none=True)
def get_factory_preorders(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    keyword: str | None = Query(default=None),
    supplier_name: str | None = Query(default=None),
    preorder_status: str | None = Query(default=None, alias="status"),
    db: Session = Depends(get_db),
    user: User = Depends(factory_preorder_viewer),
):
    result = list_factory_preorders(
        db,
        page=page,
        page_size=page_size,
        keyword=keyword,
        supplier_name=supplier_name,
        status=preorder_status,
        visibility_user=user,
    )
    if user_has_any_role(user, "admin", "purchaser"):
        return result
    return _readonly_preorder_list(result)


@router.get("/available-for-order/{order_id}", response_model=OrderFactoryPreorderAvailabilityResponse)
def get_available_for_order(
    order_id: int,
    db: Session = Depends(get_db),
    _user: User = Depends(factory_preorder_user),
):
    result = get_order_factory_preorder_availability(db, order_id)
    if result is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")
    return result


@router.get("/{preorder_id}/warehouse-options", response_model=list[FactoryPreorderWarehouseOption])
def get_factory_preorder_warehouse_options(
    preorder_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(factory_preorder_viewer),
):
    if not user_can_access_factory_preorder(db, user, preorder_id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Factory preorder not found")
    result = get_factory_preorder_detail(db, preorder_id)
    if result is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Factory preorder not found")
    items = result.items
    if not user_has_any_role(user, "admin", "purchaser"):
        items = filter_factory_preorder_items_for_user(
            db,
            user,
            country=result.country,
            items=items,
        )
    items = [item for item in items if int(item.available_qty or 0) > 0]
    return list_common_inventory_locations_for_products(db, items, country=result.country)


@router.get("/{preorder_id}", response_model=FactoryPreorderDetailResponse, response_model_exclude_none=True)
def get_factory_preorder(
    preorder_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(factory_preorder_viewer),
):
    if not user_can_access_factory_preorder(db, user, preorder_id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Factory preorder not found")
    result = get_factory_preorder_detail(db, preorder_id)
    if result is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Factory preorder not found")
    if not user_has_any_role(user, "admin", "purchaser"):
        result = result.model_copy(update={
            "items": filter_factory_preorder_items_for_user(
                db,
                user,
                country=result.country,
                items=result.items,
            )
        })
        return _readonly_preorder_detail(result)
    return result


@router.post("", response_model=FactoryPreorderDetailResponse, status_code=status.HTTP_201_CREATED)
def create_preorder(
    payload: FactoryPreorderCreateRequest,
    db: Session = Depends(get_db),
    user: User = Depends(factory_preorder_user),
):
    try:
        return create_factory_preorder(
            db,
            payload,
            operator_id=user.id,
            operator_name=_operator_name(user),
        )
    except ValueError as exc:
        db.rollback()
        _raise_business_error(exc)


@router.put("/{preorder_id}", response_model=FactoryPreorderDetailResponse)
def update_preorder(
    preorder_id: int,
    payload: FactoryPreorderUpdateRequest,
    db: Session = Depends(get_db),
    user: User = Depends(factory_preorder_user),
):
    try:
        result = update_factory_preorder(
            db,
            preorder_id,
            payload,
            operator_id=user.id,
            operator_name=_operator_name(user),
        )
    except ValueError as exc:
        db.rollback()
        _raise_business_error(exc)
    if result is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Factory preorder not found")
    return result


@router.delete("/{preorder_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_preorder(
    preorder_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(factory_preorder_user),
):
    try:
        deleted = delete_factory_preorder(db, preorder_id)
    except ValueError as exc:
        db.rollback()
        _raise_business_error(exc)
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Factory preorder not found")
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{preorder_id}/productions", response_model=FactoryPreorderDetailResponse)
def add_production(
    preorder_id: int,
    payload: FactoryPreorderProductionCreateRequest,
    db: Session = Depends(get_db),
    user: User = Depends(factory_preorder_user),
):
    try:
        result = record_factory_preorder_production(
            db,
            preorder_id,
            payload,
            operator_id=user.id,
            operator_name=_operator_name(user),
        )
    except ValueError as exc:
        db.rollback()
        _raise_business_error(exc)
    if result is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Factory preorder not found")
    return result


@router.post("/{preorder_id}/payments", response_model=FactoryPreorderDetailResponse)
def add_payment(
    preorder_id: int,
    payload: FactoryPreorderPaymentCreateRequest,
    db: Session = Depends(get_db),
    user: User = Depends(factory_preorder_user),
):
    try:
        result = record_factory_preorder_payment(
            db,
            preorder_id,
            payload,
            operator_id=user.id,
            operator_name=_operator_name(user),
        )
    except ValueError as exc:
        db.rollback()
        _raise_business_error(exc)
    if result is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Factory preorder not found")
    return result


@router.patch("/{preorder_id}/items/{preorder_item_id}/release", response_model=FactoryPreorderDetailResponse)
def release_preorder_item(
    preorder_id: int,
    preorder_item_id: int,
    payload: FactoryPreorderReleaseRequest,
    db: Session = Depends(get_db),
    user: User = Depends(factory_preorder_user),
):
    try:
        result = release_factory_preorder_item(
            db,
            preorder_id,
            preorder_item_id,
            payload,
            operator_id=user.id,
            operator_name=_operator_name(user),
        )
    except ValueError as exc:
        db.rollback()
        _raise_business_error(exc)
    if result is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Factory preorder not found")
    return result


@router.post("/{preorder_id}/items/{preorder_item_id}/stops", response_model=FactoryPreorderDetailResponse)
def stop_preorder_item(
    preorder_id: int,
    preorder_item_id: int,
    payload: FactoryPreorderStopCreateRequest,
    db: Session = Depends(get_db),
    user: User = Depends(factory_preorder_user),
):
    try:
        result = stop_factory_preorder_item(
            db,
            preorder_id,
            preorder_item_id,
            payload,
            operator_id=user.id,
            operator_name=_operator_name(user),
        )
    except ValueError as exc:
        db.rollback()
        _raise_business_error(exc)
    if result is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Factory preorder not found")
    return result


@router.post("/{preorder_id}/shipments", response_model=FactoryPreorderDetailResponse)
def add_shipment(
    preorder_id: int,
    payload: FactoryPreorderShipmentCreateRequest,
    db: Session = Depends(get_db),
    user: User = Depends(factory_preorder_user),
):
    try:
        result = create_factory_preorder_shipment(
            db,
            preorder_id,
            payload,
            operator_id=user.id,
            operator_name=_operator_name(user),
        )
    except ValueError as exc:
        db.rollback()
        _raise_business_error(exc)
    if result is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Factory preorder not found")
    return result
