from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.schemas.config import (
    ConfigOptionItem,
    OrderFormOptionsResponse,
    ShippingCompanyOptionItem,
    TransitWarehouseOptionItem,
)
from app.schemas.product_catalog import ProductTreeNode
from app.services.config_service import list_options_by_type
from app.services.product_catalog_service import (
    build_product_tree,
    list_product_catalog_items,
    list_product_catalog_items_by_inventory,
)
from app.services.shipping_company_service import list_active_shipping_companies
from app.services.system_settings_service import list_active_transit_warehouse_configs


router = APIRouter()


@router.get("/order-form-options", response_model=OrderFormOptionsResponse)
def get_order_form_options(db: Session = Depends(get_db)):
    product_items = list_product_catalog_items(db)
    shipping_companies = list_active_shipping_companies(db)
    transit_warehouses = list_active_transit_warehouse_configs(db)
    return OrderFormOptionsResponse(
        product_lines=[
            ConfigOptionItem.model_validate(item)
            for item in list_options_by_type(db, "product_line")
        ],
        product_tree=build_product_tree(product_items),
        warehouse_regions=[
            ConfigOptionItem.model_validate(item)
            for item in list_options_by_type(db, "warehouse_region")
        ],
        local_countries=[
            ConfigOptionItem.model_validate(item)
            for item in list_options_by_type(db, "country_type")
        ],
        shipping_companies=[
            ShippingCompanyOptionItem.model_validate(item)
            for item in shipping_companies
        ],
        transit_warehouses=[
            TransitWarehouseOptionItem.model_validate(item)
            for item in transit_warehouses
        ],
        suppliers=[
            ConfigOptionItem.model_validate(item)
            for item in list_options_by_type(db, "supplier")
        ],
    )


@router.get("/order-available-products", response_model=list[ProductTreeNode])
def get_order_available_products(
    country: str = Query(..., min_length=1),
    warehouse_region: str = Query(..., min_length=1),
    db: Session = Depends(get_db),
):
    product_items = list_product_catalog_items_by_inventory(
        db,
        country=country,
        warehouse_region=warehouse_region,
    )
    return build_product_tree(product_items)
