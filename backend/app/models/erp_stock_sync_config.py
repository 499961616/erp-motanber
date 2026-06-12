from datetime import datetime

from sqlalchemy import BigInteger, DateTime, ForeignKey, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class ErpStockSyncConfig(Base):
    __tablename__ = "erp_stock_sync_config"

    config_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("sys_api_config.id"),
        primary_key=True,
    )
    login_url: Mapped[str] = mapped_column(String(255), nullable=False)
    stock_url: Mapped[str] = mapped_column(String(255), nullable=False)
    account: Mapped[str] = mapped_column(String(255), nullable=False)
    password: Mapped[str] = mapped_column(String(255), nullable=False)
    captcha_account: Mapped[str | None] = mapped_column(String(255), nullable=True)
    captcha_password: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )
