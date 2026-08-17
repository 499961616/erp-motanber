from datetime import datetime

from sqlalchemy import BigInteger, DateTime, ForeignKey, String, Text, func, text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class NotifyRecord(Base):
    __tablename__ = 'biz_notify_record'

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    order_id: Mapped[int | None] = mapped_column(ForeignKey('biz_order.id'), nullable=True)
    notify_type: Mapped[str] = mapped_column(String(50), nullable=False)
    receiver_user_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    receiver_role: Mapped[str | None] = mapped_column(String(50), nullable=True)
    notify_channel: Mapped[str] = mapped_column(String(50), nullable=False)
    popup_required: Mapped[int] = mapped_column(nullable=False, default=0, server_default=text('0'))
    sender_user_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    sender_name: Mapped[str | None] = mapped_column(String(50), nullable=True)
    notify_title: Mapped[str] = mapped_column(String(255), nullable=False)
    notify_content: Mapped[str | None] = mapped_column(Text, nullable=True)
    send_status: Mapped[str] = mapped_column(String(50), nullable=False)
    is_read: Mapped[int] = mapped_column(nullable=False, default=0)
    read_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    error_message: Mapped[str | None] = mapped_column(String(500), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)
