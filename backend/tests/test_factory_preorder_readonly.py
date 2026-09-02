import unittest
from datetime import date, datetime

from app.api.v1.factory_preorders import _readonly_preorder_detail, _readonly_preorder_list
from app.schemas.factory_preorder import (
    FactoryPreorderDetailResponse,
    FactoryPreorderItemResponse,
    FactoryPreorderListResponse,
)


def _item() -> FactoryPreorderItemResponse:
    now = datetime(2026, 8, 25, 10, 0, 0)
    return FactoryPreorderItemResponse(
        id=1,
        preorder_id=2,
        product_name="测试商品",
        product_code="SKU-001",
        color="黑色",
        planned_qty=100,
        produced_qty=70,
        reserved_qty=20,
        shipped_qty=10,
        available_qty=40,
        remaining_production_qty=30,
        unit_price=12.5,
        created_at=now,
        updated_at=now,
    )


def _detail() -> FactoryPreorderDetailResponse:
    now = datetime(2026, 8, 25, 10, 0, 0)
    return FactoryPreorderDetailResponse(
        id=2,
        preorder_no="FB-001",
        supplier_name="测试工厂",
        preorder_date=date(2026, 8, 25),
        currency="CNY",
        total_amount=1250,
        total_paid_amount=500,
        prepaid_amount=500,
        payment_status="PARTIAL_PAID",
        status="ACTIVE",
        auto_paid=0,
        created_at=now,
        updated_at=now,
        items=[_item()],
        productions=[],
        payments=[],
        allocations=[],
        shipments=[],
        child_orders=[],
    )


class FactoryPreorderReadonlyResponseTests(unittest.TestCase):
    def test_readonly_list_omits_financial_values_but_keeps_progress(self):
        result = _readonly_preorder_list(
            FactoryPreorderListResponse(total=1, page=1, page_size=20, items=[_detail()])
        ).model_dump(exclude_none=True)

        row = result["items"][0]
        self.assertNotIn("total_amount", row)
        self.assertNotIn("total_paid_amount", row)
        self.assertNotIn("prepaid_amount", row)
        self.assertNotIn("payment_status", row)
        self.assertNotIn("auto_paid", row)
        self.assertNotIn("unit_price", row["items"][0])
        self.assertEqual(row["items"][0]["produced_qty"], 70)
        self.assertEqual(row["items"][0]["available_qty"], 40)

    def test_readonly_detail_omits_all_record_collections(self):
        result = _readonly_preorder_detail(_detail()).model_dump(exclude_none=True)

        for field in ("productions", "payments", "allocations", "shipments", "child_orders"):
            self.assertNotIn(field, result)
        self.assertEqual(result["preorder_no"], "FB-001")
        self.assertEqual(result["items"][0]["reserved_qty"], 20)


if __name__ == "__main__":
    unittest.main()
