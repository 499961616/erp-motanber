from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP
from uuid import uuid4

from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.models.factory_preorder import (
    FactoryPreorder,
    FactoryPreorderAllocation,
    FactoryPreorderItem,
    FactoryPreorderPayment,
    FactoryPreorderProduction,
    FactoryPreorderStop,
    FactoryPreorderShipment,
    FactoryPreorderShipmentItem,
)
from app.models.order import Order
from app.models.order_item import OrderItem
from app.models.order_status_log import OrderStatusLog
from app.schemas.factory_preorder import (
    FactoryPreorderAllocationResponse,
    FactoryPreorderAvailableOption,
    FactoryPreorderCreateRequest,
    FactoryPreorderDetailResponse,
    FactoryPreorderItemResponse,
    FactoryPreorderListResponse,
    FactoryPreorderPaymentCreateRequest,
    FactoryPreorderReleaseRequest,
    FactoryPreorderPaymentResponse,
    FactoryPreorderProductionCreateRequest,
    FactoryPreorderProductionResponse,
    FactoryPreorderStopCreateRequest,
    FactoryPreorderStopResponse,
    FactoryPreorderResponse,
    FactoryPreorderShipmentCreateRequest,
    FactoryPreorderUpdateRequest,
    FactoryPreorderShipmentItemResponse,
    FactoryPreorderShipmentResponse,
    OrderFactoryPreorderAvailabilityItem,
    OrderFactoryPreorderAvailabilityResponse,
)
from app.services.user_data_permission_service import (
    apply_factory_preorder_visibility_filter,
    filter_factory_preorder_items_for_user,
)


ACTIVE_ALLOCATION_STATUSES = {"RESERVED", "PARTIAL_SHIPPED"}
FACTORY_SHIPPED_OR_LATER_STATUSES = {
    "FACTORY_SHIPPED",
    "ARRIVED_DOMESTIC_WAREHOUSE",
    "OVERSEAS_SHIPPED",
    "OVERSEAS_ARRIVED",
    "OVERSEAS_WAREHOUSE_CONFIRMED",
    "DOMESTIC_FINISHED",
}


def _normalize_lookup(value: str | None) -> str:
    return "".join(str(value or "").strip().lower().split())


def _factory_preorder_delete_blocker(
    preorder: FactoryPreorder,
    items: list[FactoryPreorderItem],
    *,
    has_linked_orders: bool,
    has_allocations: bool,
    has_productions: bool,
    has_payments: bool,
    has_shipments: bool,
) -> str | None:
    if has_linked_orders or has_allocations:
        return "PREORDER_DELETE_LINKED"
    quantities_changed = any(
        any(
            int(getattr(item, field, 0) or 0) != 0
            for field in ("produced_qty", "stopped_qty", "released_qty", "reserved_qty", "shipped_qty")
        )
        for item in items
    )
    if (
        preorder.status != "ACTIVE"
        or int(preorder.auto_paid or 0) != 0
        or quantities_changed
        or has_productions
        or has_payments
        or has_shipments
    ):
        return "PREORDER_DELETE_CHANGED"
    return None


def _factory_preorder_country_matches(
    preorder_country: str | None,
    order_country: str | None,
) -> bool:
    normalized_preorder_country = _normalize_lookup(preorder_country)
    return not normalized_preorder_country or normalized_preorder_country == _normalize_lookup(order_country)


def _make_number(prefix: str) -> str:
    return f"{prefix}{datetime.now():%Y%m%d%H%M%S}{uuid4().hex[:6].upper()}"


def _build_spot_child_order(
    preorder: FactoryPreorder,
    item: FactoryPreorderItem,
    quantity: int,
    payload: FactoryPreorderShipmentCreateRequest,
    *,
    operator_id: int | None,
    operator_name: str | None,
) -> Order:
    country = (payload.country or "").strip()
    if not country:
        raise ValueError("SPOT_ORDER_COUNTRY_REQUIRED")
    order_amount = None if item.unit_price is None else float(item.unit_price) * quantity
    return Order(
        order_no=_make_number("ORD"),
        submit_user_id=operator_id,
        submit_user_name=operator_name or "系统",
        order_date=payload.shipped_at,
        product_name=item.product_name,
        product_code=item.product_code,
        goods_name=item.goods_name or item.product_name,
        quantity=quantity,
        color=item.color,
        country=country,
        erp_warehouse_region=payload.warehouse_region.strip(),
        erp_warehouse_address=(payload.warehouse_address or "").strip() or None,
        supplier_name=preorder.supplier_name,
        factory_preorder_id=preorder.id,
        purchase_source="FACTORY_PREORDER",
        order_amount=order_amount,
        domestic_sea_fee=payload.domestic_sea_fee,
        purchase_confirm_status=1,
        current_status="WAIT_FACTORY_SHIPMENT",
        payment_status="UNPAID",
        remark=(payload.remark or "").strip() or None,
        is_cancelled=0,
        created_by=operator_id,
        updated_by=operator_id,
    )


def _item_available_qty(item: FactoryPreorderItem) -> int:
    return max(0, int(item.released_qty or 0) - int(item.reserved_qty or 0) - int(item.shipped_qty or 0))


def _validate_factory_preorder_request_items(
    preorder: FactoryPreorder,
    preorder_items: list[FactoryPreorderItem],
    order_country: str,
    requested_items,
) -> None:
    if preorder.status != "ACTIVE":
        raise ValueError("PREORDER_REQUEST_NOT_ACTIVE")
    if not _factory_preorder_country_matches(preorder.country, order_country):
        raise ValueError("PREORDER_REQUEST_COUNTRY_MISMATCH")

    available_by_sku = {
        (_normalize_lookup(item.product_code), _normalize_lookup(item.color)): _item_available_qty(item)
        for item in preorder_items
    }
    requested_by_sku: dict[tuple[str, str], int] = {}
    for item in requested_items:
        product_code = item.get("product_code") if isinstance(item, dict) else item.product_code
        color = item.get("color") if isinstance(item, dict) else item.color
        quantity = item.get("quantity") if isinstance(item, dict) else item.quantity
        sku_key = (_normalize_lookup(product_code), _normalize_lookup(color))
        if sku_key not in available_by_sku:
            raise ValueError("PREORDER_REQUEST_SKU_MISMATCH")
        requested_by_sku[sku_key] = requested_by_sku.get(sku_key, 0) + int(quantity or 0)

    if any(quantity > available_by_sku[sku_key] for sku_key, quantity in requested_by_sku.items()):
        raise ValueError("PREORDER_REQUEST_QUANTITY_EXCEEDS_AVAILABLE")


def validate_factory_preorder_order_request(
    db: Session,
    preorder_id: int,
    order_country: str,
    requested_items,
) -> None:
    preorder = db.query(FactoryPreorder).filter(FactoryPreorder.id == preorder_id).first()
    if not preorder:
        raise ValueError("PREORDER_REQUEST_NOT_FOUND")
    preorder_items = (
        db.query(FactoryPreorderItem)
        .filter(FactoryPreorderItem.preorder_id == preorder_id)
        .all()
    )
    _validate_factory_preorder_request_items(preorder, preorder_items, order_country, requested_items)


def _item_remaining_production_qty(item: FactoryPreorderItem) -> int:
    return max(
        0,
        int(item.planned_qty or 0)
        - int(getattr(item, "stopped_qty", 0) or 0)
        - int(item.produced_qty or 0),
    )


def _item_stoppable_qty(item: FactoryPreorderItem) -> int:
    protected_qty = max(
        int(item.produced_qty or 0),
        int(item.released_qty or 0),
        int(item.reserved_qty or 0) + int(item.shipped_qty or 0),
    )
    return max(
        0,
        int(item.planned_qty or 0)
        - int(getattr(item, "stopped_qty", 0) or 0)
        - protected_qty,
    )


def _item_effective_planned_qty(item: FactoryPreorderItem) -> int:
    return max(0, int(item.planned_qty or 0) - int(getattr(item, "stopped_qty", 0) or 0))


