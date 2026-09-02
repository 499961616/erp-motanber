import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from fastapi import HTTPException

from app.api.v1.orders import _assert_factory_preorder_location_contains_items
from app.models.factory_preorder import FactoryPreorder, FactoryPreorderItem
from app.schemas.order import BatchOrderCreateRequest, OrderFactoryPreorderAllocationRequest
from app.services.factory_preorder_service import reserve_order_factory_preorders
from app.services.order_service import create_orders_batch, find_duplicate_orders
from app.services.user_data_permission_service import (
    filter_factory_preorder_items_for_user,
    filter_order_items_for_user,
    user_can_access_factory_preorder,
    user_can_view_order,
)


def operations_user(user_id=7):
    return SimpleNamespace(id=user_id, user_roles=[])


class StaticQuery:
    def __init__(self, *, first=None, all_items=None):
        self.first_value = first
        self.all_items = all_items or []

    def filter(self, *args, **kwargs):
        return self

    def first(self):
        return self.first_value

    def all(self):
        return self.all_items

    def with_for_update(self):
        return self


class FactoryPreorderRequestSecurityTests(unittest.TestCase):
    @patch("app.api.v1.orders.list_product_catalog_items_by_inventory")
    def test_factory_request_location_must_contain_every_sku(self, location_products):
        location_products.return_value = [SimpleNamespace(product_code="SKU-1", color="black")]
        items = [
            SimpleNamespace(product_code="SKU-1", color="black"),
            SimpleNamespace(product_code="SKU-2", color="white"),
        ]

        with self.assertRaises(HTTPException) as raised:
            _assert_factory_preorder_location_contains_items(
                MagicMock(),
                country="Vietnam",
                erp_warehouse_region="Local",
                erp_warehouse_address="Warehouse A",
                items=items,
            )

        self.assertEqual(raised.exception.status_code, 400)

    @patch("app.services.order_service.hydrate_order_item_summary", side_effect=lambda _db, order: order)
    @patch("app.services.order_service._create_status_log")
    @patch("app.services.order_service._create_order_items")
    @patch("app.services.order_service._normalize_order_country", return_value="越南")
    def test_batch_create_persists_requested_parent(
        self,
        _normalize_country,
        _create_items,
        _create_log,
        _hydrate,
    ):
        db = MagicMock()
        payload = BatchOrderCreateRequest(
            factory_preorder_request_id=88,
            submit_user_id=7,
            submit_user_name="运营",
            country="越南",
            erp_warehouse_region="越南仓",
            items=[{
                "product_name": "包包盒子",
                "product_code": "bag box",
                "color": "黑色",
                "quantity": 10,
            }],
        )

        order = create_orders_batch(db, payload)

        self.assertEqual(order.requested_factory_preorder_id, 88)

    def test_requested_parent_requires_allocation_at_purchase_confirmation(self):
        order = SimpleNamespace(requested_factory_preorder_id=88)
        with self.assertRaisesRegex(ValueError, "PREORDER_REQUEST_ALLOCATION_REQUIRED"):
            reserve_order_factory_preorders(
                MagicMock(),
                order,
                [],
                operator_id=1,
                operator_name="采购",
            )

    def test_same_supplier_cannot_allocate_one_order_from_multiple_preorders(self):
        db = MagicMock()
        order = SimpleNamespace(
            id=9,
            requested_factory_preorder_id=None,
            country="越南",
            erp_warehouse_region="越南仓",
            erp_warehouse_address="A1",
            quantity=1000,
            supplier_name=None,
        )
        order_item = SimpleNamespace(
            id=91, product_code="SKU-1", color="黑色", quantity=1000
        )
        preorder_item_a = SimpleNamespace(
            id=101, preorder_id=11, product_code="SKU-1", color="黑色",
            planned_qty=1000, released_qty=400, reserved_qty=0, shipped_qty=0,
        )
        preorder_item_b = SimpleNamespace(
            id=102, preorder_id=12, product_code="SKU-1", color="黑色",
            planned_qty=1000, released_qty=850, reserved_qty=0, shipped_qty=0,
        )
        preorder_a = SimpleNamespace(id=11, supplier_name="盛良", country="越南")
        preorder_b = SimpleNamespace(id=12, supplier_name=" 盛良 ", country="越南")
        db.query.side_effect = [
            StaticQuery(all_items=[order_item]),
            StaticQuery(first=None), StaticQuery(first=preorder_item_a), StaticQuery(first=preorder_a),
            StaticQuery(first=None), StaticQuery(first=preorder_item_b), StaticQuery(first=preorder_b),
        ]

        with self.assertRaisesRegex(ValueError, "PREORDER_PARENT_MISMATCH"):
            reserve_order_factory_preorders(
                db,
                order,
                [
                    OrderFactoryPreorderAllocationRequest(order_item_id=91, preorder_item_id=101, quantity=400),
                    OrderFactoryPreorderAllocationRequest(order_item_id=91, preorder_item_id=102, quantity=600),
                ],
                operator_id=1,
                operator_name="采购",
            )

    def test_different_suppliers_cannot_be_combined(self):
        db = MagicMock()
        order = SimpleNamespace(
            id=9, requested_factory_preorder_id=None, country="越南",
            erp_warehouse_region="越南仓", erp_warehouse_address="A1", quantity=1000,
        )
        order_item = SimpleNamespace(id=91, product_code="SKU-1", color="黑色", quantity=1000)
        item_a = SimpleNamespace(id=101, preorder_id=11, product_code="SKU-1", color="黑色", planned_qty=1000, released_qty=500, reserved_qty=0, shipped_qty=0)
        item_b = SimpleNamespace(id=102, preorder_id=12, product_code="SKU-1", color="黑色", planned_qty=1000, released_qty=500, reserved_qty=0, shipped_qty=0)
        db.query.side_effect = [
            StaticQuery(all_items=[order_item]),
            StaticQuery(first=None), StaticQuery(first=item_a), StaticQuery(first=SimpleNamespace(id=11, supplier_name="盛良", country="越南")),
            StaticQuery(first=None), StaticQuery(first=item_b), StaticQuery(first=SimpleNamespace(id=12, supplier_name="彩速", country="越南")),
        ]

        with self.assertRaisesRegex(ValueError, "PREORDER_SUPPLIER_MISMATCH"):
            reserve_order_factory_preorders(
                db,
                order,
                [
                    OrderFactoryPreorderAllocationRequest(order_item_id=91, preorder_item_id=101, quantity=500),
                    OrderFactoryPreorderAllocationRequest(order_item_id=91, preorder_item_id=102, quantity=500),
                ],
                operator_id=1,
                operator_name="采购",
            )

    @patch("app.services.user_data_permission_service.list_user_data_permissions")
    def test_parent_permission_uses_country_sku_color_but_ignores_warehouse(self, permissions):
        permissions.return_value = [SimpleNamespace(
            country="越南",
            erp_warehouse_region="仅授权仓区",
            erp_warehouse_address="仅授权地址",
            product_code="SKU-1",
            color="黑色",
        )]
        preorder = SimpleNamespace(id=88, country="越南")
        item = SimpleNamespace(product_code="SKU-1", color="黑色")
        db = MagicMock()
        db.query.side_effect = [
            StaticQuery(first=preorder),
            StaticQuery(all_items=[item]),
        ]

        self.assertTrue(user_can_access_factory_preorder(db, operations_user(), 88))

    @patch("app.services.user_data_permission_service.list_user_data_permissions")
    def test_parent_response_and_request_exclude_unauthorized_sibling_sku(self, permissions):
        permissions.return_value = [SimpleNamespace(
            country="越南",
            erp_warehouse_region=None,
            erp_warehouse_address=None,
            product_code="SKU-1",
            color="黑色",
        )]
        user = operations_user()
        allowed = SimpleNamespace(product_code="SKU-1", color="黑色")
        denied = SimpleNamespace(product_code="SKU-2", color="白色")
        visible = filter_factory_preorder_items_for_user(
            MagicMock(),
            user,
            country="越南",
            items=[allowed, denied],
        )
        self.assertEqual(visible, [allowed])

        db = MagicMock()
        db.query.side_effect = [
            StaticQuery(first=SimpleNamespace(id=88, country="越南")),
            StaticQuery(all_items=[allowed, denied]),
        ]
        self.assertFalse(user_can_access_factory_preorder(
            db,
            user,
            88,
            country="越南",
            requested_items=[denied],
        ))

    def test_submitter_can_always_view_own_order_and_all_items(self):
        user = operations_user()
        order = SimpleNamespace(submit_user_id=user.id)
        items = [SimpleNamespace(id=1), SimpleNamespace(id=2)]

        self.assertTrue(user_can_view_order(MagicMock(), user, order, items=[]))
        self.assertEqual(filter_order_items_for_user(MagicMock(), user, order, items), items)

    @patch("app.services.order_service.hydrate_order_item_summaries", return_value=[])
    @patch("app.services.order_service.apply_order_visibility_filter")
    def test_duplicate_check_applies_callers_order_visibility(self, apply_visibility, _hydrate):
        user = operations_user()
        item_query = MagicMock()
        item_query.join.return_value = item_query
        item_query.filter.return_value = item_query
        item_query.distinct.return_value = item_query
        item_query.subquery.return_value = MagicMock()
        order_query = MagicMock()
        order_query.filter.return_value = order_query
        order_query.order_by.return_value = order_query
        visible_query = MagicMock()
        visible_query.limit.return_value.all.return_value = []
        visible_query.count.return_value = 0
        apply_visibility.return_value = visible_query
        db = MagicMock()
        db.query.side_effect = [item_query, order_query]

        find_duplicate_orders(
            db,
            user=user,
            product_code="SKU-1",
            color="黑色",
            country="越南",
        )

        self.assertIs(apply_visibility.call_args.args[1], user)


if __name__ == "__main__":
    unittest.main()
