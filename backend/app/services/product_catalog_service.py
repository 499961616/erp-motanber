from collections import OrderedDict

from sqlalchemy import and_, func, or_
from sqlalchemy.orm import Session

from app.models.inventory_stock import InventoryStock
from app.models.product_catalog import ProductCatalog
from app.schemas.product_catalog import ProductSkuOption, ProductTreeNode


def _normalized_sql_lookup(column):
    return func.lower(func.replace(func.coalesce(column, ""), " ", ""))


def list_product_catalog_items(db: Session) -> list[ProductCatalog]:
    return (
        db.query(ProductCatalog)
        .filter(ProductCatalog.status == 1)
        .order_by(
            ProductCatalog.sort_no.asc(),
            ProductCatalog.product_name.asc(),
            ProductCatalog.product_code.asc(),
            ProductCatalog.color.asc(),
        )
        .all()
    )


def list_product_catalog_items_by_inventory(
    db: Session,
    *,
    country: str,
    warehouse_region: str,
    warehouse_address: str | None = None,
) -> list[ProductCatalog]:
    normalized_country = str(country or "").strip()
    normalized_warehouse_region = str(warehouse_region or "").strip()
    normalized_warehouse_address = str(warehouse_address or "").strip()
    if not normalized_country or not normalized_warehouse_region or not normalized_warehouse_address:
        return []

    return (
        db.query(ProductCatalog)
        .join(
            InventoryStock,
            (_normalized_sql_lookup(InventoryStock.product_code) == _normalized_sql_lookup(ProductCatalog.product_code))
            & (_normalized_sql_lookup(InventoryStock.color) == _normalized_sql_lookup(ProductCatalog.color)),
        )
        .filter(
            ProductCatalog.status == 1,
            InventoryStock.country == normalized_country,
            InventoryStock.warehouse_region == normalized_warehouse_region,
            InventoryStock.external_warehouse_name == normalized_warehouse_address,
        )
        .order_by(
            ProductCatalog.sort_no.asc(),
            ProductCatalog.product_name.asc(),
            ProductCatalog.product_code.asc(),
            ProductCatalog.color.asc(),
        )
        .all()
    )


def list_common_inventory_locations_for_products(
    db: Session,
    requested_items,
    *,
    country: str | None = None,
) -> list[dict[str, str]]:
    requested_keys = {
        (
            "".join(str(getattr(item, "product_code", "") or "").strip().lower().split()),
            "".join(str(getattr(item, "color", "") or "").strip().lower().split()),
        )
        for item in requested_items
    }
    requested_keys.discard(("", ""))
    if not requested_keys:
        return []

    sku_filters = [
        and_(
            _normalized_sql_lookup(InventoryStock.product_code) == product_code,
            _normalized_sql_lookup(InventoryStock.color) == color,
        )
        for product_code, color in requested_keys
    ]
    query = (
        db.query(
            InventoryStock.product_code,
            InventoryStock.color,
            InventoryStock.country,
            InventoryStock.warehouse_region,
            InventoryStock.external_warehouse_name,
        )
        .join(
            ProductCatalog,
            (_normalized_sql_lookup(InventoryStock.product_code) == _normalized_sql_lookup(ProductCatalog.product_code))
            & (_normalized_sql_lookup(InventoryStock.color) == _normalized_sql_lookup(ProductCatalog.color)),
        )
        .filter(ProductCatalog.status == 1, or_(*sku_filters))
    )
    normalized_country = str(country or "").strip()
    if normalized_country:
        query = query.filter(InventoryStock.country == normalized_country)

    return _intersect_inventory_location_rows(requested_keys, query.distinct().all())


def _intersect_inventory_location_rows(
    requested_keys: set[tuple[str, str]],
    rows,
) -> list[dict[str, str]]:
    locations_by_sku: dict[tuple[str, str], set[tuple[str, str, str]]] = {key: set() for key in requested_keys}
    display_values: dict[tuple[str, str, str], tuple[str, str, str]] = {}
    for product_code, color, row_country, warehouse_region, warehouse_address in rows:
        sku_key = (
            "".join(str(product_code or "").strip().lower().split()),
            "".join(str(color or "").strip().lower().split()),
        )
        if sku_key not in locations_by_sku:
            continue
        display_path = (
            str(row_country or "").strip(),
            str(warehouse_region or "").strip(),
            str(warehouse_address or "").strip(),
        )
        if not all(display_path):
            continue
        normalized_path = tuple("".join(value.lower().split()) for value in display_path)
        locations_by_sku[sku_key].add(normalized_path)
        display_values.setdefault(normalized_path, display_path)

    common_paths = set.intersection(*(locations_by_sku[key] for key in requested_keys))
    return [
        {
            "country": display_values[path][0],
            "warehouse_region": display_values[path][1],
            "warehouse_address": display_values[path][2],
        }
        for path in sorted(common_paths)
    ]


def build_product_tree(items: list[ProductCatalog]) -> list[ProductTreeNode]:
    tree: OrderedDict[str, dict] = OrderedDict()

    for item in items:
        product_bucket = tree.setdefault(
            item.product_name,
            {
                "image_url": item.image_url,
                "sku_items": [],
            },
        )
        if not product_bucket["image_url"] and item.image_url:
            product_bucket["image_url"] = item.image_url
        product_bucket["sku_items"].append(
            ProductSkuOption(
                product_code=item.product_code,
                color=item.color,
                image_url=item.image_url,
            )
        )

    result: list[ProductTreeNode] = []
    for product_name, product_meta in tree.items():
        result.append(
            ProductTreeNode(
                product_name=product_name,
                image_url=product_meta["image_url"],
                sku_items=product_meta["sku_items"],
            )
        )
    return result
