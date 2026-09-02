import unittest
from datetime import date, datetime
from types import SimpleNamespace
from unittest.mock import ANY, MagicMock, patch

from fastapi import HTTPException

from app.api.v1.factory_preorders import (
    add_payment,
    delete_preorder,
    factory_preorder_user,
    factory_preorder_viewer,
    get_factory_preorders,
)
from app.schemas.factory_preorder import (
    FactoryPreorderDetailResponse,
    FactoryPreorderItemResponse,
    FactoryPreorderListResponse,
    FactoryPreorderPaymentCreateRequest,
)


def detail_response():
    now = datetime(2026, 8, 25, 10, 0, 0)
    item = FactoryPreorderItemResponse(
        id=1,
        preorder_id=2,
        product_name="测试商品",
        product_code="SKU-1",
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
    return FactoryPreorderDetailResponse(
        id=2,
        preorder_no="FB-001",
        supplier_name="测试工厂",
        country="越南",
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
        items=[item],
        productions=[],
        payments=[],
        allocations=[],
        shipments=[],
        child_orders=[],
    )


def user_for(role_code):
    return SimpleNamespace(
        id=7,
        username=role_code,
        real_name=role_code,
        user_roles=[SimpleNamespace(role=SimpleNamespace(role_code=role_code))],
    )


class FactoryPreorderRoutePermissionTests(unittest.TestCase):
    @patch("app.api.v1.factory_preorders.delete_factory_preorder")
    def test_purchaser_can_delete_pristine_preorder(self, delete_service):
        delete_service.return_value = True
        user = factory_preorder_user(user_for("purchaser"))

        response = delete_preorder(2, db=MagicMock(), user=user)

        self.assertEqual(response.status_code, 204)
        delete_service.assert_called_once_with(ANY, 2)

    @patch("app.api.v1.factory_preorders.list_factory_preorders")
    def test_operations_list_is_readonly_and_redacted(self, list_preorders):
        user = factory_preorder_viewer(user_for("user"))
        list_preorders.return_value = FactoryPreorderListResponse(
            total=1,
            page=1,
            page_size=20,
            items=[detail_response()],
        )

        result = get_factory_preorders(
            page=1,
            page_size=20,
            keyword=None,
            supplier_name=None,
            preorder_status=None,
            db=MagicMock(),
            user=user,
        ).model_dump(exclude_none=True)

        row = result["items"][0]
        self.assertNotIn("payment_status", row)
        self.assertNotIn("unit_price", row["items"][0])

    def test_operations_cannot_use_management_dependency(self):
        with self.assertRaises(HTTPException) as raised:
            factory_preorder_user(user_for("user"))
        self.assertEqual(raised.exception.status_code, 403)

    @patch("app.api.v1.factory_preorders.record_factory_preorder_payment")
    def test_admin_and_purchaser_can_record_payment(self, record_payment):
        record_payment.return_value = detail_response()
        payload = FactoryPreorderPaymentCreateRequest(
            payment_type="PREPAYMENT",
            amount=100,
            paid_at=datetime(2026, 8, 25, 10, 0, 0),
        )

        for role_code in ("admin", "purchaser"):
            with self.subTest(role_code=role_code):
                user = factory_preorder_user(user_for(role_code))
                result = add_payment(2, payload, db=MagicMock(), user=user)
                self.assertEqual(result.id, 2)


if __name__ == "__main__":
    unittest.main()
