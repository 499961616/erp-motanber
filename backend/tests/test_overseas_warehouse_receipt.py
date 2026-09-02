import unittest
from decimal import Decimal
from types import SimpleNamespace

from app.schemas.order import OrderWarehouseReceiptItemRequest
from app.services.factory_preorder_service import (
    _distribute_factory_warehouse_received_qty,
    _warehouse_received_amount,
)
from app.services.order_service import (
    ORDER_ACTIONS,
    _apply_overseas_warehouse_receipts,
    _build_order_summary_from_items,
    _validate_manual_status_transition,
)


class OverseasWarehouseReceiptTest(unittest.TestCase):
    def test_status_flow_requires_receipt_confirmation_before_completion(self):
        self.assertEqual(
            ["CONFIRM_OVERSEAS_WAREHOUSE_RECEIPT", "REQUEST_VOID", "VOID_ORDER"],
            [action["code"] for action in ORDER_ACTIONS["OVERSEAS_ARRIVED"]],
        )
        self.assertEqual(
            "MARK_DOMESTIC_FINISHED",
            ORDER_ACTIONS["OVERSEAS_WAREHOUSE_CONFIRMED"][0]["code"],
        )
        with self.assertRaisesRegex(ValueError, "WAREHOUSE_RECEIPT_ACTION_REQUIRED"):
            _validate_manual_status_transition("OVERSEAS_ARRIVED", "OVERSEAS_WAREHOUSE_CONFIRMED")

    def test_records_every_order_item_quantity(self):
        items = [
            SimpleNamespace(
                id=11,
                quantity=100,
                original_quantity=120,
                order_amount=Decimal("2000.00"),
                overseas_warehouse_received_qty=None,
                warehouse_receipt_previous_qty=None,
            ),
            SimpleNamespace(
                id=12,
                quantity=50,
                original_quantity=None,
                order_amount=Decimal("750.00"),
                overseas_warehouse_received_qty=None,
                warehouse_receipt_previous_qty=None,
            ),
        ]

        _apply_overseas_warehouse_receipts(
            items,
            [
                OrderWarehouseReceiptItemRequest(order_item_id=11, received_qty=98),
                OrderWarehouseReceiptItemRequest(order_item_id=12, received_qty=0),
            ],
        )

        self.assertEqual([98, 0], [item.overseas_warehouse_received_qty for item in items])
        self.assertEqual([98, 0], [item.quantity for item in items])
        self.assertEqual([100, 50], [item.warehouse_receipt_previous_qty for item in items])
        self.assertEqual([Decimal("1960.00"), Decimal("0.00")], [item.order_amount for item in items])
        self.assertEqual(120, items[0].original_quantity)

    def test_recalculates_500_items_at_20_each_to_actual_498(self):
        item = SimpleNamespace(
            id=11,
            product_name="测试商品",
            product_code="SKU-TEST",
            goods_name="测试商品",
            color="黑色",
            quantity=500,
            original_quantity=1000,
            order_amount=Decimal("10000.00"),
            overseas_warehouse_received_qty=None,
            warehouse_receipt_previous_qty=None,
        )

        _apply_overseas_warehouse_receipts(
            [item],
            [OrderWarehouseReceiptItemRequest(order_item_id=11, received_qty=498)],
        )

        self.assertEqual(498, item.quantity)
        self.assertEqual(500, item.warehouse_receipt_previous_qty)
        self.assertEqual(1000, item.original_quantity)
        self.assertEqual(Decimal("9960.00"), item.order_amount)
        summary = _build_order_summary_from_items([item])
        self.assertEqual(498, summary["quantity"])
        self.assertEqual(498, summary["total_quantity"])
        self.assertEqual(Decimal("9960.00"), summary["order_amount"])

    def test_requires_each_order_item_exactly_once(self):
        items = [
            SimpleNamespace(id=11, quantity=100, order_amount=None, overseas_warehouse_received_qty=None, warehouse_receipt_previous_qty=None),
            SimpleNamespace(id=12, quantity=100, order_amount=None, overseas_warehouse_received_qty=None, warehouse_receipt_previous_qty=None),
        ]

        with self.assertRaisesRegex(ValueError, "WAREHOUSE_RECEIPTS_INCOMPLETE"):
            _apply_overseas_warehouse_receipts(
                items,
                [OrderWarehouseReceiptItemRequest(order_item_id=11, received_qty=98)],
            )

        with self.assertRaisesRegex(ValueError, "DUPLICATE_WAREHOUSE_RECEIPT_ITEM"):
            _apply_overseas_warehouse_receipts(
                items,
                [
                    OrderWarehouseReceiptItemRequest(order_item_id=11, received_qty=98),
                    OrderWarehouseReceiptItemRequest(order_item_id=11, received_qty=97),
                ],
            )

    def test_factory_preorder_uses_actual_warehouse_quantity_and_amount(self):
        allocations = [SimpleNamespace(id=1, allocated_qty=500)]

        distributed = _distribute_factory_warehouse_received_qty(500, 498, allocations)

        self.assertEqual({1: 498}, distributed)
        self.assertEqual(
            9960.0,
            _warehouse_received_amount(
                [SimpleNamespace(warehouse_received_qty=498, unit_price=Decimal("20.0000"))]
            ),
        )

    def test_mixed_source_receipt_is_distributed_by_original_share(self):
        allocations = [
            SimpleNamespace(id=1, allocated_qty=200),
            SimpleNamespace(id=2, allocated_qty=100),
        ]

        distributed = _distribute_factory_warehouse_received_qty(500, 498, allocations)

        self.assertEqual({1: 199, 2: 100}, distributed)
        self.assertEqual(299, sum(distributed.values()))


if __name__ == "__main__":
    unittest.main()
