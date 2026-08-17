from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.auth import get_current_user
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
from app.services.user_data_permission_service import (
    filter_product_items_for_user,
    list_user_data_permissions,
    user_has_full_data_access,
)


router = APIRouter()


def _normalize_text(value) -> str:
    return str(value or "").strip()


def _parse_warehouse_addresses(value: str | None) -> list[str]:
    import re

    return [item.strip() for item in re.split(r"[\r\n,，;；|]+", str(value or "")) if item.strip()]


def _scope_matches_value(scope_value: str | None, target_value: str) -> bool:
    scope = _normalize_text(scope_value)
    return not scope or scope == _normalize_text(target_value)


def _filter_order_location_options(db: Session, current_user, countries, warehouse_regions):
    if user_has_full_data_access(current_user):
        return countries, warehouse_regions

    permissions = list_user_data_permissions(db, current_user.id)
    if not permissions:
        return [], []

    filtered_regions = []
    visible_countries = set()
    for region in warehouse_regions:
        country_value = _normalize_text(region.country_value)
        region_value = _normalize_text(region.config_value)
        if not country_value or not region_value:
            continue

        matched_permissions = [
            permission
            for permission in permissions
            if _scope_matches_value(permission.country, country_value)
            and _scope_matches_value(permission.erp_warehouse_region, region_value)
        ]
        if not matched_permissions:
            continue

        region_addresses = _parse_warehouse_addresses(region.warehouse_address)
        allowed_addresses = []
        for permission in matched_permissions:
            permission_address = _normalize_text(permission.erp_warehouse_address)
            if not permission_address:
                allowed_addresses = region_addresses
                break
            if permission_address in region_addresses and permission_address not in allowed_addresses:
                allowed_addresses.append(permission_address)

        if not allowed_addresses:
            continue

        visible_countries.add(country_value)
        filtered_regions.append(
            {
                "id": region.id,
                "config_type": region.config_type,
                "config_key": region.config_key,
                "config_value": region.config_value,
                "country_value": region.country_value,
                "warehouse_name": region.warehouse_name,
                "warehouse_address": ",".join(allowed_addresses),
                "receiver_address": region.receiver_address,
                "return_address": region.return_address,
                "erp_name": region.erp_name,
                "erp_url": region.erp_url,
                "sort_no": region.sort_no,
                "status": region.status,
            }
        )

    filtered_countries = [
        country
        for country in countries
        if _normalize_text(country.config_value) in visible_countries
    ]
    return filtered_countries, filtered_regions


@router.get("/order-form-options", response_model=OrderFormOptionsResponse)
def get_order_form_options(
    db: Session = Depends(get_db),
    current_user = Depends(get_current_user),
):
    product_items = list_product_catalog_items(db)
    shipping_companies = list_active_shipping_companies(db)
    transit_warehouses = list_active_transit_warehouse_configs(db)
    countries = list_options_by_type(db, "country_type")
    warehouse_regions = list_options_by_type(db, "warehouse_region")
    countries, warehouse_regions = _filter_order_location_options(
        db,
        current_user,
        countries,
        warehouse_regions,
    )
    return OrderFormOptionsResponse(
        product_lines=[
            ConfigOptionItem.model_validate(item)
            for item in list_options_by_type(db, "product_line")
        ],
        product_tree=build_product_tree(product_items),
        warehouse_regions=[
            ConfigOptionItem.model_validate(item)
            for item in warehouse_regions
        ],
        local_countries=[
            ConfigOptionItem.model_validate(item)
            for item in countries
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
    warehouse_address: str = Query(..., min_length=1),
    db: Session = Depends(get_db),
    current_user = Depends(get_current_user),
):
    product_items = list_product_catalog_items_by_inventory(
        db,
        country=country,
        warehouse_region=warehouse_region,
        warehouse_address=warehouse_address,
    )
    product_items = filter_product_items_for_user(
        db,
        current_user,
        product_items,
        country=country,
        warehouse_region=warehouse_region,
        warehouse_address=warehouse_address,
    )
    return build_product_tree(product_items)
