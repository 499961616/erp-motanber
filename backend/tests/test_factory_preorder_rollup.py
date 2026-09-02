import unittest
from datetime import date
from types import SimpleNamespace

from pydantic import ValidationError

from app.schemas.factory_preorder import FactoryPreorderUpdateRequest

from app.services.factory_preorder_service import (
    _build_spot_child_order,
    _apply_factory_preorder_update,
    _factory_preorder_delete_blocker,
    _factory_preorder_country_matches,
    _factory_preorder_payment_status,
    _factory_preorder_should_auto_paid,
    _item_remaining_production_qty,
    _item_stoppable_qty,
    _apply_purchase_confirmed_available_qty,
    _adjusted_total_amount,
    _paid_child_order_total,
    _sync_shipped_allocation,
    _validate_factory_preorder_request_items,
)


class FactoryPreorderCountryMatchTests(unittest.TestCase):
    def test_country_matches_or_is_unrestricted(self):
        self.assertTrue(_factory_preorder_country_matches(" 马来西亚 ", "马来西亚"))
        self.assertFalse(_factory_preorder_country_matches("泰国", "马来西亚"))
        self.assertTrue(_factory_preorder_country_matches(None, "马来西亚"))

    def test_preorder_request_items_ignore_warehouse_but_require_parent_sku_and_quantity(self):
        preorder = SimpleNamespace(status="ACTIVE", country="越南")
        preorder_items = [
            SimpleNamespace(
                product_code="bag box",
                color="黑色",
                released_qty=500,
                reserved_qty=0,
                shipped_qty=0,
            )
        ]
        requested_items = [SimpleNamespace(product_code="bag box", color="黑色", quantity=100)]

        _validate_factory_preorder_request_items(preorder, preorder_items, "越南", requested_items)

        with self.assertRaisesRegex(ValueError, "PREORDER_REQUEST_SKU_MISMATCH"):
            _validate_factory_preorder_request_items(
                preorder,
                preorder_items,
                "越南",
                [SimpleNamespace(product_code="other", color="黑色", quantity=1)],
            )
        with self.assertRaisesRegex(ValueError, "PREORDER_REQUEST_QUANTITY_EXCEEDS_AVAILABLE"):
            _validate_factory_preorder_request_items(
                preorder,
                preorder_items,
                "越南",
                [SimpleNamespace(product_code="bag box", color="黑色", quantity=501)],
            )


class FactoryPreorderRollupTests(unittest.TestCase):
    def test_adjusted_amount_keeps_original_and_deducts_stopped_items(self):
        items = [SimpleNamespace(stopped_qty=200, unit_price=19)]

        self.assertEqual(_adjusted_total_amount(32300, items), 28500)

    def test_adjusted_amount_requires_price_for_stopped_item(self):
        items = [SimpleNamespace(stopped_qty=200, unit_price=None)]

        self.assertIsNone(_adjusted_total_amount(32300, items))

    def test_only_unstarted_quantity_can_be_stopped(self):
        item = SimpleNamespace(
            planned_qty=1700,
            produced_qty=1500,
            stopped_qty=0,
            released_qty=1500,
            reserved_qty=0,
            shipped_qty=1500,
        )

        self.assertEqual(_item_stoppable_qty(item), 200)
        item.stopped_qty = 200
        self.assertEqual(_item_stoppable_qty(item), 0)
        self.assertEqual(_item_remaining_production_qty(item), 0)

    def test_locked_or_released_quantity_is_not_stoppable(self):
        item = SimpleNamespace(
            planned_qty=1700,
            produced_qty=1400,
            stopped_qty=0,
            released_qty=1500,
            reserved_qty=50,
            shipped_qty=1450,
        )

        self.assertEqual(_item_stoppable_qty(item), 200)

    def test_stopped_quantity_cannot_be_changed_to_available_stock(self):
        item = SimpleNamespace(
            planned_qty=1700,
            produced_qty=1500,
            stopped_qty=200,
            released_qty=1500,
            reserved_qty=0,
            shipped_qty=1500,
        )

        with self.assertRaisesRegex(ValueError, "AVAILABLE_EXCEEDS_PLANNED_BALANCE"):
            _apply_purchase_confirmed_available_qty(item, 1)

    def test_pristine_preorder_can_be_deleted(self):
        preorder = SimpleNamespace(status="ACTIVE", auto_paid=0)
        items = [
            SimpleNamespace(produced_qty=0, released_qty=0, reserved_qty=0, shipped_qty=0)
        ]

        self.assertIsNone(
            _factory_preorder_delete_blocker(
                preorder,
                items,
                has_linked_orders=False,
                has_allocations=False,
                has_productions=False,
                has_payments=False,
                has_shipments=False,
            )
        )

    def test_linked_or_changed_preorder_cannot_be_deleted(self):
        preorder = SimpleNamespace(status="ACTIVE", auto_paid=0)
        pristine_items = [
            SimpleNamespace(produced_qty=0, released_qty=0, reserved_qty=0, shipped_qty=0)
        ]

        self.assertEqual(
            _factory_preorder_delete_blocker(
                preorder,
                pristine_items,
                has_linked_orders=True,
                has_allocations=False,
                has_productions=False,
                has_payments=False,
                has_shipments=False,
            ),
            "PREORDER_DELETE_LINKED",
        )
        changed_items = [
            SimpleNamespace(produced_qty=5, released_qty=5, reserved_qty=0, shipped_qty=0)
        ]
        self.assertEqual(
            _factory_preorder_delete_blocker(
                preorder,
                changed_items,
                has_linked_orders=False,
                has_allocations=False,
                has_productions=True,
                has_payments=False,
                has_shipments=False,
            ),
            "PREORDER_DELETE_CHANGED",
        )

    def test_order_info_update_only_changes_metadata_and_purchase_price(self):
        preorder = SimpleNamespace(
            supplier_name="旧工厂",
            country="越南",
            preorder_date=date(2026, 8, 20),
            expected_completion_date=None,
            total_amount=None,
            remark=None,
        )
        item = SimpleNamespace(id=11, planned_qty=100, produced_qty=30, unit_price=None, remark=None)
        payload = FactoryPreorderUpdateRequest(
            supplier_name="新工厂",
            country="越南",
            preorder_date=date(2026, 8, 21),
            expected_completion_date=date(2026, 9, 1),
            total_amount=1250,
            remark="补充合同",
            items=[{"id": 11, "unit_price": 12.5, "remark": "后补单价"}],
        )

        _apply_factory_preorder_update(preorder, [item], payload, has_linked_orders=False)

        self.assertEqual(preorder.supplier_name, "新工厂")
        self.assertEqual(preorder.total_amount, 1250)
        self.assertEqual(item.unit_price, 12.5)
        self.assertEqual(item.planned_qty, 100)
        self.assertEqual(item.produced_qty, 30)

    def test_linked_order_locks_supplier_and_country_but_allows_price(self):
        preorder = SimpleNamespace(
            supplier_name="原工厂",
            country="越南",
            preorder_date=date(2026, 8, 20),
            expected_completion_date=None,
            total_amount=None,
            remark=None,
        )
        item = SimpleNamespace(id=11, unit_price=None, remark=None)
        payload = FactoryPreorderUpdateRequest(
            supplier_name="其他工厂",
            country="越南",
            preorder_date=date(2026, 8, 20),
            items=[{"id": 11, "unit_price": 12.5}],
        )

        with self.assertRaisesRegex(ValueError, "PREORDER_LINKED_FIELDS_LOCKED"):
            _apply_factory_preorder_update(preorder, [item], payload, has_linked_orders=True)

    def test_update_schema_rejects_quantity_changes(self):
        with self.assertRaises(ValidationError):
            FactoryPreorderUpdateRequest(
                supplier_name="工厂",
                preorder_date=date(2026, 8, 20),
                items=[{"id": 11, "unit_price": 12.5, "planned_qty": 999}],
            )

    def test_spot_order_is_linked_confirmed_and_waiting_for_shipment(self):
        preorder = SimpleNamespace(id=8, preorder_no="FB001", supplier_name="测试工厂")
        item = SimpleNamespace(
            product_name="测试商品",
            product_code="SKU001",
            goods_name="测试商品",
            color="黑色",
            unit_price=12.5,
        )
        payload = SimpleNamespace(
            country="越南",
            warehouse_region="越南-本土仓",
            warehouse_address="测试地址",
            domestic_sea_fee=88.5,
            shipped_at=None,
            remark=None,
        )

        order = _build_spot_child_order(
            preorder, item, 20, payload, operator_id=3, operator_name="采购员"
        )

        self.assertEqual(order.factory_preorder_id, 8)
        self.assertEqual(order.purchase_source, "FACTORY_PREORDER")
        self.assertEqual(order.purchase_confirm_status, 1)
        self.assertEqual(order.current_status, "WAIT_FACTORY_SHIPMENT")
        self.assertEqual(order.order_amount, 250)
        self.assertEqual(order.domestic_sea_fee, 88.5)

    def test_shipped_allocation_updates_parent_quantities_once(self):
        allocation = SimpleNamespace(allocated_qty=100, shipped_qty=0, status="RESERVED")
        item = SimpleNamespace(reserved_qty=100, shipped_qty=20)

        self.assertEqual(_sync_shipped_allocation(allocation, item), 100)
        self.assertEqual(allocation.shipped_qty, 100)
        self.assertEqual(allocation.status, "SHIPPED")
        self.assertEqual(item.reserved_qty, 0)
        self.assertEqual(item.shipped_qty, 120)

        self.assertEqual(_sync_shipped_allocation(allocation, item), 0)
        self.assertEqual(item.shipped_qty, 120)

    def test_partially_shipped_allocation_only_syncs_remaining_quantity(self):
        allocation = SimpleNamespace(allocated_qty=100, shipped_qty=40, status="PARTIAL_SHIPPED")
        item = SimpleNamespace(reserved_qty=60, shipped_qty=40)

        self.assertEqual(_sync_shipped_allocation(allocation, item), 60)
        self.assertEqual(allocation.shipped_qty, 100)
        self.assertEqual(item.reserved_qty, 0)
        self.assertEqual(item.shipped_qty, 100)

    def test_parent_auto_paid_requires_stock_children_and_payment_all_complete(self):
        items = [SimpleNamespace(planned_qty=100, shipped_qty=100)]
        children = [
            SimpleNamespace(current_status="FACTORY_SHIPPED", payment_status="PAID"),
            SimpleNamespace(current_status="OVERSEAS_ARRIVED", payment_status="PAID"),
        ]

        self.assertTrue(_factory_preorder_should_auto_paid(items, children))
        self.assertFalse(
            _factory_preorder_should_auto_paid(
                [SimpleNamespace(planned_qty=100, shipped_qty=99)], children
            )
        )
        self.assertFalse(
            _factory_preorder_should_auto_paid(
                items,
                [SimpleNamespace(current_status="WAIT_FACTORY_SHIPMENT", payment_status="PAID")],
            )
        )
        self.assertFalse(
            _factory_preorder_should_auto_paid(
                items,
                [SimpleNamespace(current_status="FACTORY_SHIPPED", payment_status="UNPAID")],
            )
        )
        self.assertFalse(_factory_preorder_should_auto_paid(items, []))

    def test_paid_child_makes_unpaid_parent_partial_paid(self):
        children = [
            SimpleNamespace(
                current_status="DOMESTIC_FINISHED",
                payment_status="PAID",
                is_cancelled=0,
            )
        ]

        self.assertEqual(
            _factory_preorder_payment_status("UNPAID", children, auto_paid=False),
            "PARTIAL_PAID",
        )

    def test_only_fully_paid_child_orders_contribute_amount(self):
        children = [
            SimpleNamespace(current_status="DOMESTIC_FINISHED", payment_status="PAID", is_cancelled=0, order_amount=2000),
            SimpleNamespace(current_status="FACTORY_SHIPPED", payment_status="PARTIAL_PAID", is_cancelled=0, order_amount=900),
            SimpleNamespace(current_status="VOIDED", payment_status="PAID", is_cancelled=1, order_amount=500),
        ]

        self.assertEqual(_paid_child_order_total(children), 2000)


if __name__ == "__main__":
    unittest.main()
