from datetime import datetime

from sqlalchemy import BigInteger, DateTime, Integer, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class InventoryStock(Base):
    __tablename__ = "biz_inventory_stock"
    __table_args__ = (
        UniqueConstraint(
            "product_code",
            "color",
            "country",
            "warehouse_region",
            "external_warehouse_name",
            name="uk_inventory_stock_sku_warehouse",
        ),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    product_code: Mapped[str] = mapped_column(String(100), nullable=False)
    color: Mapped[str] = mapped_column(String(50), nullable=False)
    country: Mapped[str] = mapped_column(String(50), nullable=False)
    warehouse_region: Mapped[str] = mapped_column(String(100), nullable=False)
    external_warehouse_name: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    current_qty: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    in_transit_qty: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    # 已废弃：认领逻辑已迁移至 InventoryClaim 表，以下三个字段保留仅为兼容旧数据，请勿再写入或依赖。
    claimed_by_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    # 已废弃：认领逻辑见 InventoryClaim 表，保留仅为兼容旧数据。
    claimed_by_name: Mapped[str | None] = mapped_column(String(50), nullable=True)
    # 已废弃：认领逻辑见 InventoryClaim 表，保留仅为兼容旧数据。
    claimed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    dashboard_visible: Mapped[int] = mapped_column(Integer, nullable=False, default=1, server_default="1")
    remark: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )
