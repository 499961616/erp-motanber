import unittest
from datetime import date

from sqlalchemy import create_engine, event, func, select
from sqlalchemy.orm import Session

import app.models  # noqa: F401 - register all tables before create_all
from app.core.database import Base
from app.models.factory_preorder import FactoryPreorder, FactoryPreorderItem
from app.services.factory_preorder_service import delete_factory_preorder


class FactoryPreorderDeleteTest(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite+pysqlite:///:memory:")

        @event.listens_for(self.engine, "connect")
        def enable_foreign_keys(dbapi_connection, _):
            dbapi_connection.execute("PRAGMA foreign_keys=ON")

        Base.metadata.create_all(self.engine)
        self.db = Session(self.engine)

    def tearDown(self):
        self.db.close()
        self.engine.dispose()

    def test_deletes_pristine_preorder_with_sku_items(self):
        self.db.add(
            FactoryPreorder(
                id=21,
                preorder_no="FB-DELETE-REPRO",
                supplier_name="test supplier",
                preorder_date=date(2026, 9, 2),
                currency="CNY",
                status="ACTIVE",
                auto_paid=0,
            )
        )
        self.db.add(
            FactoryPreorderItem(
                id=2101,
                preorder_id=21,
                product_name="test product",
                product_code="TEST-SKU",
                color="black",
                planned_qty=5000,
                produced_qty=0,
                stopped_qty=0,
                released_qty=0,
                reserved_qty=0,
                shipped_qty=0,
                warehouse_received_qty=0,
            )
        )
        self.db.commit()

        self.assertTrue(delete_factory_preorder(self.db, 21))
        self.assertEqual(
            self.db.scalar(select(func.count()).select_from(FactoryPreorder)),
            0,
        )
        self.assertEqual(
            self.db.scalar(select(func.count()).select_from(FactoryPreorderItem)),
            0,
        )


if __name__ == "__main__":
    unittest.main()
