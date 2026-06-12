from datetime import datetime

from sqlalchemy import BigInteger, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class ErpStockSyncMapping(Base):
    __tablename__ = "erp_stock_sync_mapping"
    __table_args__ = (
        UniqueConstraint("config_id", "external_warehouse_name", name="uk_erp_sync_mapping_config_external"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    config_id: Mapped[int] = mapped_column(ForeignKey("sys_api_config.id"), nullable=False)
    external_warehouse_name: Mapped[str] = mapped_column(String(120), nullable=False)
    internal_warehouse_region: Mapped[str] = mapped_column(String(100), nullable=False)
    status: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    remark: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )
