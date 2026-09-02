from datetime import datetime

from sqlalchemy import BigInteger, DateTime, DECIMAL, ForeignKey, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class OrderItem(Base):
    __tablename__ = "biz_order_item"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("biz_order.id"), nullable=False)
    product_name: Mapped[str] = mapped_column(String(100), nullable=False)
    product_code: Mapped[str] = mapped_column(String(100), nullable=False)
    goods_name: Mapped[str] = mapped_column(String(200), nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    overseas_warehouse_received_qty: Mapped[int | None] = mapped_column(Integer, nullable=True)
    warehouse_receipt_previous_qty: Mapped[int | None] = mapped_column(Integer, nullable=True)
    original_quantity: Mapped[int | None] = mapped_column(Integer, nullable=True)
    quantity_change_reason: Mapped[str | None] = mapped_column(String(500), nullable=True)
    quantity_changed_by: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    quantity_changed_by_name: Mapped[str | None] = mapped_column(String(50), nullable=True)
    quantity_changed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    color: Mapped[str] = mapped_column(String(50), nullable=False)
    order_amount: Mapped[float | None] = mapped_column(DECIMAL(12, 2), nullable=True)
    remark: Mapped[str | None] = mapped_column(String(500), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )
