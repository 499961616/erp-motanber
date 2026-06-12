from datetime import datetime

from sqlalchemy import BigInteger, DateTime, Integer, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class InventoryStock(Base):
    __tablename__ = "biz_inventory_stock"
    __table_args__ = (
        UniqueConstraint("product_code", "color", "country", "warehouse_region", name="uk_inventory_stock_sku_warehouse"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    product_code: Mapped[str] = mapped_column(String(100), nullable=False)
    color: Mapped[str] = mapped_column(String(50), nullable=False)
    country: Mapped[str] = mapped_column(String(50), nullable=False)
    warehouse_region: Mapped[str] = mapped_column(String(100), nullable=False)
    current_qty: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    in_transit_qty: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    remark: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )
