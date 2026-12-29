from unittest import TestCase

from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session

from app.core.database import Base
from app.models.inventory_claim import InventoryClaim
from app.models.inventory_stock import InventoryStock
from app.models.product_catalog import ProductCatalog
from app.services.dashboard_service import get_dashboard_overview


class DashboardStockTests(TestCase):
    def test_stock_totals_and_page_share_scope(self):
        engine = create_engine("sqlite://")
        self.addCleanup(engine.dispose)
        Base.metadata.create_all(engine)
        with Session(engine) as db:
            db.connection().connection.driver_connection.create_collation(
                "utf8mb4_general_ci", lambda a, b: (a.lower() > b.lower()) - (a.lower() < b.lower())
            )
            for i, qty in enumerate([0, 2, 3, 4, 5, 6, 7], 1):
                db.add(InventoryStock(
                    id=i, product_code=str(i), current_qty=qty, color="red",
                    country="VN" if i == 5 else "MY", warehouse_region="A",
                ))
                db.add(InventoryClaim(
                    id=i, stock_id=i, operator_id=9 if i == 6 else 8,
                    dashboard_visible=int(i != 4),
                ))
            for i in (1, 2):
                db.add(ProductCatalog(id=i, product_code="2", color="red", product_name=f"P{i}", goods_name="x"))
            db.commit()
            statements = []
            event.listen(engine, "before_cursor_execute", lambda conn, cursor, sql, *args: statements.append(sql))
            for operator, page, count, qty, names in (
                (None, 2, 6, 27, ["P2"]),
                (8, 2, 4, 17, ["P2"]),
                (8, 5, 4, 17, []),
                (10, 1, 0, 0, []),
            ):
                with self.subTest(operator=operator, page=page):
                    statements.clear()
                    result = get_dashboard_overview(
                        db, inventory_operator_id=operator, low_stock_threshold=6,
                        low_stock_page=page, low_stock_page_size=1,
                    )
                    health = result.inventory_health
                    self.assertEqual(result.summary.low_stock_count, count)
                    self.assertEqual(health.low_stock_total, count)
                    self.assertEqual(health.total_current_qty, qty)
                    self.assertEqual([item.product_name for item in health.low_stock_items], names)
                    self.assertEqual(sum("biz_inventory_stock" in sql for sql in statements), 2)
