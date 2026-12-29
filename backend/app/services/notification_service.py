from datetime import datetime, timedelta

from sqlalchemy import case, func, or_
from sqlalchemy.orm import Session, joinedload

from app.core.auth import get_user_role_codes
from app.models.notify_record import NotifyRecord
from app.models.order import Order
from app.models.user import User
from app.models.user_role import UserRole


STATUS_LABELS = {
    "CREATED": "已下单",
    "SCHEDULING": "排产中",
    "IN_PRODUCTION": "生产中",
    "WAIT_FACTORY_SHIPMENT": "待工厂发货",
    "READY_STOCK_DIRECT": "现货直发",
    "FACTORY_SHIPPED": "工厂已发货",
    "ARRIVED_DOMESTIC_WAREHOUSE": "已到国内仓",
    "OVERSEAS_SHIPPED": "海外已发货",
    "OVERSEAS_ARRIVED": "海外已到仓",
    "OVERSEAS_WAREHOUSE_CONFIRMED": "海外仓入仓已确认",
    "DOMESTIC_FINISHED": "已完成",
    "VOID_REQUESTED": "作废申请中",
    "VOIDED": "已作废",
    "CANCELLED": "已取消",
}


ADMIN_NOTIFICATION_TARGET_ROLES = {
    'OPERATIONS': {'user'},
    'PURCHASER': {'purchaser'},
    'BOTH': {'user', 'purchaser'},
}


def _format_status(status: str | None) -> str:
    if not status:
        return "初始状态"
    return STATUS_LABELS.get(status, status)


def _list_status_notification_receivers(db: Session, order: Order) -> list[User]:
    users = (
        db.query(User)
        .options(joinedload(User.user_roles).joinedload(UserRole.role))
        .filter(User.status == 1)
        .all()
    )

    result = []
    for user in users:
        role_codes = get_user_role_codes(user)
        if user.id == order.submit_user_id or role_codes.intersection({"admin", "purchaser"}):
            result.append(user)
    return result


def create_status_change_notifications(
    db: Session,
    *,
    order: Order,
    from_status: str | None,
    to_status: str | None,
    trigger_by: int | None,
    trigger_by_name: str | None,
    trigger_type: str,
    trigger_remark: str | None,
):
    actor_name = trigger_by_name or "系统"
    from_status_label = _format_status(from_status)
    to_status_label = _format_status(to_status)
    remark_text = f"。说明：{trigger_remark}" if trigger_remark else ""
    trigger_text = {
        "ACTION": "按钮操作",
        "LOGISTICS": "物流更新",
        "MANUAL": "手动操作",
        "ERP": "ERP同步",
        "SYSTEM": "系统自动",
    }.get(trigger_type, "系统操作")

    title = f"订单状态更新：{order.order_no}"
    content = (
        f"{actor_name}通过{trigger_text}，将订单「{order.order_no}」状态从「{from_status_label}」"
        f"更新为「{to_status_label}」{remark_text}"
    )

    receivers = _list_status_notification_receivers(db, order)
    for receiver in receivers:
        if trigger_by is not None and receiver.id == trigger_by:
            continue
        receiver_roles = sorted(get_user_role_codes(receiver))
        db.add(
            NotifyRecord(
                order_id=order.id,
                notify_type="ORDER_STATUS_CHANGED",
                receiver_user_id=receiver.id,
                receiver_role=",".join(receiver_roles) if receiver_roles else None,
                notify_channel="INTERNAL",
                notify_title=title,
                notify_content=content,
                send_status="SENT",
                is_read=0,
                )
        )


def create_purchase_confirm_notification(
    db: Session,
    *,
    order: Order,
    operator_id: int | None,
    operator_name: str | None,
):
    if order.submit_user_id == operator_id:
        return

    actor_name = operator_name or "系统"
    db.add(
        NotifyRecord(
            order_id=order.id,
            notify_type="ORDER_PURCHASE_CONFIRMED",
            receiver_user_id=order.submit_user_id,
            receiver_role="user",
            notify_channel="INTERNAL",
            notify_title=f"订单已采购确认：{order.order_no}",
            notify_content=f"{actor_name}已确认你的订单「{order.order_no}」，订单现在可以进入后续排产或发货流程。",
            send_status="SENT",
            is_read=0,
        )
    )


def _list_internal_notification_receivers(db: Session, role_codes: set[str]) -> list[User]:
    users = (
        db.query(User)
        .options(joinedload(User.user_roles).joinedload(UserRole.role))
        .filter(User.status == 1)
        .all()
    )
    return [user for user in users if get_user_role_codes(user).intersection(role_codes)]


def create_admin_notifications(
    db: Session,
    *,
    sender: User,
    title: str,
    content: str,
    target_scope: str,
) -> int:
    role_codes = ADMIN_NOTIFICATION_TARGET_ROLES.get(target_scope)
    if role_codes is None:
        raise ValueError('INVALID_TARGET_SCOPE')

    receivers = _list_internal_notification_receivers(db, role_codes)
    sender_name = sender.real_name or sender.username or '\u7cfb\u7edf'
    created_count = 0

    for receiver in receivers:
        receiver_roles = sorted(get_user_role_codes(receiver))
        db.add(
            NotifyRecord(
                order_id=None,
                notify_type='ADMIN_MANUAL_NOTICE',
                receiver_user_id=receiver.id,
                receiver_role=','.join(receiver_roles) if receiver_roles else None,
                notify_channel='INTERNAL',
                popup_required=1,
                sender_user_id=sender.id,
                sender_name=sender_name,
                notify_title=title,
                notify_content=content,
                send_status='SENT',
                is_read=0,
            )
        )
        created_count += 1

    return created_count


