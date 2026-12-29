from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.auth import get_current_user, require_roles
from app.core.database import get_db
from app.models.order import Order
from app.models.user import User
from app.schemas.notification import (
    AdminNotificationCreateRequest,
    AdminNotificationCreateResponse,
    NotificationBatchReadResponse,
    NotificationItem,
    NotificationListResponse,
    NotificationReadResponse,
)
from app.services.notification_service import (
    count_unread_notifications,
    create_admin_notifications,
    list_popup_pending_notifications,
    list_user_notifications,
    mark_all_notifications_read,
    mark_notification_read,
)


router = APIRouter()


def _build_notification_item(db: Session, item, order_numbers: dict[int, str] | None = None) -> NotificationItem:
    order_no = None
    if order_numbers is not None:
        order_no = order_numbers.get(item.order_id)
    elif item.order_id:
        order = db.query(Order.id, Order.order_no).filter(Order.id == item.order_id).first()
        order_no = order.order_no if order else None
    return NotificationItem(
        id=item.id,
        order_id=item.order_id,
        order_no=order_no,
        notify_type=item.notify_type,
        receiver_user_id=item.receiver_user_id,
        receiver_role=item.receiver_role,
        notify_channel=item.notify_channel,
        popup_required=getattr(item, 'popup_required', 0),
        sender_user_id=getattr(item, 'sender_user_id', None),
        sender_name=getattr(item, 'sender_name', None),
        notify_title=item.notify_title,
        notify_content=item.notify_content,
        send_status=item.send_status,
        is_read=item.is_read,
        read_at=item.read_at,
        created_at=item.created_at,
    )


@router.get('', response_model=NotificationListResponse)
def get_notifications(
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=100),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    items, total, unread_total = list_user_notifications(db, user=user, page=page, page_size=page_size)
    order_ids = {item.order_id for item in items if item.order_id}
    order_numbers = {}
    if order_ids:
        order_numbers = dict(db.query(Order.id, Order.order_no).filter(Order.id.in_(order_ids)).all())
    return NotificationListResponse(
        items=[_build_notification_item(db, item, order_numbers) for item in items],
        total=total,
        unread_total=unread_total,
    )


@router.get('/unread-count')
def get_unread_count(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict[str, int]:
    return {"unread_total": count_unread_notifications(db, user)}


@router.get('/popup-pending', response_model=NotificationListResponse)
def get_popup_notifications(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    items, total, unread_total = list_popup_pending_notifications(db, user=user)
    return NotificationListResponse(
        items=[_build_notification_item(db, item) for item in items],
        total=total,
        unread_total=unread_total,
    )


@router.post('/admin-send', response_model=AdminNotificationCreateResponse, status_code=status.HTTP_201_CREATED)
def send_admin_notification(
    payload: AdminNotificationCreateRequest,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles('admin')),
):
    created_count = create_admin_notifications(
        db,
        sender=user,
        title=payload.title,
        content=payload.content,
        target_scope=payload.target_scope,
    )
    if created_count <= 0:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail='No recipients found')
    db.commit()
    return AdminNotificationCreateResponse(created_count=created_count)


@router.put('/{notification_id}/read', response_model=NotificationReadResponse)
def read_notification(
    notification_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    item = mark_notification_read(db, user=user, notification_id=notification_id)
    if item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail='Notification not found')
    return NotificationReadResponse(item=_build_notification_item(db, item))


@router.put('/read-all', response_model=NotificationBatchReadResponse)
def read_all_notifications(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    updated_count = mark_all_notifications_read(db, user=user)
    return NotificationBatchReadResponse(updated_count=updated_count)
