from datetime import datetime

from sqlalchemy import BigInteger, DateTime, ForeignKey, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class OrderTrackingLog(Base):
    __tablename__ = "biz_order_tracking_log"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("biz_order.id"), nullable=False)
    tracking_id: Mapped[int] = mapped_column(ForeignKey("biz_order_tracking_no.id"), nullable=False)
    action_type: Mapped[str] = mapped_column(String(50), nullable=False)
    old_status: Mapped[str | None] = mapped_column(String(50), nullable=True)
    new_status: Mapped[str | None] = mapped_column(String(50), nullable=True)
    old_remark: Mapped[str | None] = mapped_column(String(255), nullable=True)
    new_remark: Mapped[str | None] = mapped_column(String(255), nullable=True)
    old_signed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    new_signed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    operator_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    operator_name: Mapped[str | None] = mapped_column(String(50), nullable=True)
    source_payload: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)
