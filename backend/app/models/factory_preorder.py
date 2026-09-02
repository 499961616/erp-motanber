from datetime import date, datetime

from sqlalchemy import BigInteger, Date, DateTime, DECIMAL, ForeignKey, Integer, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class FactoryPreorder(Base):
    __tablename__ = "biz_factory_preorder"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    preorder_no: Mapped[str] = mapped_column(String(50), nullable=False, unique=True)
    supplier_name: Mapped[str] = mapped_column(String(100), nullable=False)
    country: Mapped[str | None] = mapped_column(String(50), nullable=True)
    preorder_date: Mapped[date] = mapped_column(Date, nullable=False)
    expected_completion_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    currency: Mapped[str] = mapped_column(String(10), nullable=False, default="CNY")
    total_amount: Mapped[float | None] = mapped_column(DECIMAL(14, 2), nullable=True)
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="ACTIVE")
    auto_paid: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    auto_paid_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    remark: Mapped[str | None] = mapped_column(String(500), nullable=True)
    created_by: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    created_by_name: Mapped[str | None] = mapped_column(String(50), nullable=True)
    updated_by: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    updated_by_name: Mapped[str | None] = mapped_column(String(50), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now(), nullable=False
    )


class FactoryPreorderItem(Base):
    __tablename__ = "biz_factory_preorder_item"
    __table_args__ = (
        UniqueConstraint("preorder_id", "product_code", "color", name="uk_factory_preorder_item_sku"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    preorder_id: Mapped[int] = mapped_column(ForeignKey("biz_factory_preorder.id"), nullable=False)
    product_name: Mapped[str] = mapped_column(String(100), nullable=False)
    product_code: Mapped[str] = mapped_column(String(100), nullable=False)
    goods_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    color: Mapped[str] = mapped_column(String(50), nullable=False)
    planned_qty: Mapped[int] = mapped_column(Integer, nullable=False)
    produced_qty: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    stopped_qty: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    released_qty: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    reserved_qty: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    shipped_qty: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    warehouse_received_qty: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    unit_price: Mapped[float | None] = mapped_column(DECIMAL(12, 4), nullable=True)
    remark: Mapped[str | None] = mapped_column(String(500), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now(), nullable=False
    )


class FactoryPreorderProduction(Base):
    __tablename__ = "biz_factory_preorder_production"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    preorder_id: Mapped[int] = mapped_column(ForeignKey("biz_factory_preorder.id"), nullable=False)
    preorder_item_id: Mapped[int] = mapped_column(ForeignKey("biz_factory_preorder_item.id"), nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    completed_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    remark: Mapped[str | None] = mapped_column(String(500), nullable=True)
    operator_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    operator_name: Mapped[str | None] = mapped_column(String(50), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)


class FactoryPreorderStop(Base):
    __tablename__ = "biz_factory_preorder_stop"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    preorder_id: Mapped[int] = mapped_column(ForeignKey("biz_factory_preorder.id"), nullable=False)
    preorder_item_id: Mapped[int] = mapped_column(ForeignKey("biz_factory_preorder_item.id"), nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    reason: Mapped[str] = mapped_column(String(100), nullable=False)
    remark: Mapped[str | None] = mapped_column(String(500), nullable=True)
    operator_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    operator_name: Mapped[str | None] = mapped_column(String(50), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)


class FactoryPreorderPayment(Base):
    __tablename__ = "biz_factory_preorder_payment"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    preorder_id: Mapped[int] = mapped_column(ForeignKey("biz_factory_preorder.id"), nullable=False)
    payment_type: Mapped[str] = mapped_column(String(30), nullable=False)
    amount: Mapped[float] = mapped_column(DECIMAL(14, 2), nullable=False)
    paid_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    payment_method: Mapped[str | None] = mapped_column(String(50), nullable=True)
    reference_no: Mapped[str | None] = mapped_column(String(100), nullable=True)
    remark: Mapped[str | None] = mapped_column(String(500), nullable=True)
    operator_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    operator_name: Mapped[str | None] = mapped_column(String(50), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)


class FactoryPreorderAllocation(Base):
    __tablename__ = "biz_factory_preorder_allocation"
    __table_args__ = (
        UniqueConstraint("order_item_id", "preorder_item_id", name="uk_factory_preorder_allocation_item"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    preorder_id: Mapped[int] = mapped_column(ForeignKey("biz_factory_preorder.id"), nullable=False)
    preorder_item_id: Mapped[int] = mapped_column(ForeignKey("biz_factory_preorder_item.id"), nullable=False)
    order_id: Mapped[int] = mapped_column(ForeignKey("biz_order.id"), nullable=False)
    order_item_id: Mapped[int] = mapped_column(ForeignKey("biz_order_item.id"), nullable=False)
    allocated_qty: Mapped[int] = mapped_column(Integer, nullable=False)
    shipped_qty: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    warehouse_received_qty: Mapped[int | None] = mapped_column(Integer, nullable=True)
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="RESERVED")
    product_code: Mapped[str] = mapped_column(String(100), nullable=False)
    color: Mapped[str] = mapped_column(String(50), nullable=False)
    warehouse_region: Mapped[str | None] = mapped_column(String(100), nullable=True)
    warehouse_address: Mapped[str | None] = mapped_column(String(120), nullable=True)
    operator_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    operator_name: Mapped[str | None] = mapped_column(String(50), nullable=True)
    released_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now(), nullable=False
    )


class FactoryPreorderShipment(Base):
    __tablename__ = "biz_factory_preorder_shipment"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    shipment_no: Mapped[str] = mapped_column(String(50), nullable=False, unique=True)
    preorder_id: Mapped[int] = mapped_column(ForeignKey("biz_factory_preorder.id"), nullable=False)
    order_id: Mapped[int | None] = mapped_column(ForeignKey("biz_order.id"), nullable=True)
    shipment_type: Mapped[str] = mapped_column(String(30), nullable=False)
    country: Mapped[str | None] = mapped_column(String(50), nullable=True)
    warehouse_region: Mapped[str] = mapped_column(String(100), nullable=False)
    warehouse_address: Mapped[str | None] = mapped_column(String(120), nullable=True)
    tracking_no: Mapped[str | None] = mapped_column(String(100), nullable=True)
    shipping_company: Mapped[str | None] = mapped_column(String(100), nullable=True)
    shipped_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    remark: Mapped[str | None] = mapped_column(String(500), nullable=True)
    operator_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    operator_name: Mapped[str | None] = mapped_column(String(50), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)


class FactoryPreorderShipmentItem(Base):
    __tablename__ = "biz_factory_preorder_shipment_item"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    shipment_id: Mapped[int] = mapped_column(ForeignKey("biz_factory_preorder_shipment.id"), nullable=False)
    preorder_item_id: Mapped[int] = mapped_column(ForeignKey("biz_factory_preorder_item.id"), nullable=False)
    allocation_id: Mapped[int | None] = mapped_column(
        ForeignKey("biz_factory_preorder_allocation.id"), nullable=True
    )
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)
