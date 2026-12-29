import csv
import re
from datetime import datetime
from io import BytesIO, StringIO

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Query, Session

from app.models.config_option import ConfigOption
from app.models.inventory_claim import InventoryClaim
from app.models.inventory_stock import InventoryStock
from app.models.inventory_transaction import InventoryTransaction
from app.models.product_catalog import ProductCatalog
from app.services.config_service import list_options_by_type
from app.services.user_data_permission_service import apply_inventory_visibility_filter
from app.schemas.inventory import (
    InventoryClaimUserItem,
    InventoryAdjustmentRequest,
    InventoryDashboardVisibilityRequest,
    InventoryImportResult,
    InventoryStockCreateRequest,
    InventoryStockItem,
    InventoryStockUpdateRequest,
)


CHANGE_TYPES = {"INITIAL", "IN", "OUT", "ADJUST"}

INVENTORY_IMPORT_HEADERS = (
    "产品SKU（产品名称 / SKU / 颜色）",
    "国家",
    "ERP仓库地区",
    "仓库地址",
    "库存数量",
)


def list_inventory_warehouse_regions(db: Session) -> list[ConfigOption]:
    return (
        db.query(ConfigOption)
        .filter(ConfigOption.config_type == "warehouse_region")
        .order_by(ConfigOption.sort_no.asc(), ConfigOption.id.asc())
        .all()
    )


def _get_warehouse_region_option(db: Session, warehouse_region: str) -> ConfigOption | None:
    return (
        db.query(ConfigOption)
        .filter(
            ConfigOption.config_type == "warehouse_region",
            ConfigOption.config_value == warehouse_region,
        )
        .first()
    )


def _get_product_catalog_item(db: Session, product_code: str, color: str) -> ProductCatalog | None:
    normalized_product_code = _normalize_lookup_text(product_code)
    normalized_color = _normalize_lookup_text(color)
    return (
        db.query(ProductCatalog)
        .filter(
            _normalized_sql_lookup(ProductCatalog.product_code) == normalized_product_code,
            _normalized_sql_lookup(ProductCatalog.color) == normalized_color,
            ProductCatalog.status == 1,
        )
        .order_by(ProductCatalog.id.asc())
        .first()
    )


def _list_inventory_products(db: Session) -> list[ProductCatalog]:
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


def _list_inventory_countries(db: Session) -> list[ConfigOption]:
    return list_options_by_type(db, "country_type")


def _normalize_text(value: str | None) -> str:
    return re.sub(r"\s+", " ", str(value or "").strip())


def _normalize_lookup_text(value: str | None) -> str:
    return _normalize_text(value).replace(" ", "").lower()


def _normalized_sql_lookup(column):
    return func.lower(func.replace(func.coalesce(column, ""), " ", ""))


def _build_inventory_sku_label(product: ProductCatalog) -> str:
    return f"{product.product_name} / {product.product_code} / {product.color}"


def _parse_inventory_csv_rows(content: bytes) -> list[tuple[str, str, str, str, str]]:
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ValueError("INVALID_IMPORT_FILE") from exc

    reader = csv.reader(StringIO(text))
    rows: list[tuple[str, str, str, str, str]] = []
    for row in reader:
        if not any(_normalize_text(cell) for cell in row):
            continue
        padded = list(row[:5]) + [""] * max(0, 5 - len(row))
        rows.append(tuple(_normalize_text(item) for item in padded[:5]))
    return rows


def _parse_inventory_excel_rows(content: bytes) -> list[tuple[str, str, str, str, str]]:
    try:
        workbook = load_workbook(filename=BytesIO(content), read_only=True, data_only=True)
    except Exception as exc:  # noqa: BLE001
        raise ValueError("INVALID_IMPORT_FILE") from exc

    sheet = workbook.active
    rows: list[tuple[str, str, str, str, str]] = []
    for row in sheet.iter_rows(values_only=True):
        values = [_normalize_text(cell) for cell in row[:5]]
        values += [""] * max(0, 5 - len(values))
        if not any(values):
            continue
        rows.append(tuple(values[:5]))
    workbook.close()
    return rows


