from datetime import datetime

from sqlalchemy import BigInteger, DateTime, ForeignKey, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class OrderTrackingNo(Base):
    __tablename__ = "biz_order_tracking_no"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("biz_order.id"), nullable=False)
    tracking_no: Mapped[str] = mapped_column(String(100), nullable=False)
    shipping_company: Mapped[str | None] = mapped_column(String(100), nullable=True)
    transit_warehouse_code: Mapped[str | None] = mapped_column(String(50), nullable=True)
    tracking_status: Mapped[str | None] = mapped_column(String(50), nullable=True)
    tracking_remark: Mapped[str | None] = mapped_column(String(255), nullable=True)
    logistics_remark: Mapped[str | None] = mapped_column(String(255), nullable=True)
    signed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    is_deleted: Mapped[int] = mapped_column(nullable=False, default=0)
    created_by: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    updated_by: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )
