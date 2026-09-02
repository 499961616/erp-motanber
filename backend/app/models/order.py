from datetime import datetime

from sqlalchemy import BigInteger, DateTime, DECIMAL, ForeignKey, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class Order(Base):
    __tablename__ = "biz_order"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    order_no: Mapped[str] = mapped_column(String(50), nullable=False, unique=True)
    submit_user_id: Mapped[int] = mapped_column(ForeignKey("sys_user.id"), nullable=False)
    submit_user_name: Mapped[str] = mapped_column(String(50), nullable=False)
    order_date: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    product_name: Mapped[str] = mapped_column(String(100), nullable=False)
    product_code: Mapped[str] = mapped_column(String(100), nullable=False)
    goods_name: Mapped[str] = mapped_column(String(200), nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    color: Mapped[str] = mapped_column(String(50), nullable=False)
    country: Mapped[str] = mapped_column(String(50), nullable=False)
    erp_warehouse_region: Mapped[str] = mapped_column(String(100), nullable=False)
    erp_warehouse_address: Mapped[str | None] = mapped_column(String(120), nullable=True)
    supplier_name: Mapped[str | None] = mapped_column(String(100), nullable=True)
    requested_factory_preorder_id: Mapped[int | None] = mapped_column(
        ForeignKey("biz_factory_preorder.id"), nullable=True
    )
    factory_preorder_id: Mapped[int | None] = mapped_column(
        ForeignKey("biz_factory_preorder.id"), nullable=True
    )
    purchase_source: Mapped[str | None] = mapped_column(String(30), nullable=True)
    order_amount: Mapped[float | None] = mapped_column(DECIMAL(12, 2), nullable=True)
    first_leg_fee_amount: Mapped[float | None] = mapped_column(DECIMAL(12, 2), nullable=True)
    purchase_confirm_status: Mapped[int] = mapped_column(nullable=False, default=0)
    current_status: Mapped[str] = mapped_column(String(50), nullable=False)
    factory_ship_date: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    domestic_shipping_status: Mapped[str | None] = mapped_column(String(50), nullable=True)
    domestic_sea_fee: Mapped[float | None] = mapped_column(DECIMAL(12, 2), nullable=True)
    domestic_land_fee: Mapped[float | None] = mapped_column(DECIMAL(12, 2), nullable=True)
    domestic_fee_unit_price: Mapped[float | None] = mapped_column(DECIMAL(12, 2), nullable=True)
    domestic_logistics_company: Mapped[str | None] = mapped_column(String(100), nullable=True)
    erp_shipping_no: Mapped[str | None] = mapped_column(String(100), nullable=True)
    erp_departure_time: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    erp_expected_arrival_time: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    erp_warehouse_arrival_time: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    erp_storage_no: Mapped[str | None] = mapped_column(String(100), nullable=True)
    remark: Mapped[str | None] = mapped_column(String(500), nullable=True)
    payment_status: Mapped[str | None] = mapped_column(String(50), nullable=True)
    is_cancelled: Mapped[int] = mapped_column(nullable=False, default=0)
    cancel_reason: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_by: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    updated_by: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False
    )