def _strip_inventory_header(rows: list[tuple[str, str, str, str, str]]) -> list[tuple[str, str, str, str, str]]:
    if not rows:
        return rows

    first_row = tuple(_normalize_text(value).replace(" ", "").lower() for value in rows[0])
    if first_row in {
        ("产品sku（产品名称/sku/颜色）", "国家", "erp仓库地区", "仓库地址", "库存数量"),
        ("产品sku(产品名称/sku/颜色)", "国家", "erp仓库地区", "仓库地址", "库存数量"),
        ("sku", "国家", "erp仓库地区", "仓库地址", "库存数量"),
        ("productsku", "country", "erpwarehouseregion", "warehouseaddress", "quantity"),
    }:
        return rows[1:]
    return rows


def _parse_warehouse_address_values(value: str | None) -> list[str]:
    normalized = str(value or "").replace("\r\n", "\n").replace("\r", "\n").strip()
    if not normalized:
        return []

    parts = re.split(r"[\n,，;；/|]+", normalized)
    result: list[str] = []
    seen: set[str] = set()
    for part in parts:
        item = _normalize_text(part)
        if not item:
            continue
        lowered = item.lower()
        if lowered in seen:
            continue
        seen.add(lowered)
        result.append(item)
    return result


def _resolve_inventory_product(
    raw_value: str,
    *,
    products_by_label: dict[str, ProductCatalog],
    products_by_code: dict[str, list[ProductCatalog]],
) -> ProductCatalog | None:
    value = _normalize_text(raw_value)
    if not value:
        return None

    normalized_value = _normalize_lookup_text(value)

    product = products_by_label.get(normalized_value)
    if product is not None:
        return product

    if "::" in value:
        product_code, color = (_normalize_text(part) for part in value.split("::", 1))
        candidates = products_by_code.get(_normalize_lookup_text(product_code), [])
        normalized_color = _normalize_lookup_text(color)
        for item in candidates:
            if _normalize_lookup_text(item.color) == normalized_color:
                return item

    candidates = products_by_code.get(normalized_value, [])
    if len(candidates) == 1:
        return candidates[0]

    return None


def _find_inventory_duplicate_for_import(
    db: Session,
    *,
    product_name: str,
    product_code: str,
    color: str,
    country: str,
    warehouse_region: str,
    external_warehouse_name: str,
):
    product_sq = _build_product_catalog_subquery(db)
    return (
        db.query(InventoryStock.id)
        .outerjoin(
            product_sq,
            (product_sq.c.product_code_lookup == _normalized_sql_lookup(InventoryStock.product_code))
            & (product_sq.c.color_lookup == _normalized_sql_lookup(InventoryStock.color)),
        )
        .filter(
            _normalized_sql_lookup(product_sq.c.product_name) == _normalize_lookup_text(product_name),
            _normalized_sql_lookup(InventoryStock.product_code) == _normalize_lookup_text(product_code),
            _normalized_sql_lookup(InventoryStock.color) == _normalize_lookup_text(color),
            InventoryStock.country == country,
            InventoryStock.warehouse_region == warehouse_region,
            InventoryStock.external_warehouse_name == external_warehouse_name,
        )
        .first()
    )


def _get_stock(db: Session, stock_id: int) -> InventoryStock | None:
    return db.query(InventoryStock).filter(InventoryStock.id == stock_id).first()


def _build_product_catalog_subquery(db: Session):
    return (
        db.query(
            ProductCatalog.product_code.label("product_code"),
            ProductCatalog.color.label("color"),
            func.max(ProductCatalog.product_name).label("product_name"),
            _normalized_sql_lookup(ProductCatalog.product_code).label("product_code_lookup"),
            _normalized_sql_lookup(ProductCatalog.color).label("color_lookup"),
        )
        .group_by(ProductCatalog.product_code, ProductCatalog.color)
        .subquery()
    )


def _build_stock_query(db: Session, product_sq=None) -> Query:
    if product_sq is None:
        product_sq = _build_product_catalog_subquery(db)
    return (
        db.query(
            InventoryStock,
            product_sq.c.product_name,
        )
        .outerjoin(
            product_sq,
            (product_sq.c.product_code_lookup == _normalized_sql_lookup(InventoryStock.product_code))
            & (product_sq.c.color_lookup == _normalized_sql_lookup(InventoryStock.color)),
        )
    )