def _apply_purchase_confirmed_available_qty(item: FactoryPreorderItem, available_qty: int) -> int:
    committed_qty = int(item.reserved_qty or 0) + int(item.shipped_qty or 0)
    max_available_qty = max(0, _item_effective_planned_qty(item) - committed_qty)
    if available_qty > max_available_qty:
        raise ValueError("AVAILABLE_EXCEEDS_PLANNED_BALANCE")

    required_produced_qty = committed_qty + available_qty
    production_increment = max(0, required_produced_qty - int(item.produced_qty or 0))
    item.produced_qty = required_produced_qty
    item.released_qty = required_produced_qty
    return production_increment


def _payment_totals(payments: list[FactoryPreorderPayment], total_amount) -> tuple[float, float, str]:
    paid_total = 0.0
    prepaid_total = 0.0
    for payment in payments:
        amount = float(payment.amount or 0)
        if payment.payment_type == "REFUND":
            paid_total -= amount
        else:
            paid_total += amount
            if payment.payment_type == "PREPAYMENT":
                prepaid_total += amount

    paid_total = round(paid_total, 2)
    prepaid_total = round(prepaid_total, 2)
    contract_total = float(total_amount or 0)
    if paid_total <= 0:
        status = "UNPAID"
    elif contract_total > 0 and paid_total >= contract_total:
        status = "PAID"
    else:
        status = "PARTIAL_PAID"
    return paid_total, prepaid_total, status


def _adjusted_total_amount(total_amount, items: list[FactoryPreorderItem]) -> float | None:
    if total_amount is None:
        return None
    deduction = 0.0
    for item in items:
        stopped_qty = int(getattr(item, "stopped_qty", 0) or 0)
        if stopped_qty <= 0:
            continue
        if item.unit_price is None:
            return None
        deduction += stopped_qty * float(item.unit_price)
    return round(max(0.0, float(total_amount) - deduction), 2)


def _warehouse_received_amount(items: list[FactoryPreorderItem]) -> float | None:
    if any(
        int(getattr(item, "warehouse_received_qty", 0) or 0) > 0 and item.unit_price is None
        for item in items
    ):
        return None
    return round(
        sum(
            int(getattr(item, "warehouse_received_qty", 0) or 0) * float(item.unit_price or 0)
            for item in items
        ),
        2,
    )


def _factory_preorder_payment_status(
    base_status: str,
    child_orders: list[Order],
    *,
    auto_paid: bool,
) -> str:
    if auto_paid or base_status == "PAID":
        return "PAID"
    has_child_payment = any(
        _is_effective_child_order(child) and child.payment_status in {"PARTIAL_PAID", "PAID"}
        for child in child_orders
    )
    return "PARTIAL_PAID" if base_status == "PARTIAL_PAID" or has_child_payment else "UNPAID"


def _is_effective_child_order(child: Order) -> bool:
    return not int(child.is_cancelled or 0) and child.current_status not in {"CANCELLED", "VOIDED"}


def _paid_child_order_total(child_orders: list[Order]) -> float:
    return round(
        sum(
            float(child.order_amount or 0)
            for child in child_orders
            if _is_effective_child_order(child) and child.payment_status == "PAID"
        ),
        2,
    )


def _sync_shipped_allocation(
    allocation: FactoryPreorderAllocation,
    item: FactoryPreorderItem,
) -> int:
    remaining = max(0, int(allocation.allocated_qty or 0) - int(allocation.shipped_qty or 0))
    if remaining <= 0:
        allocation.status = "SHIPPED"
        return 0
    allocation.shipped_qty = int(allocation.shipped_qty or 0) + remaining
    allocation.status = "SHIPPED"
    item.reserved_qty = max(0, int(item.reserved_qty or 0) - remaining)
    item.shipped_qty = int(item.shipped_qty or 0) + remaining
    return remaining


def _distribute_factory_warehouse_received_qty(
    previous_order_qty: int,
    received_qty: int,
    allocations: list[FactoryPreorderAllocation],
) -> dict[int, int]:
    if previous_order_qty <= 0 or not allocations:
        return {int(allocation.id): 0 for allocation in allocations}

    allocation_total = sum(int(allocation.allocated_qty or 0) for allocation in allocations)
    target_total = int(
        (Decimal(received_qty) * Decimal(allocation_total) / Decimal(previous_order_qty)).quantize(
            Decimal("1"),
            rounding=ROUND_HALF_UP,
        )
    )
    distributed: dict[int, int] = {}
    remainders: list[tuple[int, int]] = []
    for allocation in allocations:
        allocation_id = int(allocation.id)
        numerator = received_qty * int(allocation.allocated_qty or 0)
        distributed[allocation_id] = numerator // previous_order_qty
        remainders.append((numerator % previous_order_qty, allocation_id))
    for _, allocation_id in sorted(remainders, key=lambda row: (-row[0], row[1]))[
        : max(0, target_total - sum(distributed.values()))
    ]:
        distributed[allocation_id] += 1
    return distributed


def apply_factory_preorder_warehouse_receipts(
    db: Session,
    order_items: list[OrderItem],
) -> None:
    item_ids = [int(item.id) for item in order_items]
    if not item_ids:
        return
    allocations = (
        db.query(FactoryPreorderAllocation)
        .filter(
            FactoryPreorderAllocation.order_item_id.in_(item_ids),
            FactoryPreorderAllocation.status != "RELEASED",
        )
        .with_for_update()
        .all()
    )
    if not allocations:
        return

    allocations_by_order_item: dict[int, list[FactoryPreorderAllocation]] = {}
    for allocation in allocations:
        allocations_by_order_item.setdefault(int(allocation.order_item_id), []).append(allocation)
    preorder_item_ids = {int(allocation.preorder_item_id) for allocation in allocations}
    preorder_items = {
        int(item.id): item
        for item in db.query(FactoryPreorderItem)
        .filter(FactoryPreorderItem.id.in_(preorder_item_ids))
        .with_for_update()
        .all()
    }

    for order_item in order_items:
        item_allocations = allocations_by_order_item.get(int(order_item.id), [])
        distributed = _distribute_factory_warehouse_received_qty(
            int(order_item.warehouse_receipt_previous_qty or 0),
            int(order_item.overseas_warehouse_received_qty or 0),
            item_allocations,
        )
        for allocation in item_allocations:
            old_received_qty = int(allocation.warehouse_received_qty or 0)
            new_received_qty = distributed[int(allocation.id)]
            allocation.warehouse_received_qty = new_received_qty
            preorder_item = preorder_items.get(int(allocation.preorder_item_id))
            if preorder_item is not None:
                preorder_item.warehouse_received_qty = max(
                    0,
                    int(preorder_item.warehouse_received_qty or 0) + new_received_qty - old_received_qty,
                )
    db.flush()


def _factory_preorder_should_auto_paid(
    items: list[FactoryPreorderItem],
    child_orders: list[Order],
) -> bool:
    if not items or not child_orders:
        return False
    all_stock_shipped = all(
        int(item.shipped_qty or 0) >= _item_effective_planned_qty(item) for item in items
    )
    all_children_shipped = all(
        child.current_status in FACTORY_SHIPPED_OR_LATER_STATUSES for child in child_orders
    )
    all_children_paid = all(child.payment_status == "PAID" for child in child_orders)
    return all_stock_shipped and all_children_shipped and all_children_paid


def _refresh_factory_preorder_rollup(
    db: Session,
    preorder: FactoryPreorder,
    *,
    operator_id: int | None = None,
    operator_name: str | None = None,
) -> None:
    items = (
        db.query(FactoryPreorderItem)
        .filter(FactoryPreorderItem.preorder_id == preorder.id)
        .with_for_update()
        .all()
    )
    allocated_order_ids = (
        db.query(FactoryPreorderAllocation.order_id)
        .filter(
            FactoryPreorderAllocation.preorder_id == preorder.id,
            FactoryPreorderAllocation.status != "RELEASED",
        )
    )
    child_orders = (
        db.query(Order)
        .filter(
            or_(
                Order.factory_preorder_id == preorder.id,
                Order.id.in_(allocated_order_ids),
            ),
            Order.is_cancelled != 1,
            Order.current_status.notin_({"CANCELLED", "VOIDED"}),
        )
        .all()
    )
    if items and all(
        int(item.shipped_qty or 0) >= _item_effective_planned_qty(item) for item in items
    ):
        preorder.status = (
            "PARTIAL_COMPLETED"
            if any(int(getattr(item, "stopped_qty", 0) or 0) > 0 for item in items)
            else "COMPLETED"
        )

    should_auto_paid = _factory_preorder_should_auto_paid(items, child_orders)
    if should_auto_paid and not int(preorder.auto_paid or 0):
        preorder.auto_paid = 1
        preorder.auto_paid_at = datetime.now()
    elif not should_auto_paid and int(preorder.auto_paid or 0):
        preorder.auto_paid = 0
        preorder.auto_paid_at = None
    if operator_id is not None:
        preorder.updated_by = operator_id
    if operator_name is not None:
        preorder.updated_by_name = operator_name


def sync_factory_preorder_from_child_order(
    db: Session,
    order_id: int,
    *,
    operator_id: int | None = None,
    operator_name: str | None = None,
) -> None:
    order = db.query(Order).filter(Order.id == order_id).with_for_update().first()
    if order is None or order.factory_preorder_id is None:
        return

    preorder_ids = {order.factory_preorder_id}
    preorder_ids.update(
        row[0]
        for row in db.query(FactoryPreorderAllocation.preorder_id)
        .filter(
            FactoryPreorderAllocation.order_id == order.id,
            FactoryPreorderAllocation.status != "RELEASED",
        )
        .distinct()
        .all()
    )
    preorders = (
        db.query(FactoryPreorder)
        .filter(FactoryPreorder.id.in_(preorder_ids))
        .with_for_update()
        .all()
    )
    if not preorders:
        return

    if order.current_status in FACTORY_SHIPPED_OR_LATER_STATUSES:
        allocations = (
            db.query(FactoryPreorderAllocation)
            .filter(
                FactoryPreorderAllocation.order_id == order.id,
                FactoryPreorderAllocation.status != "RELEASED",
            )
            .with_for_update()
            .all()
        )
        for allocation in allocations:
            item = (
                db.query(FactoryPreorderItem)
                .filter(FactoryPreorderItem.id == allocation.preorder_item_id)
                .with_for_update()
                .first()
            )
            if item is not None:
                _sync_shipped_allocation(allocation, item)

    for preorder in preorders:
        _refresh_factory_preorder_rollup(
            db,
            preorder,
            operator_id=operator_id,
            operator_name=operator_name,
        )
    db.flush()


def reconcile_factory_preorder_child_orders(db: Session) -> int:
    shipped_order_ids = [
        row[0]
        for row in db.query(Order.id).filter(
            Order.factory_preorder_id.isnot(None),
            Order.is_cancelled != 1,
            Order.current_status.in_(FACTORY_SHIPPED_OR_LATER_STATUSES),
        ).all()
    ]
    cancelled_order_ids = [
        row[0]
        for row in db.query(Order.id).filter(
            Order.factory_preorder_id.isnot(None),
            or_(
                Order.is_cancelled == 1,
                Order.current_status.in_({"CANCELLED", "VOIDED"}),
            ),
        ).all()
    ]
    for order_id in cancelled_order_ids:
        release_order_factory_preorders(db, order_id)
    for order_id in shipped_order_ids:
        sync_factory_preorder_from_child_order(db, order_id)
    return len(set(cancelled_order_ids + shipped_order_ids))


def get_factory_preorder_payment_summary(
    db: Session,
    preorder: FactoryPreorder,
) -> tuple[float, float, str]:
    payments = (
        db.query(FactoryPreorderPayment)
        .filter(FactoryPreorderPayment.preorder_id == preorder.id)
        .all()
    )
    items = db.query(FactoryPreorderItem).filter(FactoryPreorderItem.preorder_id == preorder.id).all()
    paid_total, prepaid_total, payment_status = _payment_totals(
        payments,
        _adjusted_total_amount(preorder.total_amount, items),
    )
    child_orders = db.query(Order).filter(Order.factory_preorder_id == preorder.id).all()
    paid_total = round(paid_total + _paid_child_order_total(child_orders), 2)
    return paid_total, prepaid_total, _factory_preorder_payment_status(
        payment_status,
        child_orders,
        auto_paid=bool(preorder.auto_paid),
    )


def _build_item_response(item: FactoryPreorderItem) -> FactoryPreorderItemResponse:
    return FactoryPreorderItemResponse(
        id=item.id,
        preorder_id=item.preorder_id,
        product_name=item.product_name,
        product_code=item.product_code,
        goods_name=item.goods_name,
        color=item.color,
        planned_qty=item.planned_qty,
        produced_qty=item.produced_qty,
        stopped_qty=item.stopped_qty,
        reserved_qty=item.reserved_qty,
        shipped_qty=item.shipped_qty,
        warehouse_received_qty=int(getattr(item, "warehouse_received_qty", 0) or 0),
        warehouse_received_amount=(
            None
            if item.unit_price is None
            else round(
                int(getattr(item, "warehouse_received_qty", 0) or 0) * float(item.unit_price),
                2,
            )
        ),
        available_qty=_item_available_qty(item),
        remaining_production_qty=_item_remaining_production_qty(item),
        stoppable_qty=_item_stoppable_qty(item),
        unit_price=None if item.unit_price is None else float(item.unit_price),
        remark=item.remark,
        created_at=item.created_at,
        updated_at=item.updated_at,
    )


def _build_allocation_response(
    allocation: FactoryPreorderAllocation,
    order_no: str | None = None,
    preorder: FactoryPreorder | None = None,
) -> FactoryPreorderAllocationResponse:
    return FactoryPreorderAllocationResponse(
        id=allocation.id,
        preorder_id=allocation.preorder_id,
        preorder_no=preorder.preorder_no if preorder else None,
        supplier_name=preorder.supplier_name if preorder else None,
        preorder_item_id=allocation.preorder_item_id,
        order_id=allocation.order_id,
        order_item_id=allocation.order_item_id,
        order_no=order_no,
        allocated_qty=allocation.allocated_qty,
        shipped_qty=allocation.shipped_qty,
        warehouse_received_qty=allocation.warehouse_received_qty,
        remaining_qty=max(
            0, int(allocation.allocated_qty or 0) - int(allocation.shipped_qty or 0)
        ),
        status=allocation.status,
        product_code=allocation.product_code,
        color=allocation.color,
        warehouse_region=allocation.warehouse_region,
        warehouse_address=allocation.warehouse_address,
        created_at=allocation.created_at,
        updated_at=allocation.updated_at,
    )


def _build_preorder_response(
    preorder: FactoryPreorder,
    items: list[FactoryPreorderItem],
    payments: list[FactoryPreorderPayment],
    child_orders: list[Order] | None = None,
) -> FactoryPreorderResponse:
    adjusted_total = _adjusted_total_amount(preorder.total_amount, items)
    total_paid, prepaid, payment_status = _payment_totals(payments, adjusted_total)
    total_paid = round(total_paid + _paid_child_order_total(child_orders or []), 2)
    payment_status = _factory_preorder_payment_status(
        payment_status,
        child_orders or [],
        auto_paid=bool(preorder.auto_paid),
    )
    return FactoryPreorderResponse(
        id=preorder.id,
        preorder_no=preorder.preorder_no,
        supplier_name=preorder.supplier_name,
        country=preorder.country,
        preorder_date=preorder.preorder_date,
        expected_completion_date=preorder.expected_completion_date,
        currency=preorder.currency,
        total_amount=None if preorder.total_amount is None else float(preorder.total_amount),
        adjusted_total_amount=adjusted_total,
        warehouse_received_amount=_warehouse_received_amount(items),
        total_paid_amount=total_paid,
        prepaid_amount=prepaid,
        payment_status=payment_status,
        status=preorder.status,
        auto_paid=int(preorder.auto_paid or 0),
        auto_paid_at=preorder.auto_paid_at,
        remark=preorder.remark,
        created_by_name=preorder.created_by_name,
        updated_by_name=preorder.updated_by_name,
        created_at=preorder.created_at,
        updated_at=preorder.updated_at,
        items=[_build_item_response(item) for item in items],
    )


