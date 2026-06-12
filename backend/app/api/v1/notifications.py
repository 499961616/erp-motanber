from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.auth import get_current_user
from app.core.database import get_db
from app.models.order import Order
from app.models.user import User
from app.schemas.notification import (
    NotificationBatchReadResponse,
    NotificationItem,
    NotificationListResponse,
    NotificationReadResponse,
)
from app.services.notification_service import (
    list_user_notifications,
    mark_all_notifications_read,
    mark_notification_read,
)


router = APIRouter()


def _build_notification_item(db: Session, item) -> NotificationItem:
    order_no = None
    if item.order_id:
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
        notify_title=item.notify_title,
        notify_content=item.notify_content,
        send_status=item.send_status,
        is_read=item.is_read,
        read_at=item.read_at,
        created_at=item.created_at,
    )


@router.get("", response_model=NotificationListResponse)
def get_notifications(
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=100),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    items, total, unread_total = list_user_notifications(db, user=user, page=page, page_size=page_size)
    return NotificationListResponse(
        items=[_build_notification_item(db, item) for item in items],
        total=total,
        unread_total=unread_total,
    )


@router.put("/{notification_id}/read", response_model=NotificationReadResponse)
def read_notification(
    notification_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    item = mark_notification_read(db, user=user, notification_id=notification_id)
    if item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Notification not found")
    return NotificationReadResponse(item=_build_notification_item(db, item))


@router.put("/read-all", response_model=NotificationBatchReadResponse)
def read_all_notifications(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    updated_count = mark_all_notifications_read(db, user=user)
    return NotificationBatchReadResponse(updated_count=updated_count)
