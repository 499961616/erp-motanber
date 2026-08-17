from datetime import datetime

from sqlalchemy import BigInteger, DateTime, ForeignKey, Integer, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class InventoryClaim(Base):
    __tablename__ = "biz_inventory_claim"
    __table_args__ = (
        UniqueConstraint("stock_id", "operator_id", name="uk_inventory_claim_stock_operator"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    stock_id: Mapped[int] = mapped_column(ForeignKey("biz_inventory_stock.id"), nullable=False)
    operator_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    operator_name: Mapped[str | None] = mapped_column(String(50), nullable=True)
    dashboard_visible: Mapped[int] = mapped_column(Integer, nullable=False, default=1, server_default="1")
    claimed_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )
