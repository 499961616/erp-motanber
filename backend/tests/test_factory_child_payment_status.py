import unittest
from types import SimpleNamespace
from unittest.mock import patch

from app.api.v1.orders import _assert_can_manage_payment


class FactoryChildPaymentStatusTests(unittest.TestCase):
    @patch("app.api.v1.orders.user_has_any_role", return_value=True)
    def test_purchaser_can_update_confirmed_factory_child_payment_status(self, _mock_role):
        order = SimpleNamespace(
            is_cancelled=0,
            current_status="COMPLETED",
            purchase_confirm_status=1,
            factory_preorder_id=3,
            erp_warehouse_region="越南-topwms本土仓-本土",
        )

        _assert_can_manage_payment(None, SimpleNamespace(), order)


if __name__ == "__main__":
    unittest.main()
