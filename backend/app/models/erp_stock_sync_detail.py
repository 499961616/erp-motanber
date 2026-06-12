from datetime import datetime

from sqlalchemy import BigInteger, DateTime, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class ErpStockSyncDetail(Base):
    __tablename__ = "erp_stock_sync_detail"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    job_id: Mapped[int] = mapped_column(ForeignKey("erp_stock_sync_job.id"), nullable=False)
    external_warehouse_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    external_sku: Mapped[str | None] = mapped_column(String(100), nullable=True)
    available_qty: Mapped[int | None] = mapped_column(Integer, nullable=True)
    internal_warehouse_region: Mapped[str | None] = mapped_column(String(100), nullable=True)
    before_qty: Mapped[int | None] = mapped_column(Integer, nullable=True)
    after_qty: Mapped[int | None] = mapped_column(Integer, nullable=True)
    result_status: Mapped[str] = mapped_column(String(20), nullable=False)
    failure_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    raw_payload: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)
