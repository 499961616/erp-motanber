import unittest
from types import SimpleNamespace

from app.services.order_service import (
    _assert_order_item_amounts_present,
    _apply_purchase_confirmation_quantity_adjustments,
    _assert_purchase_confirmed_order_items_unchanged,
    _assert_purchase_confirmed_order_summary_unchanged,
    _assert_factory_preorder_request_items_unchanged,
    _assert_factory_preorder_request_summary_unchanged,
    _resolve_purchase_confirmation_status,
    _update_purchase_confirmed_order_items,
    list_order_actions,
)
from app.services.factory_preorder_service import _apply_purchase_confirmed_available_qty


def build_item(**overrides):
    values = {
        "id": 101,
        "product_name": "蜂巢小方包",
        "product_code": "MASTKFCXFB0025",
        "goods_name": "蜂巢小方包",
        "quantity": 500,
        "color": "黑色",
        "order_amount": 5000,
        "remark": "原备注",
    }
    values.update(overrides)
    return SimpleNamespace(**values)


def build_update(**overrides):
    values = {
        "product_name": "蜂巢小方包",
        "product_code": "MASTKFCXFB0025",
        "goods_name": "蜂巢小方包",
        "quantity": 500,
        "color": "黑色",
        "order_amount": 5000,
        "remark": "原备注",
    }
    values.update(overrides)
    return values


