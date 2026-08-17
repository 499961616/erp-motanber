from collections import OrderedDict

from sqlalchemy import func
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
