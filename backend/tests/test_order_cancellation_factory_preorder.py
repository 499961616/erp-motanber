import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from app.schemas.order import OrderUpdateRequest
from app.services.factory_preorder_service import release_order_factory_preorders
from app.services.order_service import update_order


class StaticQuery:
    def __init__(self, *, rows=None, first=None):
        self.rows = rows or []
        self.first_value = first

    def filter(self, *_args, **_kwargs):
        return self

    def with_for_update(self):
        return self

    def all(self):
        return self.rows

    def first(self):
        return self.first_value


class OrderCancellationFactoryPreorderTests(unittest.TestCase):
    def test_release_returns_unshipped_quantity_to_every_preorder_item(self):
        allocation_a = SimpleNamespace(
            allocated_qty=300,
            shipped_qty=0,
            preorder_item_id=101,
            status="RESERVED",
            released_at=None,
        )
        allocation_b = SimpleNamespace(
            allocated_qty=200,
            shipped_qty=50,
            preorder_item_id=102,
            status="PARTIAL_SHIPPED",
            released_at=None,
        )
        item_a = SimpleNamespace(reserved_qty=300)
        item_b = SimpleNamespace(reserved_qty=150)
        db = MagicMock()
        db.query.side_effect = [
            StaticQuery(rows=[allocation_a, allocation_b]),
            StaticQuery(first=item_a),
            StaticQuery(first=item_b),
        ]

        release_order_factory_preorders(db, order_id=91)

        self.assertEqual(item_a.reserved_qty, 0)
        self.assertEqual(item_b.reserved_qty, 0)
        self.assertEqual(allocation_a.status, "RELEASED")
        self.assertEqual(allocation_b.status, "RELEASED")
        db.flush.assert_called_once()

    @patch("app.services.order_service.hydrate_order_item_summary")
    @patch("app.services.order_service.sync_factory_preorder_from_child_order")
    @patch("app.services.order_service.release_order_factory_preorders")
    @patch("app.services.order_service._create_status_log")
    @patch("app.services.order_service._create_change_log")
    @patch("app.services.order_service.get_order_by_id")
    def test_manual_cancel_releases_factory_preorder_allocations(
        self,
        get_order,
        _change_log,
        _status_log,
        release_allocations,
        _sync_parent,
        hydrate,
    ):
        order = SimpleNamespace(
            id=91,
            current_status="WAIT_FACTORY_SHIPMENT",
            is_cancelled=0,
            requested_factory_preorder_id=None,
            factory_preorder_id=11,
            purchase_confirm_status=1,
            updated_by=None,
        )
        get_order.return_value = order
        hydrate.side_effect = lambda _db, value: value
        db = MagicMock()

        result = update_order(
            db,
            order.id,
            OrderUpdateRequest(
                current_status="CANCELLED",
                updated_by=3,
                updated_by_name="采购",
            ),
        )

        self.assertIs(result, order)
        self.assertEqual(order.current_status, "CANCELLED")
        self.assertEqual(order.is_cancelled, 1)
        release_allocations.assert_called_once_with(db, order.id)


if __name__ == "__main__":
    unittest.main()