class PurchaseConfirmedOrderItemLockTests(unittest.TestCase):
    def test_factory_preorder_request_keeps_identity_but_allows_quantity_change(self):
        _assert_factory_preorder_request_items_unchanged(
            [build_item()],
            [build_update(quantity=300)],
        )

    def test_factory_preorder_request_rejects_sku_or_country_change(self):
        with self.assertRaisesRegex(ValueError, "FACTORY_PREORDER_REQUEST_ITEM_LOCKED"):
            _assert_factory_preorder_request_items_unchanged(
                [build_item()],
                [build_update(product_code="OTHER-SKU")],
            )
        order = build_item(country="越南")
        with self.assertRaisesRegex(ValueError, "FACTORY_PREORDER_REQUEST_ITEM_LOCKED"):
            _assert_factory_preorder_request_summary_unchanged(order, {"country": "马来西亚"})

    def test_unchanged_item_identity_and_quantity_are_allowed(self):
        _assert_purchase_confirmed_order_items_unchanged([build_item()], [build_update()])

    def test_quantity_change_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "PURCHASE_CONFIRMED_ITEM_LOCKED"):
            _assert_purchase_confirmed_order_items_unchanged(
                [build_item()],
                [build_update(quantity=499)],
            )

    def test_sku_change_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "PURCHASE_CONFIRMED_ITEM_LOCKED"):
            _assert_purchase_confirmed_order_items_unchanged(
                [build_item()],
                [build_update(product_code="OTHER-SKU")],
            )

    def test_item_add_or_remove_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "PURCHASE_CONFIRMED_ITEM_LOCKED"):
            _assert_purchase_confirmed_order_items_unchanged([build_item()], [])

    def test_allowed_fields_update_in_place_and_keep_item_id(self):
        item = build_item()
        _update_purchase_confirmed_order_items(
            [item],
            [build_update(order_amount=4800, remark="采购确认后补充备注")],
        )

        self.assertEqual(item.id, 101)
        self.assertEqual(item.quantity, 500)
        self.assertEqual(item.order_amount, 4800)
        self.assertEqual(item.remark, "采购确认后补充备注")

    def test_single_item_summary_quantity_change_is_rejected(self):
        order = build_item()
        with self.assertRaisesRegex(ValueError, "PURCHASE_CONFIRMED_ITEM_LOCKED"):
            _assert_purchase_confirmed_order_summary_unchanged(order, {"quantity": 600})

    def test_purchase_confirmation_rejects_empty_item_amount(self):
        with self.assertRaisesRegex(ValueError, "ORDER_ITEM_AMOUNT_REQUIRED"):
            _assert_order_item_amounts_present([build_item(order_amount=None)])

    def test_purchase_confirmation_accepts_positive_item_amounts(self):
        _assert_order_item_amounts_present([build_item(order_amount=5000)])

    def test_factory_preorder_purchase_confirmation_skips_to_factory_shipment(self):
        self.assertEqual(
            _resolve_purchase_confirmation_status("FACTORY_PREORDER"),
            "WAIT_FACTORY_SHIPMENT",
        )

    def test_direct_and_mixed_purchase_keep_normal_production_flow(self):
        self.assertEqual(_resolve_purchase_confirmation_status("DIRECT_PURCHASE"), "CREATED")
        self.assertEqual(_resolve_purchase_confirmation_status("MIXED"), "CREATED")

    def test_wait_factory_shipment_only_exposes_shipping_and_terminal_actions(self):
        order = SimpleNamespace(current_status="WAIT_FACTORY_SHIPMENT", purchase_confirm_status=1)
        action_codes = {item.code for item in list_order_actions(order)}

        self.assertIn("MARK_FACTORY_SHIPPED", action_codes)
        self.assertNotIn("START_SCHEDULING", action_codes)
        self.assertNotIn("START_PRODUCTION", action_codes)

    def test_purchase_confirmation_can_record_new_factory_stock(self):
        preorder_item = SimpleNamespace(
            planned_qty=1000,
            produced_qty=400,
            reserved_qty=400,
            shipped_qty=0,
            released_qty=400,
        )

        production_increment = _apply_purchase_confirmed_available_qty(preorder_item, 100)

        self.assertEqual(production_increment, 100)
        self.assertEqual(preorder_item.produced_qty, 500)
        self.assertEqual(preorder_item.released_qty, 500)

    def test_setting_spot_stock_updates_produced_quantity_downward(self):
        preorder_item = SimpleNamespace(
            planned_qty=1000,
            produced_qty=600,
            reserved_qty=100,
            shipped_qty=100,
            released_qty=600,
        )

        production_increment = _apply_purchase_confirmed_available_qty(preorder_item, 50)

        self.assertEqual(production_increment, 0)
        self.assertEqual(preorder_item.produced_qty, 250)
        self.assertEqual(preorder_item.released_qty, 250)

    def test_purchase_confirmation_rejects_stock_above_planned_balance(self):
        preorder_item = SimpleNamespace(
            planned_qty=1000,
            produced_qty=400,
            reserved_qty=400,
            shipped_qty=0,
            released_qty=400,
        )

        with self.assertRaisesRegex(ValueError, "AVAILABLE_EXCEEDS_PLANNED_BALANCE"):
            _apply_purchase_confirmed_available_qty(preorder_item, 601)

    def test_purchase_confirmation_quantity_adjustment_preserves_original_demand(self):
        item = build_item(original_quantity=None)
        adjustment = SimpleNamespace(
            order_item_id=item.id,
            quantity=80,
            quantity_change_reason="工厂本次只能发 80 件",
        )

        total = _apply_purchase_confirmation_quantity_adjustments(
            [item],
            [adjustment],
            operator_id=9,
            operator_name="采购员",
        )

        self.assertEqual(total, 80)
        self.assertEqual(item.quantity, 80)
        self.assertEqual(item.original_quantity, 500)
        self.assertEqual(item.quantity_change_reason, "工厂本次只能发 80 件")
        self.assertEqual(item.quantity_changed_by, 9)

    def test_purchase_confirmation_quantity_adjustment_allows_empty_reason(self):
        item = build_item(original_quantity=None)
        adjustment = SimpleNamespace(order_item_id=item.id, quantity=80, quantity_change_reason="")

        total = _apply_purchase_confirmation_quantity_adjustments(
            [item],
            [adjustment],
            operator_id=9,
            operator_name="采购员",
        )

        self.assertEqual(total, 80)
        self.assertEqual(item.quantity, 80)
        self.assertIsNone(item.quantity_change_reason)

    def test_direct_purchase_confirmation_can_increase_quantity_with_reason(self):
        item = build_item(original_quantity=None)
        adjustment = SimpleNamespace(
            order_item_id=item.id,
            quantity=600,
            quantity_change_reason="采购确认改为 600 件",
        )

        total = _apply_purchase_confirmation_quantity_adjustments(
            [item],
            [adjustment],
            operator_id=9,
            operator_name="采购员",
        )

        self.assertEqual(total, 600)
        self.assertEqual(item.original_quantity, 500)
        self.assertEqual(item.quantity, 600)


if __name__ == "__main__":
    unittest.main()
