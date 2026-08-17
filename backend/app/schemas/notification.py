from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class NotificationItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    order_id: int | None = None
    order_no: str | None = None
    notify_type: str
    receiver_user_id: int | None = None
    receiver_role: str | None = None
    notify_channel: str
    popup_required: int = 0
    sender_user_id: int | None = None
    sender_name: str | None = None
    notify_title: str
    notify_content: str | None = None
    send_status: str
    is_read: int
    read_at: datetime | None = None
    created_at: datetime


class NotificationListResponse(BaseModel):
    items: list[NotificationItem]
    total: int
    unread_total: int


class NotificationReadResponse(BaseModel):
    item: NotificationItem


class NotificationBatchReadResponse(BaseModel):
    updated_count: int


class AdminNotificationCreateRequest(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    content: str = Field(min_length=1, max_length=2000)
    target_scope: Literal['OPERATIONS', 'PURCHASER', 'BOTH']


class AdminNotificationCreateResponse(BaseModel):
    created_count: int