def _to_stock_item(
    row,
    *,
    claim_users: list[InventoryClaimUserItem] | None = None,
    operator_id: int | None = None,
) -> InventoryStockItem:
    stock, product_name = row
    claims = claim_users or []
    current_claim = next(
        (item for item in claims if operator_id is not None and item.operator_id == operator_id),
        None,
    )
    first_claim = claims[0] if claims else None
    return InventoryStockItem(
        id=stock.id,
        product_name=product_name or stock.product_code,
        product_code=stock.product_code,
        color=stock.color,
        country=stock.country,
        warehouse_region=stock.warehouse_region,
        external_warehouse_name=stock.external_warehouse_name or "",
        current_qty=stock.current_qty,
        in_transit_qty=stock.in_transit_qty,
        claimed_by_id=current_claim.operator_id if current_claim else (first_claim.operator_id if first_claim else None),
        claimed_by_name=current_claim.operator_name if current_claim else (first_claim.operator_name if first_claim else None),
        claimed_at=current_claim.claimed_at if current_claim else (first_claim.claimed_at if first_claim else None),
        claimed_users=claims,
        is_claimed_by_current_user=current_claim is not None,
        dashboard_visible=current_claim.dashboard_visible if current_claim else 1,
        remark=stock.remark,
        created_at=stock.created_at,
        updated_at=stock.updated_at,
    )


def _list_claim_users_by_stock_ids(db: Session, stock_ids: list[int]) -> dict[int, list[InventoryClaimUserItem]]:
    if not stock_ids:
        return {}
    rows = (
        db.query(InventoryClaim)
        .filter(InventoryClaim.stock_id.in_(stock_ids))
        .order_by(InventoryClaim.claimed_at.asc(), InventoryClaim.id.asc())
        .all()
    )
    result: dict[int, list[InventoryClaimUserItem]] = {}
    for row in rows:
        result.setdefault(row.stock_id, []).append(
            InventoryClaimUserItem(
                operator_id=row.operator_id,
                operator_name=row.operator_name,
                dashboard_visible=row.dashboard_visible,
                claimed_at=row.claimed_at,
            )
        )
    return result