def create_captcha_balance_low_notifications(
    db: Session,
    *,
    account: str,
    balance_points: int,
    threshold: int = 100,
) -> bool:
    title = f"冰拓打码平台余额不足：{account}"
    content = f"冰拓打码平台账号 {account} 当前剩余点数 {balance_points}，已低于预警阈值 {threshold}，请及时充值。"
    created = False
    dedupe_since = datetime.now() - timedelta(hours=12)

    for receiver in _list_internal_notification_receivers(db, {"admin", "purchaser"}):
        exists = (
            db.query(NotifyRecord.id)
            .filter(
                NotifyRecord.notify_type == "CAPTCHA_BALANCE_LOW",
                NotifyRecord.receiver_user_id == receiver.id,
                NotifyRecord.notify_title == title,
                NotifyRecord.created_at >= dedupe_since,
            )
            .first()
        )
        if exists is not None:
            continue

        receiver_roles = sorted(get_user_role_codes(receiver))
        db.add(
            NotifyRecord(
                order_id=None,
                notify_type="CAPTCHA_BALANCE_LOW",
                receiver_user_id=receiver.id,
                receiver_role=",".join(receiver_roles) if receiver_roles else None,
                notify_channel="INTERNAL",
                notify_title=title,
                notify_content=content,
                send_status="SENT",
                is_read=0,
            )
        )
        created = True

    return created


def _user_notifications(db: Session, user: User):
    latest_order_notification_ids = (
        db.query(func.max(NotifyRecord.id).label("id"))
        .filter(
            NotifyRecord.notify_channel == "INTERNAL",
            NotifyRecord.receiver_user_id == user.id,
            NotifyRecord.order_id.is_not(None),
        )
        .group_by(NotifyRecord.order_id)
        .subquery()
    )

    return (
        db.query(NotifyRecord)
        .filter(
            NotifyRecord.notify_channel == "INTERNAL",
            NotifyRecord.receiver_user_id == user.id,
            or_(
                NotifyRecord.order_id.is_(None),
                NotifyRecord.id.in_(db.query(latest_order_notification_ids.c.id)),
            ),
        )
    )


def count_unread_notifications(db: Session, user: User) -> int:
    return _user_notifications(db, user).filter(NotifyRecord.is_read != 1).with_entities(func.count()).scalar()


def list_user_notifications(db: Session, *, user: User, page: int, page_size: int):
    query = _user_notifications(db, user)
    total, unread_total = query.with_entities(
        func.count(), func.count(case((NotifyRecord.is_read != 1, 1)))
    ).one()
    items = (query.order_by(NotifyRecord.created_at.desc(), NotifyRecord.id.desc())
             .offset((page - 1) * page_size).limit(page_size).all())
    return items, total, unread_total


def list_popup_pending_notifications(db: Session, *, user: User):
    query = (
        db.query(NotifyRecord)
        .filter(
            NotifyRecord.notify_channel == 'INTERNAL',
            NotifyRecord.receiver_user_id == user.id,
            NotifyRecord.popup_required == 1,
            NotifyRecord.is_read != 1,
        )
        .order_by(NotifyRecord.created_at.asc(), NotifyRecord.id.asc())
    )
    items = query.all()
    total = len(items)
    return items, total, total


def get_user_notification(db: Session, *, user: User, notification_id: int) -> NotifyRecord | None:
    return (
        db.query(NotifyRecord)
        .filter(
            NotifyRecord.id == notification_id,
            NotifyRecord.receiver_user_id == user.id,
            NotifyRecord.notify_channel == "INTERNAL",
        )
        .first()
    )


def mark_notification_read(db: Session, *, user: User, notification_id: int) -> NotifyRecord | None:
    item = get_user_notification(db, user=user, notification_id=notification_id)
    if item is None:
        return None
    if item.is_read != 1:
        item.is_read = 1
        item.read_at = datetime.now()
        db.commit()
        db.refresh(item)
    return item


def mark_all_notifications_read(db: Session, *, user: User) -> int:
    # 与 list_user_notifications 保持一致的去重口径：按订单只取最新一条，
    # 加上所有非订单通知。这样“全部已读”标记的范围与列表可见/未读数一致。
    latest_order_notification_ids = (
        db.query(func.max(NotifyRecord.id).label("id"))
        .filter(
            NotifyRecord.notify_channel == "INTERNAL",
            NotifyRecord.receiver_user_id == user.id,
            NotifyRecord.order_id.is_not(None),
        )
        .group_by(NotifyRecord.order_id)
        .subquery()
    )

    unread_items = (
        db.query(NotifyRecord)
        .filter(
            NotifyRecord.receiver_user_id == user.id,
            NotifyRecord.notify_channel == "INTERNAL",
            NotifyRecord.is_read != 1,
            NotifyRecord.popup_required != 1,
            or_(
                NotifyRecord.order_id.is_(None),
                NotifyRecord.id.in_(db.query(latest_order_notification_ids.c.id)),
            ),
        )
        .all()
    )
    if not unread_items:
        return 0

    read_at = datetime.now()
    for item in unread_items:
        item.is_read = 1
        item.read_at = read_at
    db.commit()
    return len(unread_items)
