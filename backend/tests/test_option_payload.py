from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session

from app.api.v1 import configs
from app.models.config_option import ConfigOption
from app.models.product_catalog import ProductCatalog
from app.models.shipping_company import ShippingCompany
from app.models.system_api_config import SystemApiConfig
from app.services.system_settings_service import TRANSIT_WAREHOUSE_CONFIG_TYPE


def test_order_form_optional_lists():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False})
    for model in (ProductCatalog, ShippingCompany, SystemApiConfig, ConfigOption):
        model.__table__.create(engine)
    app = FastAPI()
    app.include_router(configs.router)
    with Session(engine) as db, patch.object(configs, "user_has_full_data_access", return_value=True):
        db.add_all([
            ProductCatalog(id=1, product_code="B", product_name="Bag", goods_name="Bag", color="Blue"),
            ShippingCompany(id=1, company_name="Ship", company_code="S", company_type="Land"),
            SystemApiConfig(id=1, config_type=TRANSIT_WAREHOUSE_CONFIG_TYPE, provider_code="W", provider_name="West"),
            ConfigOption(id=1, config_type="country_type", config_key="MY", config_value="MY"),
        ])
        db.flush()
        app.dependency_overrides[configs.get_db] = lambda: db
        app.dependency_overrides[configs.get_current_user] = lambda: object()
        sql = []
        event.listen(db.connection(), "before_cursor_execute", lambda *args: sql.append(args[2]))
        with TestClient(app) as client:
            for query, count in [("", 4), ("?include_shipping=false", 2)]:
                sql.clear()
                response = client.get("/order-form-options" + query)
                assert response.status_code == 200
                body = response.json()
                print(query or "default", "queries", len(sql), "bytes", len(response.content))
                assert len(sql) == count
                if not query:
                    assert all(body[key] for key in ("shipping_companies", "transit_warehouses", "product_tree", "local_countries"))
                    full = body
                else:
                    expected = dict(full, shipping_companies=[], transit_warehouses=[])
                    assert body == expected