def list_inventory_stocks(
    db: Session,
    *,
    page: int,
    page_size: int,
    keyword: str | None = None,
    product_name: str | None = None,
    product_code: str | None = None,
    color: str | None = None,
    country: str | None = None,
    warehouse_region: str | None = None,
    external_warehouse_name: str | None = None,
    low_stock_threshold: int | None = None,
    sort_by: str | None = None,
    sort_order: str | None = None,
    scope: str | None = None,
    operator_id: int | None = None,
    visibility_user=None,
) -> tuple[list[InventoryStockItem], int]:
    product_sq = _build_product_catalog_subquery(db)
    query = _build_stock_query(db, product_sq)
    if visibility_user is not None:
        query = apply_inventory_visibility_filter(query, visibility_user)

    if keyword:
        normalized_keyword = _normalize_lookup_text(keyword)
        haystack = func.concat(
            _normalized_sql_lookup(product_sq.c.product_name),
            _normalized_sql_lookup(InventoryStock.product_code),
        )
        query = query.filter(haystack.like(f"%{normalized_keyword}%"))
    if product_name:
        query = query.filter(
            _normalized_sql_lookup(product_sq.c.product_name).like(f"%{_normalize_lookup_text(product_name)}%")
        )
    if product_code:
        query = query.filter(
            _normalized_sql_lookup(InventoryStock.product_code).like(f"%{_normalize_lookup_text(product_code)}%")
        )
    if color:
        query = query.filter(_normalized_sql_lookup(InventoryStock.color).like(f"%{_normalize_lookup_text(color)}%"))
    if country:
        query = query.filter(InventoryStock.country == _normalize_text(country))
    if warehouse_region:
        query = query.filter(InventoryStock.warehouse_region == _normalize_text(warehouse_region))
    if external_warehouse_name is not None and _normalize_text(external_warehouse_name):
        query = query.filter(InventoryStock.external_warehouse_name == _normalize_text(external_warehouse_name))
    if low_stock_threshold is not None:
        query = query.filter(InventoryStock.current_qty <= int(low_stock_threshold))
    if _normalize_text(scope) == "mine":
        query = query.join(
            InventoryClaim,
            InventoryClaim.stock_id == InventoryStock.id,
        ).filter(InventoryClaim.operator_id == operator_id)

    normalized_sort_by = _normalize_text(sort_by)
    normalized_sort_order = _normalize_text(sort_order).lower()
    if normalized_sort_by == "current_qty" and normalized_sort_order in {"asc", "desc"}:
        primary_sort = InventoryStock.current_qty.asc() if normalized_sort_order == "asc" else InventoryStock.current_qty.desc()
        order_by_clauses = [primary_sort, InventoryStock.updated_at.desc(), InventoryStock.id.desc()]
    else:
        order_by_clauses = [InventoryStock.updated_at.desc(), InventoryStock.id.desc()]

    total = query.count()
    rows = (
        query.order_by(*order_by_clauses)
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    claim_users_by_stock_id = _list_claim_users_by_stock_ids(db, [row[0].id for row in rows])
    return [
        _to_stock_item(row, claim_users=claim_users_by_stock_id.get(row[0].id, []), operator_id=operator_id)
        for row in rows
    ], total


def claim_inventory_stock(
    db: Session,
    *,
    stock_id: int,
    operator_id: int,
    operator_name: str,
) -> InventoryStockItem | None:
    item = db.query(InventoryStock).filter(InventoryStock.id == stock_id).first()
    if item is None:
        return None
    existing = (
        db.query(InventoryClaim)
        .filter(InventoryClaim.stock_id == stock_id, InventoryClaim.operator_id == operator_id)
        .with_for_update()
        .first()
    )
    if existing is None:
        db.add(
            InventoryClaim(
                stock_id=stock_id,
                operator_id=operator_id,
                operator_name=operator_name,
                dashboard_visible=1,
                claimed_at=datetime.now(),
            )
        )
    elif existing.operator_name != operator_name:
        existing.operator_name = operator_name
    db.commit()
    return _build_stock_item_by_id(db, stock_id, operator_id=operator_id)


def batch_claim_inventory_stocks(
    db: Session,
    *,
    stock_ids: list[int],
    operator_id: int,
    operator_name: str,
) -> tuple[int, int]:
    claimed_count = 0
    skipped_count = 0
    unique_stock_ids = list(dict.fromkeys(stock_ids))
    existing_stock_ids = {
        item.id
        for item in db.query(InventoryStock.id).filter(InventoryStock.id.in_(unique_stock_ids)).all()
    }
    existing_claim_stock_ids = {
        item.stock_id
        for item in db.query(InventoryClaim.stock_id)
        .filter(
            InventoryClaim.stock_id.in_(unique_stock_ids),
            InventoryClaim.operator_id == operator_id,
        )
        .all()
    }
    for stock_id in unique_stock_ids:
        if stock_id not in existing_stock_ids:
            skipped_count += 1
            continue
        if stock_id in existing_claim_stock_ids:
            skipped_count += 1
            continue
        db.add(
            InventoryClaim(
                stock_id=stock_id,
                operator_id=operator_id,
                operator_name=operator_name,
                dashboard_visible=1,
                claimed_at=datetime.now(),
            )
        )
        claimed_count += 1
    db.commit()
    return claimed_count, skipped_count


def unclaim_inventory_stock(
    db: Session,
    *,
    stock_id: int,
    operator_id: int,
) -> InventoryStockItem | None:
    item = db.query(InventoryStock).filter(InventoryStock.id == stock_id).first()
    if item is None:
        return None
    claim = (
        db.query(InventoryClaim)
        .filter(InventoryClaim.stock_id == stock_id, InventoryClaim.operator_id == operator_id)
        .with_for_update()
        .first()
    )
    if claim is None:
        raise ValueError("STOCK_NOT_CLAIMED_BY_USER")
    db.delete(claim)
    db.commit()
    return _build_stock_item_by_id(db, stock_id, operator_id=operator_id)


def batch_unclaim_inventory_stocks(
    db: Session,
    *,
    stock_ids: list[int],
    operator_id: int,
) -> tuple[int, int]:
    unique_stock_ids = list(dict.fromkeys(stock_ids))
    if not unique_stock_ids:
        return 0, 0

    existing_stock_ids = {
        item.id
        for item in db.query(InventoryStock.id).filter(InventoryStock.id.in_(unique_stock_ids)).all()
    }
    claims = (
        db.query(InventoryClaim)
        .filter(
            InventoryClaim.stock_id.in_(unique_stock_ids),
            InventoryClaim.operator_id == operator_id,
        )
        .all()
    )
    claims_by_stock_id = {claim.stock_id: claim for claim in claims}

    unclaimed_count = 0
    skipped_count = 0
    for stock_id in unique_stock_ids:
        claim = claims_by_stock_id.get(stock_id)
        if stock_id not in existing_stock_ids or claim is None:
            skipped_count += 1
            continue
        db.delete(claim)
        unclaimed_count += 1
    if unclaimed_count:
        db.commit()
    return unclaimed_count, skipped_count


def update_inventory_dashboard_visibility(
    db: Session,
    *,
    stock_id: int,
    operator_id: int,
    payload: InventoryDashboardVisibilityRequest,
) -> InventoryStockItem | None:
    item = db.query(InventoryStock.id).filter(InventoryStock.id == stock_id).first()
    if item is None:
        return None
    claim = (
        db.query(InventoryClaim)
        .filter(InventoryClaim.stock_id == stock_id, InventoryClaim.operator_id == operator_id)
        .with_for_update()
        .first()
    )
    if claim is None:
        raise ValueError("STOCK_NOT_CLAIMED_BY_USER")
    claim.dashboard_visible = 1 if payload.dashboard_visible else 0
    db.commit()
    return _build_stock_item_by_id(db, stock_id, operator_id=operator_id)


def _build_stock_item_by_id(db: Session, stock_id: int, *, operator_id: int | None = None) -> InventoryStockItem | None:
    row = _build_stock_query(db).filter(InventoryStock.id == stock_id).first()
    if row is None:
        return None
    claim_users_by_stock_id = _list_claim_users_by_stock_ids(db, [stock_id])
    return _to_stock_item(row, claim_users=claim_users_by_stock_id.get(stock_id, []), operator_id=operator_id)


def _create_inventory_txn(
    db: Session,
    *,
    stock: InventoryStock,
    change_type: str,
    change_qty: int,
    before_qty: int,
    after_qty: int,
    biz_remark: str | None,
    operator_id: int | None,
    operator_name: str | None,
):
    db.add(
        InventoryTransaction(
            stock_id=stock.id,
            country=stock.country,
            warehouse_region=stock.warehouse_region,
            external_warehouse_name=stock.external_warehouse_name or "",
            product_code=stock.product_code,
            color=stock.color,
            change_type=change_type,
            change_qty=change_qty,
            before_qty=before_qty,
            after_qty=after_qty,
            biz_remark=biz_remark,
            operator_id=operator_id,
            operator_name=operator_name,
        )
    )


def create_inventory_stock(
    db: Session,
    *,
    payload: InventoryStockCreateRequest,
    operator_id: int | None,
    operator_name: str | None,
) -> InventoryStockItem:
    product_code = _normalize_text(payload.product_code)
    color = _normalize_text(payload.color)
    country = payload.country.strip()
    warehouse_region = payload.warehouse_region.strip()
    external_warehouse_name = _normalize_text(payload.external_warehouse_name)

    product = _get_product_catalog_item(db, product_code, color)
    if product is None:
        raise ValueError("PRODUCT_SKU_NOT_FOUND")
    product_code = product.product_code
    color = product.color

    warehouse_option = _get_warehouse_region_option(db, warehouse_region)
    if warehouse_option is None:
        raise ValueError("WAREHOUSE_NOT_FOUND")
    if warehouse_option.status != 1:
        raise ValueError("WAREHOUSE_DISABLED")

    duplicate = (
        db.query(InventoryStock.id)
        .filter(
            _normalized_sql_lookup(InventoryStock.product_code) == _normalize_lookup_text(product_code),
            _normalized_sql_lookup(InventoryStock.color) == _normalize_lookup_text(color),
            InventoryStock.country == country,
            InventoryStock.warehouse_region == warehouse_region,
            InventoryStock.external_warehouse_name == external_warehouse_name,
        )
        .first()
    )
    if duplicate is not None:
        raise ValueError("STOCK_ALREADY_EXISTS")

    item = InventoryStock(
        product_code=product_code,
        color=color,
        country=country,
        warehouse_region=warehouse_region,
        external_warehouse_name=external_warehouse_name,
        current_qty=payload.initial_qty,
        in_transit_qty=payload.initial_in_transit_qty,
        remark=payload.remark,
    )
    db.add(item)
    db.flush()
    stock_id = item.id
    _create_inventory_txn(
        db,
        stock=item,
        change_type="INITIAL",
        change_qty=payload.initial_qty,
        before_qty=0,
        after_qty=payload.initial_qty,
        biz_remark=payload.remark,
        operator_id=operator_id,
        operator_name=operator_name,
    )
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ValueError("STOCK_ALREADY_EXISTS") from exc
    result = _build_stock_item_by_id(db, stock_id)
    if result is None:
        raise ValueError("STOCK_NOT_FOUND")
    return result


def update_inventory_stock(
    db: Session,
    *,
    stock_id: int,
    payload: InventoryStockUpdateRequest,
) -> InventoryStockItem | None:
    item = _get_stock(db, stock_id)
    if item is None:
        return None

    product_code = _normalize_text(payload.product_code)
    color = _normalize_text(payload.color)
    country = payload.country.strip()
    warehouse_region = payload.warehouse_region.strip()
    external_warehouse_name = _normalize_text(payload.external_warehouse_name)

    product = _get_product_catalog_item(db, product_code, color)
    if product is None:
        raise ValueError("PRODUCT_SKU_NOT_FOUND")
    product_code = product.product_code
    color = product.color

    warehouse_option = _get_warehouse_region_option(db, warehouse_region)
    if warehouse_option is None:
        raise ValueError("WAREHOUSE_NOT_FOUND")
    if warehouse_option.status != 1:
        raise ValueError("WAREHOUSE_DISABLED")

    duplicate = (
        db.query(InventoryStock.id)
        .filter(
            _normalized_sql_lookup(InventoryStock.product_code) == _normalize_lookup_text(product_code),
            _normalized_sql_lookup(InventoryStock.color) == _normalize_lookup_text(color),
            InventoryStock.country == country,
            InventoryStock.warehouse_region == warehouse_region,
            InventoryStock.external_warehouse_name == external_warehouse_name,
            InventoryStock.id != stock_id,
        )
        .first()
    )
    if duplicate is not None:
        raise ValueError("STOCK_ALREADY_EXISTS")

    item.product_code = product_code
    item.color = color
    item.country = country
    item.warehouse_region = warehouse_region
    item.external_warehouse_name = external_warehouse_name
    item.remark = payload.remark
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ValueError("STOCK_ALREADY_EXISTS") from exc
    return _build_stock_item_by_id(db, stock_id)


def delete_inventory_stock(db: Session, stock_id: int) -> bool:
    item = _get_stock(db, stock_id)
    if item is None:
        return False

    db.query(InventoryClaim).filter(InventoryClaim.stock_id == stock_id).delete(synchronize_session=False)
    db.query(InventoryTransaction).filter(InventoryTransaction.stock_id == stock_id).delete(synchronize_session=False)
    db.delete(item)
    db.commit()
    return True


def adjust_inventory_stock(
    db: Session,
    *,
    stock_id: int,
    payload: InventoryAdjustmentRequest,
    operator_id: int | None,
    operator_name: str | None,
) -> InventoryStockItem | None:
    if payload.change_type not in CHANGE_TYPES - {"INITIAL"}:
        raise ValueError("INVALID_CHANGE_TYPE")

    item = db.query(InventoryStock).filter(InventoryStock.id == stock_id).with_for_update().first()
    if item is None:
        return None

    warehouse_option = _get_warehouse_region_option(db, item.warehouse_region)
    if warehouse_option is None or warehouse_option.status != 1:
        raise ValueError("WAREHOUSE_DISABLED")

    before_qty = item.current_qty
    if payload.change_type == "IN":
        delta = payload.change_qty
    elif payload.change_type == "OUT":
        delta = -payload.change_qty
    else:
        delta = payload.change_qty

    after_qty = before_qty + delta
    if after_qty < 0:
        raise ValueError("INSUFFICIENT_STOCK")

    item.current_qty = after_qty
    _create_inventory_txn(
        db,
        stock=item,
        change_type=payload.change_type,
        change_qty=delta,
        before_qty=before_qty,
        after_qty=after_qty,
        biz_remark=payload.remark,
        operator_id=operator_id,
        operator_name=operator_name,
    )
    db.commit()
    return _build_stock_item_by_id(db, stock_id)


def list_inventory_transactions(db: Session, stock_id: int) -> list[InventoryTransaction]:
    return (
        db.query(InventoryTransaction)
        .filter(InventoryTransaction.stock_id == stock_id)
        .order_by(InventoryTransaction.created_at.desc(), InventoryTransaction.id.desc())
        .all()
    )


def import_inventory_stocks(
    db: Session,
    *,
    file_name: str,
    content: bytes,
    operator_id: int | None,
    operator_name: str | None,
) -> InventoryImportResult:
    lower_name = file_name.lower()
    if lower_name.endswith(".csv"):
        rows = _parse_inventory_csv_rows(content)
    elif lower_name.endswith(".xlsx"):
        rows = _parse_inventory_excel_rows(content)
    else:
        raise ValueError("UNSUPPORTED_IMPORT_FILE")

    rows = _strip_inventory_header(rows)
    result = InventoryImportResult()

    products = _list_inventory_products(db)
    countries = _list_inventory_countries(db)
    warehouse_regions = [item for item in list_inventory_warehouse_regions(db) if item.status == 1]

    products_by_label = {_normalize_lookup_text(_build_inventory_sku_label(item)): item for item in products}
    products_by_code: dict[str, list[ProductCatalog]] = {}
    for item in products:
        products_by_code.setdefault(_normalize_lookup_text(item.product_code), []).append(item)

    enabled_country_values = {_normalize_text(item.config_value) for item in countries}
    enabled_warehouse_values = {_normalize_text(item.config_value) for item in warehouse_regions}
    warehouse_addresses_by_region = {
        _normalize_text(item.config_value): _parse_warehouse_address_values(item.warehouse_address)
        for item in warehouse_regions
    }

    for product_value, country, warehouse_region, warehouse_address, quantity_value in rows:
        result.total_count += 1

        normalized_country = _normalize_text(country)
        normalized_warehouse = _normalize_text(warehouse_region)
        normalized_warehouse_address = _normalize_text(warehouse_address)
        normalized_qty = _normalize_text(quantity_value)

        product = _resolve_inventory_product(
            product_value,
            products_by_label=products_by_label,
            products_by_code=products_by_code,
        )
        if product is None:
            result.skipped_count += 1
            continue

        if normalized_country not in enabled_country_values:
            result.skipped_count += 1
            continue

        if normalized_warehouse not in enabled_warehouse_values:
            result.skipped_count += 1
            continue

        configured_addresses = warehouse_addresses_by_region.get(normalized_warehouse, [])
        import_addresses = _parse_warehouse_address_values(normalized_warehouse_address)
        target_addresses = import_addresses or configured_addresses or [""]

        if configured_addresses:
            configured_address_lookup = {item.lower() for item in configured_addresses}
            if any(address.lower() not in configured_address_lookup for address in target_addresses):
                result.skipped_count += 1
                continue

        try:
            initial_qty = int(float(normalized_qty))
        except (TypeError, ValueError):
            result.skipped_count += 1
            continue
        if str(initial_qty) != normalized_qty and normalized_qty not in {f"{initial_qty}.0", f"+{initial_qty}"}:
            result.skipped_count += 1
            continue
        if initial_qty < 0:
            result.skipped_count += 1
            continue

        created_for_row = 0
        duplicate_for_row = False
        for target_address in target_addresses:
            duplicate = _find_inventory_duplicate_for_import(
                db,
                product_name=product.product_name,
                product_code=product.product_code,
                color=product.color,
                country=normalized_country,
                warehouse_region=normalized_warehouse,
                external_warehouse_name=target_address,
            )
            if duplicate is not None:
                duplicate_for_row = True
                continue

            stock = InventoryStock(
                product_code=product.product_code,
                color=product.color,
                country=normalized_country,
                warehouse_region=normalized_warehouse,
                external_warehouse_name=target_address,
                current_qty=initial_qty,
                in_transit_qty=0,
                remark="Excel导入",
            )
            db.add(stock)
            db.flush()
            _create_inventory_txn(
                db,
                stock=stock,
                change_type="INITIAL",
                change_qty=initial_qty,
                before_qty=0,
                after_qty=initial_qty,
                biz_remark="Excel导入",
                operator_id=operator_id,
                operator_name=operator_name,
            )
            created_for_row += 1

        result.created_count += created_for_row
        if created_for_row == 0 or duplicate_for_row:
            result.skipped_count += 1

    db.commit()
    return result


def build_inventory_import_template(db: Session) -> bytes:
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "库存导入模板"
    reference_sheet = workbook.create_sheet("填写说明")

    products = _list_inventory_products(db)
    countries = _list_inventory_countries(db)
    warehouse_regions = [item for item in list_inventory_warehouse_regions(db) if item.status == 1]

    sheet.append(list(INVENTORY_IMPORT_HEADERS))
    header_fill = PatternFill(fill_type="solid", fgColor="D9EAF7")
    note_fill = PatternFill(fill_type="solid", fgColor="ECFDF5")
    ref_fill = PatternFill(fill_type="solid", fgColor="F8FAFC")

    for cell in sheet[1]:
        cell.font = Font(bold=True)
        cell.fill = header_fill
        cell.alignment = Alignment(horizontal="center", vertical="center")

    sheet["A2"] = "请从右侧参考区域复制产品SKU，仓库地址支持单个或多个，多个可用逗号、分号、斜杠或换行分隔"
    sheet["A2"].fill = note_fill
    sheet["A2"].font = Font(color="065F46", bold=True)
    sheet.merge_cells("A2:E2")

    example_product = products[0] if products else None
    example_country = countries[0].config_value if countries else "马来西亚"
    example_warehouse = warehouse_regions[0].config_value if warehouse_regions else "示例仓区"
    example_addresses = (
        _parse_warehouse_address_values(warehouse_regions[0].warehouse_address)
        if warehouse_regions
        else []
    )
    sheet.append(
        [
            _build_inventory_sku_label(example_product)
            if example_product
            else "示例产品A / SKU-A001 / 红色",
            example_country,
            example_warehouse,
            " / ".join(example_addresses[:2]) if example_addresses else "",
            100,
        ]
    )

    sheet["G1"] = "参考产品SKU（复制到A列）"
    sheet["H1"] = "国家"
    sheet["I1"] = "ERP仓库地区"
    sheet["J1"] = "仓库地址"
    for cell in sheet["G1:J1"][0]:
        cell.font = Font(bold=True)
        cell.fill = ref_fill
        cell.alignment = Alignment(horizontal="center", vertical="center")

    max_reference_rows = max(len(products), len(countries), len(warehouse_regions))
    for index in range(max_reference_rows):
        row_no = index + 2
        if index < len(products):
            sheet[f"G{row_no}"] = _build_inventory_sku_label(products[index])
        if index < len(countries):
            sheet[f"H{row_no}"] = countries[index].config_value
        if index < len(warehouse_regions):
            sheet[f"I{row_no}"] = warehouse_regions[index].config_value
            sheet[f"J{row_no}"] = " / ".join(
                _parse_warehouse_address_values(warehouse_regions[index].warehouse_address)
            )

    sheet.freeze_panes = "A3"
    sheet.column_dimensions["A"].width = 34
    sheet.column_dimensions["B"].width = 18
    sheet.column_dimensions["C"].width = 24
    sheet.column_dimensions["D"].width = 30
    sheet.column_dimensions["E"].width = 14
    sheet.column_dimensions["G"].width = 34
    sheet.column_dimensions["H"].width = 18
    sheet.column_dimensions["I"].width = 24
    sheet.column_dimensions["J"].width = 36

    reference_sheet.append(["说明项", "内容"])
    reference_sheet.append(["导入列", "模板现在包含 产品SKU、国家、ERP仓库地区、仓库地址、库存数量 五列。"])
    reference_sheet.append(["仓库地址", "可填写单个仓库地址，也可在同一个单元格里填写多个仓库地址。支持逗号、中文逗号、分号、斜杠、竖线或换行分隔。"])
    reference_sheet.append(["自动拆分", "同一行如果包含多个仓库地址，导入时会自动拆成多条库存记录，每条对应一个仓库地址。"])
    reference_sheet.append(["空地址处理", "如果仓库地址留空，系统会自动使用该 ERP 仓库地区在基础设置里配置的全部仓库地址，并生成多条库存。"])
    reference_sheet.append(["重复判断", "系统按 产品名称 + SKU + 颜色 + 国家 + ERP仓库地区 + 仓库地址 判重，已存在的数据会跳过。"])
    reference_sheet.append(["地址校验", "如果导入填写了仓库地址，且该地址不在 ERP 仓库地区的已配置地址内，该行会跳过。"])
    reference_sheet.append(["库存数量", "只能填写 0 或正整数。"])

    for cell in reference_sheet[1]:
        cell.font = Font(bold=True)
        cell.fill = header_fill

    reference_sheet.column_dimensions["A"].width = 18
    reference_sheet.column_dimensions["B"].width = 96

    output = BytesIO()
    workbook.save(output)
    workbook.close()
    return output.getvalue()