def list_factory_preorders(
    db: Session,
    *,
    page: int,
    page_size: int,
    keyword: str | None = None,
    supplier_name: str | None = None,
    status: str | None = None,
    visibility_user=None,
) -> FactoryPreorderListResponse:
    query = db.query(FactoryPreorder)
    if visibility_user is not None:
        query = apply_factory_preorder_visibility_filter(query, visibility_user)
    normalized_keyword = str(keyword or "").strip()
    if normalized_keyword:
        query = query.filter(
            or_(
                FactoryPreorder.preorder_no.like(f"%{normalized_keyword}%"),
                FactoryPreorder.supplier_name.like(f"%{normalized_keyword}%"),
                FactoryPreorder.remark.like(f"%{normalized_keyword}%"),
                FactoryPreorder.id.in_(
                    db.query(FactoryPreorderItem.preorder_id).filter(
                        or_(
                            FactoryPreorderItem.product_name.like(f"%{normalized_keyword}%"),
                            FactoryPreorderItem.product_code.like(f"%{normalized_keyword}%"),
                            FactoryPreorderItem.color.like(f"%{normalized_keyword}%"),
                        )
                    )
                ),
            )
        )
    if supplier_name:
        query = query.filter(FactoryPreorder.supplier_name == supplier_name)
    if status:
        query = query.filter(FactoryPreorder.status == status)

    total = query.count()
    preorders = (
        query.order_by(FactoryPreorder.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    preorder_ids = [item.id for item in preorders]
    item_rows = (
        db.query(FactoryPreorderItem)
        .filter(FactoryPreorderItem.preorder_id.in_(preorder_ids))
        .order_by(FactoryPreorderItem.id.asc())
        .all()
        if preorder_ids
        else []
    )
    payment_rows = (
        db.query(FactoryPreorderPayment)
        .filter(FactoryPreorderPayment.preorder_id.in_(preorder_ids))
        .order_by(FactoryPreorderPayment.id.asc())
        .all()
        if preorder_ids
        else []
    )
    child_order_rows = (
        db.query(Order).filter(Order.factory_preorder_id.in_(preorder_ids)).all()
        if preorder_ids
        else []
    )
    items_by_preorder: dict[int, list[FactoryPreorderItem]] = {}
    payments_by_preorder: dict[int, list[FactoryPreorderPayment]] = {}
    child_orders_by_preorder: dict[int, list[Order]] = {}
    for item in item_rows:
        items_by_preorder.setdefault(item.preorder_id, []).append(item)
    if visibility_user is not None:
        for preorder in preorders:
            items_by_preorder[preorder.id] = filter_factory_preorder_items_for_user(
                db,
                visibility_user,
                country=preorder.country,
                items=items_by_preorder.get(preorder.id, []),
            )
    for payment in payment_rows:
        payments_by_preorder.setdefault(payment.preorder_id, []).append(payment)
    for child_order in child_order_rows:
        child_orders_by_preorder.setdefault(child_order.factory_preorder_id, []).append(child_order)

    return FactoryPreorderListResponse(
        total=total,
        page=page,
        page_size=page_size,
        items=[
            _build_preorder_response(
                preorder,
                items_by_preorder.get(preorder.id, []),
                payments_by_preorder.get(preorder.id, []),
                child_orders_by_preorder.get(preorder.id, []),
            )
            for preorder in preorders
        ],
    )


def get_factory_preorder_detail(db: Session, preorder_id: int) -> FactoryPreorderDetailResponse | None:
    preorder = db.query(FactoryPreorder).filter(FactoryPreorder.id == preorder_id).first()
    if preorder is None:
        return None
    items = (
        db.query(FactoryPreorderItem)
        .filter(FactoryPreorderItem.preorder_id == preorder_id)
        .order_by(FactoryPreorderItem.id.asc())
        .all()
    )
    productions = (
        db.query(FactoryPreorderProduction)
        .filter(FactoryPreorderProduction.preorder_id == preorder_id)
        .order_by(FactoryPreorderProduction.completed_at.desc(), FactoryPreorderProduction.id.desc())
        .all()
    )
    stops = (
        db.query(FactoryPreorderStop)
        .filter(FactoryPreorderStop.preorder_id == preorder_id)
        .order_by(FactoryPreorderStop.created_at.desc(), FactoryPreorderStop.id.desc())
        .all()
    )
    payments = (
        db.query(FactoryPreorderPayment)
        .filter(FactoryPreorderPayment.preorder_id == preorder_id)
        .order_by(FactoryPreorderPayment.paid_at.desc(), FactoryPreorderPayment.id.desc())
        .all()
    )
    allocations = (
        db.query(FactoryPreorderAllocation)
        .filter(FactoryPreorderAllocation.preorder_id == preorder_id)
        .order_by(FactoryPreorderAllocation.id.desc())
        .all()
    )
    order_ids = {allocation.order_id for allocation in allocations}
    allocation_preorder_ids = {allocation.preorder_id for allocation in allocations}
    order_no_by_id = {
        order.id: order.order_no
        for order in db.query(Order).filter(Order.id.in_(order_ids)).all()
    } if order_ids else {}
    preorder_by_id = {
        row.id: row
        for row in db.query(FactoryPreorder).filter(FactoryPreorder.id.in_(allocation_preorder_ids)).all()
    } if allocation_preorder_ids else {}
    shipments = (
        db.query(FactoryPreorderShipment)
        .filter(FactoryPreorderShipment.preorder_id == preorder_id)
        .order_by(FactoryPreorderShipment.shipped_at.desc(), FactoryPreorderShipment.id.desc())
        .all()
    )
    shipment_ids = [shipment.id for shipment in shipments]
    shipment_item_rows = (
        db.query(FactoryPreorderShipmentItem)
        .filter(FactoryPreorderShipmentItem.shipment_id.in_(shipment_ids))
        .order_by(FactoryPreorderShipmentItem.id.asc())
        .all()
        if shipment_ids
        else []
    )
    shipment_items: dict[int, list[FactoryPreorderShipmentItemResponse]] = {}
    for row in shipment_item_rows:
        shipment_items.setdefault(row.shipment_id, []).append(
            FactoryPreorderShipmentItemResponse.model_validate(row)
        )

    allocation_order_ids = {row.order_id for row in allocations}
    child_orders = (
        db.query(Order)
        .filter(or_(
            Order.factory_preorder_id == preorder_id,
            Order.id.in_(allocation_order_ids) if allocation_order_ids else False,
        ))
        .order_by(Order.id.desc())
        .all()
    )
    base = _build_preorder_response(preorder, items, payments, child_orders).model_dump()
    base["identity_fields_locked"] = bool(child_orders) or db.query(Order.id).filter(
        Order.requested_factory_preorder_id == preorder_id
    ).first() is not None
    base["productions"] = [FactoryPreorderProductionResponse.model_validate(row) for row in productions]
    base["stops"] = [FactoryPreorderStopResponse.model_validate(row) for row in stops]
    base["payments"] = [FactoryPreorderPaymentResponse.model_validate(row) for row in payments]
    base["allocations"] = [
        _build_allocation_response(
            row,
            order_no_by_id.get(row.order_id),
            preorder_by_id.get(row.preorder_id),
        )
        for row in allocations
    ]
    base["shipments"] = []
    for shipment in shipments:
        shipment_payload = FactoryPreorderShipmentResponse.model_validate(shipment).model_dump()
        shipment_payload["items"] = shipment_items.get(shipment.id, [])
        base["shipments"].append(FactoryPreorderShipmentResponse(**shipment_payload))
    allocations_by_order: dict[int, list[FactoryPreorderAllocation]] = {}
    for allocation in allocations:
        allocations_by_order.setdefault(allocation.order_id, []).append(allocation)
    child_order_ids = [order.id for order in child_orders]
    child_order_items = (
        db.query(OrderItem)
        .filter(OrderItem.order_id.in_(child_order_ids))
        .order_by(OrderItem.id.asc())
        .all()
        if child_order_ids
        else []
    )
    order_items_by_order: dict[int, list[OrderItem]] = {}
    for order_item in child_order_items:
        order_items_by_order.setdefault(order_item.order_id, []).append(order_item)
    base["child_orders"] = []
    for child_order in child_orders:
        child_allocations = allocations_by_order.get(child_order.id, [])
        allocation_by_order_item = {
            row.order_item_id: row for row in child_allocations if row.status != "RELEASED"
        }
        child_items = order_items_by_order.get(child_order.id, [])
        base["child_orders"].append(
            {
                "id": child_order.id,
                "created_at": child_order.created_at,
                "order_no": child_order.order_no,
                "submit_user_name": child_order.submit_user_name,
                "order_date": child_order.order_date,
                "current_status": child_order.current_status,
                "purchase_source": child_order.purchase_source,
                "payment_status": child_order.payment_status,
                "factory_payment_status": base["payment_status"],
                "country": child_order.country,
                "warehouse_region": child_order.erp_warehouse_region,
                "warehouse_address": child_order.erp_warehouse_address,
                "total_quantity": sum(int(item.quantity or 0) for item in child_items),
                "allocated_qty": sum(int(row.allocated_qty or 0) for row in child_allocations),
                "shipped_qty": sum(int(row.shipped_qty or 0) for row in child_allocations),
                "warehouse_received_qty": sum(
                    int(row.warehouse_received_qty or 0) for row in child_allocations
                ),
                "remaining_qty": sum(
                    max(0, int(row.allocated_qty or 0) - int(row.shipped_qty or 0))
                    for row in child_allocations
                    if row.status != "RELEASED"
                ),
                "items": [
                    {
                        "id": item.id,
                        "product_name": item.product_name,
                        "product_code": item.product_code,
                        "color": item.color,
                        "quantity": item.quantity,
                        "preorder_item_id": (
                            allocation_by_order_item[item.id].preorder_item_id
                            if item.id in allocation_by_order_item
                            else None
                        ),
                    }
                    for item in child_items
                ],
            }
        )
    return FactoryPreorderDetailResponse(**base)


def create_factory_preorder(
    db: Session,
    payload: FactoryPreorderCreateRequest,
    *,
    operator_id: int | None,
    operator_name: str | None,
) -> FactoryPreorderDetailResponse:
    seen_skus: set[tuple[str, str]] = set()
    for item in payload.items:
        key = (_normalize_lookup(item.product_code), _normalize_lookup(item.color))
        if key in seen_skus:
            raise ValueError("DUPLICATE_PREORDER_SKU")
        seen_skus.add(key)

    preorder = FactoryPreorder(
        preorder_no=_make_number("FB"),
        supplier_name=payload.supplier_name.strip(),
        country=(payload.country or "").strip() or None,
        preorder_date=payload.preorder_date,
        expected_completion_date=payload.expected_completion_date,
        currency=payload.currency.strip().upper(),
        total_amount=payload.total_amount,
        status="ACTIVE",
        remark=payload.remark,
        created_by=operator_id,
        created_by_name=operator_name,
        updated_by=operator_id,
        updated_by_name=operator_name,
    )
    db.add(preorder)
    db.flush()
    preorder_id = preorder.id
    for item in payload.items:
        db.add(
            FactoryPreorderItem(
                preorder_id=preorder_id,
                product_name=item.product_name.strip(),
                product_code=item.product_code.strip(),
                goods_name=(item.goods_name or "").strip() or None,
                color=item.color.strip(),
                planned_qty=item.planned_qty,
                produced_qty=0,
                stopped_qty=0,
                released_qty=0,
                reserved_qty=0,
                shipped_qty=0,
                unit_price=item.unit_price,
                remark=item.remark,
            )
        )
    db.commit()
    return get_factory_preorder_detail(db, preorder_id)


def _apply_factory_preorder_update(
    preorder: FactoryPreorder,
    preorder_items: list[FactoryPreorderItem],
    payload: FactoryPreorderUpdateRequest,
    *,
    has_linked_orders: bool,
) -> None:
    supplier_name = payload.supplier_name.strip()
    country = (payload.country or "").strip() or None
    if has_linked_orders and (
        _normalize_lookup(preorder.supplier_name) != _normalize_lookup(supplier_name)
        or _normalize_lookup(preorder.country) != _normalize_lookup(country)
    ):
        raise ValueError("PREORDER_LINKED_FIELDS_LOCKED")

    updates_by_id = {item.id: item for item in payload.items}
    if len(updates_by_id) != len(payload.items) or set(updates_by_id) != {item.id for item in preorder_items}:
        raise ValueError("PREORDER_UPDATE_ITEM_MISMATCH")

    preorder.supplier_name = supplier_name
    preorder.country = country
    preorder.preorder_date = payload.preorder_date
    preorder.expected_completion_date = payload.expected_completion_date
    preorder.total_amount = payload.total_amount
    preorder.remark = (payload.remark or "").strip() or None
    for item in preorder_items:
        update = updates_by_id[item.id]
        item.unit_price = update.unit_price
        item.remark = (update.remark or "").strip() or None


def update_factory_preorder(
    db: Session,
    preorder_id: int,
    payload: FactoryPreorderUpdateRequest,
    *,
    operator_id: int | None,
    operator_name: str | None,
) -> FactoryPreorderDetailResponse | None:
    preorder = (
        db.query(FactoryPreorder)
        .filter(FactoryPreorder.id == preorder_id)
        .with_for_update()
        .first()
    )
    if preorder is None:
        return None
    items = (
        db.query(FactoryPreorderItem)
        .filter(FactoryPreorderItem.preorder_id == preorder_id)
        .with_for_update()
        .all()
    )
    has_linked_orders = db.query(Order.id).filter(
        or_(
            Order.factory_preorder_id == preorder_id,
            Order.requested_factory_preorder_id == preorder_id,
        )
    ).first() is not None
    _apply_factory_preorder_update(
        preorder,
        items,
        payload,
        has_linked_orders=has_linked_orders,
    )
    preorder.updated_by = operator_id
    preorder.updated_by_name = operator_name
    db.commit()
    return get_factory_preorder_detail(db, preorder_id)


def delete_factory_preorder(db: Session, preorder_id: int) -> bool:
    preorder = (
        db.query(FactoryPreorder)
        .filter(FactoryPreorder.id == preorder_id)
        .with_for_update()
        .first()
    )
    if preorder is None:
        return False
    items = (
        db.query(FactoryPreorderItem)
        .filter(FactoryPreorderItem.preorder_id == preorder_id)
        .with_for_update()
        .all()
    )
    blocker = _factory_preorder_delete_blocker(
        preorder,
        items,
        has_linked_orders=db.query(Order.id).filter(
            or_(
                Order.factory_preorder_id == preorder_id,
                Order.requested_factory_preorder_id == preorder_id,
            )
        ).first() is not None,
        has_allocations=db.query(FactoryPreorderAllocation.id).filter(
            FactoryPreorderAllocation.preorder_id == preorder_id
        ).first() is not None,
        has_productions=db.query(FactoryPreorderProduction.id).filter(
            FactoryPreorderProduction.preorder_id == preorder_id
        ).first() is not None,
        has_payments=db.query(FactoryPreorderPayment.id).filter(
            FactoryPreorderPayment.preorder_id == preorder_id
        ).first() is not None,
        has_shipments=db.query(FactoryPreorderShipment.id).filter(
            FactoryPreorderShipment.preorder_id == preorder_id
        ).first() is not None,
    )
    if blocker:
        raise ValueError(blocker)
    for item in items:
        db.delete(item)
    db.flush()
    db.delete(preorder)
    db.commit()
    return True


def record_factory_preorder_production(
    db: Session,
    preorder_id: int,
    payload: FactoryPreorderProductionCreateRequest,
    *,
    operator_id: int | None,
    operator_name: str | None,
) -> FactoryPreorderDetailResponse | None:
    preorder = (
        db.query(FactoryPreorder)
        .filter(FactoryPreorder.id == preorder_id)
        .with_for_update()
        .first()
    )
    if preorder is None:
        return None
    if preorder.status != "ACTIVE":
        raise ValueError("PREORDER_NOT_ACTIVE")
    item = (
        db.query(FactoryPreorderItem)
        .filter(
            FactoryPreorderItem.id == payload.preorder_item_id,
            FactoryPreorderItem.preorder_id == preorder_id,
        )
        .with_for_update()
        .first()
    )
    if item is None:
        raise ValueError("PREORDER_ITEM_NOT_FOUND")
    if int(item.produced_qty or 0) + payload.quantity > _item_effective_planned_qty(item):
        raise ValueError("PRODUCTION_EXCEEDS_PLANNED")
    item.produced_qty = int(item.produced_qty or 0) + payload.quantity
    preorder.updated_by = operator_id
    preorder.updated_by_name = operator_name
    db.add(
        FactoryPreorderProduction(
            preorder_id=preorder_id,
            preorder_item_id=item.id,
            quantity=payload.quantity,
            completed_at=payload.completed_at,
            remark=payload.remark,
            operator_id=operator_id,
            operator_name=operator_name,
        )
    )
    db.commit()
    return get_factory_preorder_detail(db, preorder_id)


def stop_factory_preorder_item(
    db: Session,
    preorder_id: int,
    preorder_item_id: int,
    payload: FactoryPreorderStopCreateRequest,
    *,
    operator_id: int | None,
    operator_name: str | None,
) -> FactoryPreorderDetailResponse | None:
    preorder = (
        db.query(FactoryPreorder)
        .filter(FactoryPreorder.id == preorder_id)
        .with_for_update()
        .first()
    )
    if preorder is None:
        return None
    if preorder.status != "ACTIVE":
        raise ValueError("PREORDER_NOT_ACTIVE")
    item = (
        db.query(FactoryPreorderItem)
        .filter(
            FactoryPreorderItem.id == preorder_item_id,
            FactoryPreorderItem.preorder_id == preorder_id,
        )
        .with_for_update()
        .first()
    )
    if item is None:
        raise ValueError("PREORDER_ITEM_NOT_FOUND")
    if not payload.reason.strip():
        raise ValueError("STOP_REASON_REQUIRED")
    if payload.quantity > _item_stoppable_qty(item):
        raise ValueError("STOP_EXCEEDS_PENDING_PRODUCTION")

    item.stopped_qty = int(item.stopped_qty or 0) + payload.quantity
    preorder.updated_by = operator_id
    preorder.updated_by_name = operator_name
    db.add(
        FactoryPreorderStop(
            preorder_id=preorder_id,
            preorder_item_id=item.id,
            quantity=payload.quantity,
            reason=payload.reason.strip(),
            remark=(payload.remark or "").strip() or None,
            operator_id=operator_id,
            operator_name=operator_name,
        )
    )
    _refresh_factory_preorder_rollup(
        db,
        preorder,
        operator_id=operator_id,
        operator_name=operator_name,
    )
    db.commit()
    return get_factory_preorder_detail(db, preorder_id)


def release_factory_preorder_item(
    db: Session,
    preorder_id: int,
    preorder_item_id: int,
    payload: FactoryPreorderReleaseRequest,
    *,
    operator_id: int | None,
    operator_name: str | None,
) -> FactoryPreorderDetailResponse | None:
    preorder = (
        db.query(FactoryPreorder)
        .filter(FactoryPreorder.id == preorder_id)
        .with_for_update()
        .first()
    )
    if preorder is None:
        return None
    if preorder.status != "ACTIVE":
        raise ValueError("PREORDER_NOT_ACTIVE")
    item = (
        db.query(FactoryPreorderItem)
        .filter(
            FactoryPreorderItem.id == preorder_item_id,
            FactoryPreorderItem.preorder_id == preorder_id,
        )
        .with_for_update()
        .first()
    )
    if item is None:
        raise ValueError("PREORDER_ITEM_NOT_FOUND")
    production_increment = _apply_purchase_confirmed_available_qty(item, payload.available_qty)
    if production_increment:
        db.add(
            FactoryPreorderProduction(
                preorder_id=preorder.id,
                preorder_item_id=item.id,
                quantity=production_increment,
                completed_at=datetime.now(),
                remark="采购修改现货量补录",
                operator_id=operator_id,
                operator_name=operator_name,
            )
        )
    item.remark = payload.remark or item.remark
    preorder.updated_by = operator_id
    preorder.updated_by_name = operator_name
    db.commit()
    return get_factory_preorder_detail(db, preorder_id)


def record_factory_preorder_payment(
    db: Session,
    preorder_id: int,
    payload: FactoryPreorderPaymentCreateRequest,
    *,
    operator_id: int | None,
    operator_name: str | None,
) -> FactoryPreorderDetailResponse | None:
    preorder = (
        db.query(FactoryPreorder)
        .filter(FactoryPreorder.id == preorder_id)
        .with_for_update()
        .first()
    )
    if preorder is None:
        return None
    if preorder.status == "CANCELLED":
        raise ValueError("PREORDER_NOT_ACTIVE")
    db.add(
        FactoryPreorderPayment(
            preorder_id=preorder_id,
            payment_type=payload.payment_type,
            amount=payload.amount,
            paid_at=payload.paid_at,
            payment_method=payload.payment_method,
            reference_no=payload.reference_no,
            remark=payload.remark,
            operator_id=operator_id,
            operator_name=operator_name,
        )
    )
    preorder.updated_by = operator_id
    preorder.updated_by_name = operator_name
    db.flush()
    _, _, payment_status = get_factory_preorder_payment_summary(db, preorder)
    db.commit()
    return get_factory_preorder_detail(db, preorder_id)


def create_factory_preorder_shipment(
    db: Session,
    preorder_id: int,
    payload: FactoryPreorderShipmentCreateRequest,
    *,
    operator_id: int | None,
    operator_name: str | None,
) -> FactoryPreorderDetailResponse | None:
    preorder = (
        db.query(FactoryPreorder)
        .filter(FactoryPreorder.id == preorder_id)
        .with_for_update()
        .first()
    )
    if preorder is None:
        return None
    if preorder.status != "ACTIVE":
        raise ValueError("PREORDER_NOT_ACTIVE")
    if not _factory_preorder_country_matches(preorder.country, payload.country):
        raise ValueError("PREORDER_COUNTRY_MISMATCH")

    prepared_rows: list[tuple[FactoryPreorderItem, FactoryPreorderAllocation | None, int]] = []
    seen_shipment_keys: set[tuple[int, int | None]] = set()
    resolved_order_ids: set[int] = set()
    for row in payload.items:
        shipment_key = (row.preorder_item_id, row.allocation_id)
        if shipment_key in seen_shipment_keys:
            raise ValueError("DUPLICATE_SHIPMENT_ITEM")
        seen_shipment_keys.add(shipment_key)
        item = (
            db.query(FactoryPreorderItem)
            .filter(
                FactoryPreorderItem.id == row.preorder_item_id,
                FactoryPreorderItem.preorder_id == preorder_id,
            )
            .with_for_update()
            .first()
        )
        if item is None:
            raise ValueError("PREORDER_ITEM_NOT_FOUND")
        allocation = None
        if row.allocation_id is not None:
            allocation = (
                db.query(FactoryPreorderAllocation)
                .filter(
                    FactoryPreorderAllocation.id == row.allocation_id,
                    FactoryPreorderAllocation.preorder_item_id == item.id,
                    FactoryPreorderAllocation.status.in_(ACTIVE_ALLOCATION_STATUSES),
                )
                .with_for_update()
                .first()
            )
            if allocation is None:
                raise ValueError("ALLOCATION_NOT_AVAILABLE")
            allocation_remaining = int(allocation.allocated_qty or 0) - int(allocation.shipped_qty or 0)
            if row.quantity > allocation_remaining or row.quantity > int(item.reserved_qty or 0):
                raise ValueError("SHIPMENT_EXCEEDS_AVAILABLE")
            resolved_order_ids.add(allocation.order_id)
        elif row.quantity > _item_available_qty(item):
            raise ValueError("SHIPMENT_EXCEEDS_AVAILABLE")
        prepared_rows.append((item, allocation, row.quantity))

    if payload.order_id is not None:
        resolved_order_ids.add(payload.order_id)
        if not any(allocation is not None for _, allocation, _ in prepared_rows):
            raise ValueError("ORDER_ID_REQUIRES_ALLOCATION")
    if len(resolved_order_ids) > 1:
        raise ValueError("SHIPMENT_ORDER_CONFLICT")

    if not resolved_order_ids:
        if len(prepared_rows) != 1:
            raise ValueError("SPOT_ORDER_SINGLE_ITEM_REQUIRED")
        item, _, quantity = prepared_rows[0]
        spot_order = _build_spot_child_order(
            preorder,
            item,
            quantity,
            payload,
            operator_id=operator_id,
            operator_name=operator_name,
        )
        db.add(spot_order)
        db.flush()
        order_amount = None if item.unit_price is None else float(item.unit_price) * quantity
        spot_order_item = OrderItem(
            order_id=spot_order.id,
            product_name=item.product_name,
            product_code=item.product_code,
            goods_name=item.goods_name or item.product_name,
            quantity=quantity,
            color=item.color,
            order_amount=order_amount,
            remark=(payload.remark or "").strip() or None,
        )
        db.add(spot_order_item)
        db.flush()
        spot_allocation = FactoryPreorderAllocation(
            preorder_id=preorder.id,
            preorder_item_id=item.id,
            order_id=spot_order.id,
            order_item_id=spot_order_item.id,
            allocated_qty=quantity,
            shipped_qty=0,
            status="RESERVED",
            product_code=item.product_code,
            color=item.color,
            warehouse_region=payload.warehouse_region.strip(),
            warehouse_address=(payload.warehouse_address or "").strip() or None,
            operator_id=operator_id,
            operator_name=operator_name,
        )
        db.add(spot_allocation)
        item.reserved_qty = int(item.reserved_qty or 0) + quantity
        db.add(
            OrderStatusLog(
                order_id=spot_order.id,
                from_status=None,
                to_status="WAIT_FACTORY_SHIPMENT",
                trigger_type="FACTORY_PREORDER_SPOT_ORDER",
                trigger_by=operator_id,
                trigger_by_name=operator_name,
                trigger_remark=f"从备货单 {preorder.preorder_no} 创建现货订单",
            )
        )
        db.flush()
        prepared_rows = [(item, spot_allocation, quantity)]
        resolved_order_ids.add(spot_order.id)
    resolved_order_id = next(iter(resolved_order_ids), None)

    shipment = FactoryPreorderShipment(
        shipment_no=_make_number("FS"),
        preorder_id=preorder_id,
        order_id=resolved_order_id,
        shipment_type="ORDER",
        country=payload.country,
        warehouse_region=payload.warehouse_region.strip(),
        warehouse_address=(payload.warehouse_address or "").strip() or None,
        tracking_no=(payload.tracking_no or "").strip() or None,
        shipping_company=(payload.shipping_company or "").strip() or None,
        shipped_at=payload.shipped_at,
        remark=payload.remark,
        operator_id=operator_id,
        operator_name=operator_name,
    )
    db.add(shipment)
    db.flush()
    for item, allocation, quantity in prepared_rows:
        if allocation is not None:
            allocation.shipped_qty = int(allocation.shipped_qty or 0) + quantity
            item.reserved_qty = int(item.reserved_qty or 0) - quantity
            allocation.status = (
                "SHIPPED"
                if allocation.shipped_qty >= allocation.allocated_qty
                else "PARTIAL_SHIPPED"
            )
        item.shipped_qty = int(item.shipped_qty or 0) + quantity
        db.add(
            FactoryPreorderShipmentItem(
                shipment_id=shipment.id,
                preorder_item_id=item.id,
                allocation_id=allocation.id if allocation else None,
                quantity=quantity,
            )
        )

    touched_order_ids = {allocation.order_id for _, allocation, _ in prepared_rows if allocation is not None}
    for order_id in touched_order_ids:
        child_order = (
            db.query(Order)
            .filter(Order.id == order_id)
            .with_for_update()
            .first()
        )
        if child_order is None or child_order.is_cancelled == 1:
            continue
        child_items = db.query(OrderItem).filter(OrderItem.order_id == order_id).all()
        required_qty = sum(int(item.quantity or 0) for item in child_items)
        shipped_qty = sum(
            int(row.shipped_qty or 0)
            for row in db.query(FactoryPreorderAllocation).filter(
                FactoryPreorderAllocation.order_id == order_id,
                FactoryPreorderAllocation.status != "RELEASED",
            ).all()
        )
        if required_qty > 0 and shipped_qty >= required_qty and child_order.current_status in {
            "CREATED", "SCHEDULING", "IN_PRODUCTION", "WAIT_FACTORY_SHIPMENT"
        }:
            old_status = child_order.current_status
            child_order.current_status = "FACTORY_SHIPPED"
            child_order.factory_ship_date = payload.shipped_at
            db.add(
                OrderStatusLog(
                    order_id=child_order.id,
                    from_status=old_status,
                    to_status="FACTORY_SHIPPED",
                    trigger_type="FACTORY_PREORDER_SHIPMENT",
                    trigger_by=operator_id,
                    trigger_by_name=operator_name,
                    trigger_remark=f"工厂备货子订单发货：{shipment.shipment_no}",
                )
            )

    _refresh_factory_preorder_rollup(
        db,
        preorder,
        operator_id=operator_id,
        operator_name=operator_name,
    )
    db.commit()
    return get_factory_preorder_detail(db, preorder_id)


def get_order_factory_preorder_availability(
    db: Session,
    order_id: int,
) -> OrderFactoryPreorderAvailabilityResponse | None:
    order = db.query(Order).filter(Order.id == order_id).first()
    if order is None:
        return None
    order_items = db.query(OrderItem).filter(OrderItem.order_id == order_id).order_by(OrderItem.id.asc()).all()
    candidate_query = (
        db.query(FactoryPreorderItem, FactoryPreorder)
        .join(FactoryPreorder, FactoryPreorder.id == FactoryPreorderItem.preorder_id)
        .filter(FactoryPreorder.status == "ACTIVE")
    )
    if order.requested_factory_preorder_id is not None:
        candidate_query = candidate_query.filter(
            FactoryPreorder.id == order.requested_factory_preorder_id
        )
    candidates = candidate_query.order_by(FactoryPreorder.preorder_date.asc(), FactoryPreorder.id.asc()).all()
    preorder_ids = {preorder.id for _, preorder in candidates}
    items_by_preorder: dict[int, list[FactoryPreorderItem]] = {}
    for candidate_item, candidate_preorder in candidates:
        items_by_preorder.setdefault(candidate_preorder.id, []).append(candidate_item)
    payments_by_preorder: dict[int, list[FactoryPreorderPayment]] = {}
    child_orders_by_preorder: dict[int, list[Order]] = {}
    if preorder_ids:
        for payment in db.query(FactoryPreorderPayment).filter(
            FactoryPreorderPayment.preorder_id.in_(preorder_ids)
        ).all():
            payments_by_preorder.setdefault(payment.preorder_id, []).append(payment)
        for child_order in db.query(Order).filter(Order.factory_preorder_id.in_(preorder_ids)).all():
            child_orders_by_preorder.setdefault(child_order.factory_preorder_id, []).append(child_order)

    result_items = []
    for order_item in order_items:
        options = []
        for item, preorder in candidates:
            if not _factory_preorder_country_matches(preorder.country, order.country):
                continue
            if _normalize_lookup(item.product_code) != _normalize_lookup(order_item.product_code):
                continue
            if _normalize_lookup(item.color) != _normalize_lookup(order_item.color):
                continue
            available_qty = _item_available_qty(item)
            _, _, payment_status = _payment_totals(
                payments_by_preorder.get(preorder.id, []),
                _adjusted_total_amount(preorder.total_amount, items_by_preorder.get(preorder.id, [])),
            )
            payment_status = _factory_preorder_payment_status(
                payment_status,
                child_orders_by_preorder.get(preorder.id, []),
                auto_paid=bool(preorder.auto_paid),
            )
            options.append(
                FactoryPreorderAvailableOption(
                    preorder_id=preorder.id,
                    preorder_no=preorder.preorder_no,
                    preorder_item_id=item.id,
                    supplier_name=preorder.supplier_name,
                    country=preorder.country,
                    product_code=item.product_code,
                    color=item.color,
                    planned_qty=item.planned_qty,
                    produced_qty=item.produced_qty,
                    stopped_qty=item.stopped_qty,
                    reserved_qty=item.reserved_qty,
                    shipped_qty=item.shipped_qty,
                    available_qty=available_qty,
                    remaining_production_qty=_item_remaining_production_qty(item),
                    unit_price=item.unit_price,
                    expected_completion_date=preorder.expected_completion_date,
                    payment_status=payment_status,
                )
            )
        result_items.append(
            OrderFactoryPreorderAvailabilityItem(
                order_item_id=order_item.id,
                product_name=order_item.product_name,
                product_code=order_item.product_code,
                color=order_item.color,
                quantity=order_item.quantity,
                options=options,
            )
        )
    return OrderFactoryPreorderAvailabilityResponse(
        order_id=order.id,
        order_no=order.order_no,
        supplier_name=order.supplier_name,
        items=result_items,
    )


def reserve_order_factory_preorders(
    db: Session,
    order: Order,
    allocations,
    *,
    operator_id: int | None,
    operator_name: str | None,
) -> tuple[int | None, str]:
    if not allocations:
        if order.requested_factory_preorder_id is not None:
            raise ValueError("PREORDER_REQUEST_ALLOCATION_REQUIRED")
        return None, "DIRECT_PURCHASE"
    order_items = {
        item.id: item for item in db.query(OrderItem).filter(OrderItem.order_id == order.id).all()
    }
    seen_allocations: set[tuple[int, int]] = set()
    allocated_by_order_item: dict[int, int] = {}
    selected_preorder_id: int | None = None
    selected_supplier_key: str | None = None
    selected_supplier_name: str | None = None
    allocated_total = 0
    for request in allocations:
        allocation_key = (int(request.order_item_id), int(request.preorder_item_id))
        if allocation_key in seen_allocations:
            raise ValueError("DUPLICATE_ORDER_ITEM_ALLOCATION")
        seen_allocations.add(allocation_key)
        order_item = order_items.get(request.order_item_id)
        if order_item is None:
            raise ValueError("ORDER_ITEM_NOT_FOUND")
        allocated_by_order_item[order_item.id] = (
            allocated_by_order_item.get(order_item.id, 0) + int(request.quantity)
        )
        if allocated_by_order_item[order_item.id] > int(order_item.quantity or 0):
            raise ValueError("ALLOCATION_EXCEEDS_ORDER_QUANTITY")
        existing = db.query(FactoryPreorderAllocation).filter(
            FactoryPreorderAllocation.order_item_id == order_item.id,
            FactoryPreorderAllocation.preorder_item_id == request.preorder_item_id,
        ).first()
        if existing is not None:
            raise ValueError("DUPLICATE_ORDER_ITEM_ALLOCATION")
        preorder_item = (
            db.query(FactoryPreorderItem)
            .filter(FactoryPreorderItem.id == request.preorder_item_id)
            .with_for_update()
            .first()
        )
        if preorder_item is None:
            raise ValueError("PREORDER_ITEM_NOT_FOUND")
        preorder = (
            db.query(FactoryPreorder)
            .filter(
                FactoryPreorder.id == preorder_item.preorder_id,
                FactoryPreorder.status == "ACTIVE",
            )
            .first()
        )
        if preorder is None:
            raise ValueError("PREORDER_NOT_ACTIVE")
        if (
            order.requested_factory_preorder_id is not None
            and preorder.id != order.requested_factory_preorder_id
        ):
            raise ValueError("PREORDER_REQUEST_PARENT_MISMATCH")
        if not _factory_preorder_country_matches(preorder.country, order.country):
            raise ValueError("PREORDER_COUNTRY_MISMATCH")
        supplier_key = _normalize_lookup(preorder.supplier_name)
        if selected_supplier_key is None:
            selected_preorder_id = preorder.id
            selected_supplier_key = supplier_key
            selected_supplier_name = preorder.supplier_name
        elif selected_supplier_key != supplier_key:
            raise ValueError("PREORDER_SUPPLIER_MISMATCH")
        elif selected_preorder_id != preorder.id:
            raise ValueError("PREORDER_PARENT_MISMATCH")
        if (
            _normalize_lookup(preorder_item.product_code) != _normalize_lookup(order_item.product_code)
            or _normalize_lookup(preorder_item.color) != _normalize_lookup(order_item.color)
        ):
            raise ValueError("PREORDER_SKU_MISMATCH")
        if request.available_qty is not None:
            production_increment = _apply_purchase_confirmed_available_qty(
                preorder_item,
                int(request.available_qty),
            )
            if production_increment:
                db.add(
                    FactoryPreorderProduction(
                        preorder_id=preorder.id,
                        preorder_item_id=preorder_item.id,
                        quantity=production_increment,
                        completed_at=datetime.now(),
                        remark="采购确认现场库存补录",
                        operator_id=operator_id,
                        operator_name=operator_name,
                    )
                )
        if request.quantity > _item_available_qty(preorder_item):
            raise ValueError("PREORDER_AVAILABLE_NOT_ENOUGH")
        preorder_item.reserved_qty = int(preorder_item.reserved_qty or 0) + request.quantity
        allocated_total += request.quantity
        db.add(
            FactoryPreorderAllocation(
                preorder_id=preorder.id,
                preorder_item_id=preorder_item.id,
                order_id=order.id,
                order_item_id=order_item.id,
                allocated_qty=request.quantity,
                shipped_qty=0,
                status="RESERVED",
                product_code=order_item.product_code,
                color=order_item.color,
                warehouse_region=order.erp_warehouse_region,
                warehouse_address=order.erp_warehouse_address,
                operator_id=operator_id,
                operator_name=operator_name,
            )
        )
    db.flush()
    order_total = sum(int(item.quantity or 0) for item in order_items.values())
    # Keep the legacy order header quantity aligned with the confirmed child-item quantity.
    # The original demand remains on OrderItem.original_quantity when procurement reduced it.
    order.quantity = order_total
    order.supplier_name = selected_supplier_name
    purchase_source = "FACTORY_PREORDER" if allocated_total >= order_total else "MIXED"
    return selected_preorder_id, purchase_source


def release_order_factory_preorders(
    db: Session,
    order_id: int,
) -> None:
    allocations = (
        db.query(FactoryPreorderAllocation)
        .filter(
            FactoryPreorderAllocation.order_id == order_id,
            FactoryPreorderAllocation.status.in_(ACTIVE_ALLOCATION_STATUSES),
        )
        .with_for_update()
        .all()
    )
    for allocation in allocations:
        remaining = max(0, int(allocation.allocated_qty or 0) - int(allocation.shipped_qty or 0))
        if remaining:
            item = (
                db.query(FactoryPreorderItem)
                .filter(FactoryPreorderItem.id == allocation.preorder_item_id)
                .with_for_update()
                .first()
            )
            if item is not None:
                item.reserved_qty = max(0, int(item.reserved_qty or 0) - remaining)
        allocation.status = "RELEASED"
        allocation.released_at = datetime.now()
    db.flush()


def list_order_factory_preorder_allocations(
    db: Session,
    order_id: int,
) -> list[FactoryPreorderAllocationResponse]:
    rows = (
        db.query(FactoryPreorderAllocation)
        .filter(FactoryPreorderAllocation.order_id == order_id)
        .order_by(FactoryPreorderAllocation.id.asc())
        .all()
    )
    order = db.query(Order).filter(Order.id == order_id).first()
    order_no = order.order_no if order else None
    preorder_ids = {row.preorder_id for row in rows}
    preorder_by_id = {
        preorder.id: preorder
        for preorder in db.query(FactoryPreorder).filter(FactoryPreorder.id.in_(preorder_ids)).all()
    } if preorder_ids else {}
    return [
        _build_allocation_response(row, order_no, preorder_by_id.get(row.preorder_id))
        for row in rows
    ]


def get_order_factory_preorder_context(db: Session, order_id: int) -> dict | None:
    order = db.query(Order).filter(Order.id == order_id).first()
    if order is None or order.factory_preorder_id is None:
        return None
    detail = get_factory_preorder_detail(db, order.factory_preorder_id)
    if detail is None:
        return None

    allocations = [row for row in detail.allocations if row.order_id == order_id]
    allocation_ids = {row.id for row in allocations}
    preorder_item_ids = {row.preorder_item_id for row in allocations}
    productions = [
        row for row in detail.productions if row.preorder_item_id in preorder_item_ids
    ]
    shipments = [
        row
        for row in detail.shipments
        if row.order_id == order_id
        or any(item.allocation_id in allocation_ids for item in row.items)
    ]
    return {
        "id": detail.id,
        "preorder_no": detail.preorder_no,
        "supplier_name": detail.supplier_name,
        "status": detail.status,
        "purchase_source": order.purchase_source,
        "total_amount": detail.total_amount,
        "prepaid_amount": detail.prepaid_amount,
        "total_paid_amount": detail.total_paid_amount,
        "payment_status": order.payment_status,
        "factory_payment_status": detail.payment_status,
        "expected_completion_date": detail.expected_completion_date,
        "items": [
            item.model_dump()
            for item in detail.items
            if item.id in preorder_item_ids
        ],
        "allocations": [row.model_dump() for row in allocations],
        "productions": [row.model_dump() for row in productions],
        "shipments": [row.model_dump() for row in shipments],
        "payments": [row.model_dump() for row in detail.payments],
    }
