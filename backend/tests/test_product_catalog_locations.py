import unittest

from app.services.product_catalog_service import _intersect_inventory_location_rows


class ProductCatalogLocationTests(unittest.TestCase):
    def test_multiple_skus_only_return_common_location_paths(self):
        rows = [
            ("SKU-1", "Black", "Vietnam", "Local", "Warehouse A"),
            ("SKU-1", "Black", "Vietnam", "Local", "Warehouse B"),
            ("SKU-2", "White", "Vietnam", "Local", "Warehouse B"),
            ("SKU-2", "White", "Malaysia", "Local", "Warehouse C"),
        ]

        result = _intersect_inventory_location_rows(
            {("sku-1", "black"), ("sku-2", "white")},
            rows,
        )

        self.assertEqual(result, [{
            "country": "Vietnam",
            "warehouse_region": "Local",
            "warehouse_address": "Warehouse B",
        }])


if __name__ == "__main__":
    unittest.main()
