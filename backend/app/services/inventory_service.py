import csv
import re
from io import BytesIO, StringIO

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from sqlalchemy import func
from sqlalchemy.orm import Query, Session

from app.models.config_option import ConfigOption
from app.models.inventory_stock import InventoryStock
from app.models.inventory_transaction import InventoryTransaction
from app.models.product_catalog import ProductCatalog
from app.services.config_service import list_options_by_type
from app.schemas.inventory import (
    InventoryAdjustmentRequest,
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


def _parse_inventory_csv_rows(content: bytes) -> list[tuple[str, str, str, str]]:
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ValueError("INVALID_IMPORT_FILE") from exc

    reader = csv.reader(StringIO(text))
    rows: list[tuple[str, str, str, str]] = []
    for row in reader:
        if not any(_normalize_text(cell) for cell in row):
            continue
        padded = list(row[:4]) + [""] * max(0, 4 - len(row))
        rows.append(tuple(_normalize_text(item) for item in padded[:4]))
    return rows


def _parse_inventory_excel_rows(content: bytes) -> list[tuple[str, str, str, str]]:
    try:
        workbook = load_workbook(filename=BytesIO(content), read_only=True, data_only=True)
    except Exception as exc:  # noqa: BLE001
        raise ValueError("INVALID_IMPORT_FILE") from exc

    sheet = workbook.active
    rows: list[tuple[str, str, str, str]] = []
    for row in sheet.iter_rows(values_only=True):
        values = [_normalize_text(cell) for cell in row[:4]]
        values += [""] * max(0, 4 - len(values))
        if not any(values):
            continue
        rows.append(tuple(values[:4]))
    workbook.close()
    return rows


def _strip_inventory_header(rows: list[tuple[str, str, str, str]]) -> list[tuple[str, str, str, str]]:
    if not rows:
        return rows

    first_row = tuple(_normalize_text(value).replace(" ", "").lower() for value in rows[0])
    if first_row in {
        ("产品sku（产品名称/sku/颜色）", "国家", "erp仓库地区", "库存数量"),
        ("产品sku(产品名称/sku/颜色)", "国家", "erp仓库地区", "库存数量"),
        ("sku", "国家", "erp仓库地区", "库存数量"),
        ("productsku", "country", "erpwarehouseregion", "quantity"),
    }:
        return rows[1:]
    return rows


def _resolve_inventory_product(
    raw_value: str,
    *,
    products_by_label: dict[str, ProductCatalog],
    products_by_code: dict[str, list[ProductCatalog]],
) -> ProductCatalog | None:
    value = _normalize_text(raw_value)
    if not value:
        return None

    product = products_by_label.get(value)
    if product is not None:
        return product

    if "::" in value:
        product_code, color = (_normalize_text(part) for part in value.split("::", 1))
        candidates = products_by_code.get(product_code, [])
        for item in candidates:
            if item.color == color:
                return item

    candidates = products_by_code.get(value, [])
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


def _to_stock_item(row) -> InventoryStockItem:
    stock, product_name = row
    return InventoryStockItem(
        id=stock.id,
        product_name=product_name or stock.product_code,
        product_code=stock.product_code,
        color=stock.color,
        country=stock.country,
        warehouse_region=stock.warehouse_region,
        current_qty=stock.current_qty,
        in_transit_qty=stock.in_transit_qty,
        remark=stock.remark,
        created_at=stock.created_at,
        updated_at=stock.updated_at,
    )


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
    low_stock_threshold: int | None = None,
) -> tuple[list[InventoryStockItem], int]:
    product_sq = _build_product_catalog_subquery(db)
    query = _build_stock_query(db, product_sq)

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
    if low_stock_threshold is not None:
        query = query.filter(InventoryStock.current_qty <= int(low_stock_threshold))

    total = query.count()
    rows = (
        query.order_by(InventoryStock.updated_at.desc(), InventoryStock.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return [_to_stock_item(row) for row in rows], total


def _build_stock_item_by_id(db: Session, stock_id: int) -> InventoryStockItem | None:
    row = _build_stock_query(db).filter(InventoryStock.id == stock_id).first()
    if row is None:
        return None
    return _to_stock_item(row)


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
        current_qty=payload.initial_qty,
        in_transit_qty=payload.initial_in_transit_qty,
        remark=payload.remark,
    )
    db.add(item)
    db.flush()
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
    db.commit()
    result = _build_stock_item_by_id(db, item.id)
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
    item.remark = payload.remark
    db.commit()
    return _build_stock_item_by_id(db, stock_id)


def delete_inventory_stock(db: Session, stock_id: int) -> bool:
    item = _get_stock(db, stock_id)
    if item is None:
        return False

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

    products_by_label = {_build_inventory_sku_label(item): item for item in products}
    products_by_code: dict[str, list[ProductCatalog]] = {}
    for item in products:
        products_by_code.setdefault(item.product_code, []).append(item)

    enabled_country_values = {_normalize_text(item.config_value) for item in countries}
    enabled_warehouse_values = {_normalize_text(item.config_value) for item in warehouse_regions}

    for product_value, country, warehouse_region, quantity_value in rows:
        result.total_count += 1

        normalized_country = _normalize_text(country)
        normalized_warehouse = _normalize_text(warehouse_region)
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

        duplicate = _find_inventory_duplicate_for_import(
            db,
            product_name=product.product_name,
            product_code=product.product_code,
            color=product.color,
            country=normalized_country,
            warehouse_region=normalized_warehouse,
        )
        if duplicate is not None:
            result.skipped_count += 1
            continue

        stock = InventoryStock(
            product_code=product.product_code,
            color=product.color,
            country=normalized_country,
            warehouse_region=normalized_warehouse,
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
        result.created_count += 1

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

    sheet["A2"] = "请从右侧参考区复制产品SKU（建议整格复制，不要手输）"
    sheet["A2"].fill = note_fill
    sheet["A2"].font = Font(color="065F46", bold=True)
    sheet.merge_cells("A2:D2")

    example_product = products[0] if products else None
    example_country = countries[0].config_value if countries else "马来西亚"
    example_warehouse = warehouse_regions[0].config_value if warehouse_regions else "马来-bigseller-跨境"
    sheet.append(
        [
            _build_inventory_sku_label(example_product)
            if example_product
            else "示例产品A / SKU-A001 / 红色",
            example_country,
            example_warehouse,
            100,
        ]
    )

    sheet["F1"] = "参考产品SKU（复制这一列到 A 列）"
    sheet["G1"] = "国家"
    sheet["H1"] = "ERP仓库地区"
    sheet["I1"] = "仓库所属国家"
    for cell in sheet["F1:I1"][0]:
        cell.font = Font(bold=True)
        cell.fill = ref_fill
        cell.alignment = Alignment(horizontal="center", vertical="center")

    max_reference_rows = max(len(products), len(countries), len(warehouse_regions))
    for index in range(max_reference_rows):
        row_no = index + 2
        if index < len(products):
            sheet[f"F{row_no}"] = _build_inventory_sku_label(products[index])
        if index < len(countries):
            sheet[f"G{row_no}"] = countries[index].config_value
        if index < len(warehouse_regions):
            sheet[f"H{row_no}"] = warehouse_regions[index].config_value
            sheet[f"I{row_no}"] = warehouse_regions[index].country_value or "-"

    sheet.freeze_panes = "A3"
    sheet.column_dimensions["A"].width = 34
    sheet.column_dimensions["B"].width = 18
    sheet.column_dimensions["C"].width = 28
    sheet.column_dimensions["D"].width = 14
    sheet.column_dimensions["F"].width = 34
    sheet.column_dimensions["G"].width = 18
    sheet.column_dimensions["H"].width = 28
    sheet.column_dimensions["I"].width = 18

    reference_sheet.append(["说明项", "内容"])
    reference_sheet.append(["导入判重", "系统按 产品名称 + SKU + 颜色 + 国家 + ERP仓库地区 全部一致时才判定为已存在。"])
    reference_sheet.append(["第一列怎么填", "建议直接复制模板里 F 列的“产品名称 / SKU / 颜色”，不要手输产品名称。"])
    reference_sheet.append(["库存数量", "只能填写 0 或正整数。"])
    reference_sheet.append(["重复数据", "如果同一 产品名称 + SKU + 颜色 + 国家 + ERP仓库地区 已存在，则自动跳过。"])
    reference_sheet.append(["默认状态", "导入仅允许启用中的产品、国家和 ERP仓库地区。"])

    for cell in reference_sheet[1]:
        cell.font = Font(bold=True)
        cell.fill = header_fill

    reference_sheet.column_dimensions["A"].width = 18
    reference_sheet.column_dimensions["B"].width = 88

    output = BytesIO()
    workbook.save(output)
    workbook.close()
    return output.getvalue()
