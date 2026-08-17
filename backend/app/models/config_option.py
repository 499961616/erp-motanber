from datetime import datetime

from sqlalchemy import BigInteger, DateTime, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class ConfigOption(Base):
    __tablename__ = "biz_config_option"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    config_type: Mapped[str] = mapped_column(String(50), nullable=False)
    config_key: Mapped[str] = mapped_column(String(100), nullable=False)
    config_value: Mapped[str] = mapped_column(String(255), nullable=False)
    country_value: Mapped[str | None] = mapped_column(String(50), nullable=True)
    warehouse_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    warehouse_address: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    receiver_address: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    return_address: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    erp_name: Mapped[str | None] = mapped_column(String(100), nullable=True)
    erp_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    sort_no: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    status: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    remark: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_by: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    updated_by: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )


