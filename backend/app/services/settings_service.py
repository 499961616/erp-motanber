import csv
from dataclasses import dataclass
from io import BytesIO, StringIO
from uuid import uuid4

from openpyxl import Workbook, load_workbook
from sqlalchemy import and_
from sqlalchemy.orm import Session

from app.models.config_option import ConfigOption
from app.models.inventory_stock import InventoryStock
from app.models.order import Order
from app.models.product_catalog import ProductCatalog
from app.schemas.settings import ConfigOptionManagePayload, ProductCatalogManagePayload


REFERENCE_BLOCK_MESSAGE = "有订单引用此数据，无法删除，只能修改"
INVENTORY_REFERENCE_BLOCK_MESSAGE = "有库存引用此产品。"



@dataclass
class ProductCatalogImportResult:
    created_count: int = 0
    updated_count: int = 0
    skipped_count: int = 0

    @property
    def total_count(self) -> int:
        return self.created_count + self.updated_count + self.skipped_count


def _build_config_key(config_type: str) -> str:
    return f"{config_type}_{uuid4().hex[:12]}"


def _normalize_warehouse_address(value: str | None) -> str | None:
    normalized = str(value or "").replace("\r\n", "\n").replace("\r", "\n").strip()
    if not normalized:
        return None
    items: list[str] = []
    for part in normalized.split("\n"):
        current = part.strip()
        if current and current not in items:
            items.append(current)
    return "\n".join(items) if items else None


def _normalize_optional_text(value: str | None) -> str | None:
    normalized = str(value or "").strip()
    return normalized or None


def list_all_config_options(db: Session, config_type: str) -> list[ConfigOption]:
    return (
        db.query(ConfigOption)
        .filter(ConfigOption.config_type == config_type)
        .order_by(ConfigOption.sort_no.asc(), ConfigOption.id.asc())
        .all()
    )


def create_config_option(
    db: Session,
    *,
    config_type: str,
    payload: ConfigOptionManagePayload,
    operator_id: int | None,
) -> ConfigOption:
    country_value = payload.country_value.strip() if payload.country_value else None
    warehouse_address = _normalize_warehouse_address(payload.warehouse_address)
    item = ConfigOption(
        config_type=config_type,
        config_key=_build_config_key(config_type),
        config_value=payload.config_value.strip(),
        country_value=country_value,
        warehouse_name=_normalize_optional_text(payload.warehouse_name),
        warehouse_address=warehouse_address,
        receiver_address=_normalize_warehouse_address(payload.receiver_address),
        return_address=_normalize_warehouse_address(payload.return_address),
        erp_name=_normalize_optional_text(payload.erp_name),
        erp_url=_normalize_optional_text(payload.erp_url),
        sort_no=payload.sort_no,
        status=payload.status,
        remark=payload.remark,
        created_by=operator_id,
        updated_by=operator_id,
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


def update_config_option(
    db: Session,
    *,
    config_type: str,
    option_id: int,
    payload: ConfigOptionManagePayload,
    operator_id: int | None,
) -> ConfigOption | None:
    item = (
        db.query(ConfigOption)
        .filter(ConfigOption.id == option_id, ConfigOption.config_type == config_type)
        .first()
    )
    if item is None:
        return None

    item.config_value = payload.config_value.strip()
    item.country_value = payload.country_value.strip() if payload.country_value else None
    item.warehouse_name = _normalize_optional_text(payload.warehouse_name)
    item.warehouse_address = _normalize_warehouse_address(payload.warehouse_address)
    item.receiver_address = _normalize_warehouse_address(payload.receiver_address)
    item.return_address = _normalize_warehouse_address(payload.return_address)
    item.erp_name = _normalize_optional_text(payload.erp_name)
    item.erp_url = _normalize_optional_text(payload.erp_url)
    item.sort_no = payload.sort_no
    item.status = payload.status
    item.remark = payload.remark
    item.updated_by = operator_id
    db.commit()
    db.refresh(item)
    return item


def _config_option_has_order_reference(db: Session, *, config_type: str, config_value: str) -> bool:
    value = config_value.strip()
    if config_type == "country_type":
        field = Order.country
    elif config_type == "warehouse_region":
        field = Order.erp_warehouse_region
    elif config_type == "supplier":
        field = Order.supplier_name
    else:
        return False

    return db.query(Order.id).filter(field == value).first() is not None


def delete_config_option(db: Session, *, config_type: str, option_id: int) -> bool:
    item = (
        db.query(ConfigOption)
        .filter(ConfigOption.id == option_id, ConfigOption.config_type == config_type)
        .first()
    )
    if item is None:
        return False
    if _config_option_has_order_reference(db, config_type=config_type, config_value=item.config_value):
        raise ValueError(REFERENCE_BLOCK_MESSAGE)
    db.delete(item)
    db.commit()
    return True


def list_all_product_catalog_items(db: Session) -> list[ProductCatalog]:
    return (
        db.query(ProductCatalog)
        .order_by(
            ProductCatalog.sort_no.asc(),
            ProductCatalog.product_name.asc(),
            ProductCatalog.product_code.asc(),
            ProductCatalog.color.asc(),
        )
        .all()
    )


def _normalize_text(value: str | None) -> str:
    return str(value or "").strip()


def _normalize_lookup_text(value: str | None) -> str:
    return _normalize_text(value).replace(" ", "").lower()


def _parse_product_catalog_csv_rows(content: bytes) -> list[tuple[str, str, str, str]]:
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


def _parse_product_catalog_excel_rows(content: bytes) -> list[tuple[str, str, str, str]]:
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


def _strip_product_catalog_header(rows: list[tuple[str, str, str, str]]) -> list[tuple[str, str, str, str]]:
    if not rows:
        return rows
    first = tuple(_normalize_text(value).lower() for value in rows[0])
    if first in {
        ("图片url", "产品名称", "sku", "颜色"),
        ("image_url", "product_name", "sku", "color"),
    }:
        return rows[1:]
    return rows


def _find_product_catalog_duplicate(
    db: Session,
    *,
    product_code: str,
    color: str,
) -> ProductCatalog | None:
    return (
        db.query(ProductCatalog)
        .filter(
            ProductCatalog.product_code == product_code,
            ProductCatalog.color == color,
        )
        .first()
    )


def _find_catalog_item(db: Session, item_id: int) -> ProductCatalog | None:
    return db.query(ProductCatalog).filter(ProductCatalog.id == item_id).first()


def _product_catalog_has_order_reference(db: Session, item: ProductCatalog) -> bool:
    return (
        db.query(Order.id)
        .filter(
            and_(
                Order.product_name == item.product_name,
                Order.product_code == item.product_code,
                Order.color == item.color,
            )
        )
        .first()
        is not None
    )


def _product_catalog_has_inventory_reference(db: Session, item: ProductCatalog) -> bool:
    return (
        db.query(InventoryStock.id)
        .filter(
            and_(
                InventoryStock.product_code == item.product_code,
                InventoryStock.color == item.color,
            )
        )
        .first()
        is not None
    )


def build_product_catalog_groups(items: list[ProductCatalog]) -> list[dict]:
    return [
        {
            "id": item.id,
            "product_name": item.product_name,
            "product_code": item.product_code,
            "color": item.color,
            "image_url": item.image_url,
            "sort_no": item.sort_no,
            "status": item.status,
            "remark": item.remark,
        }
        for item in items
    ]


def create_product_catalog_item(db: Session, payload: ProductCatalogManagePayload) -> ProductCatalog:
    item = ProductCatalog(
        product_name=payload.product_name.strip(),
        product_code=payload.product_code.strip(),
        goods_name=payload.product_name.strip(),
        color=payload.color.strip(),
        image_url=payload.image_url,
        sort_no=payload.sort_no,
        status=payload.status,
        remark=payload.remark,
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


def update_product_catalog_item(
    db: Session,
    *,
    item_id: int,
    payload: ProductCatalogManagePayload,
) -> ProductCatalog | None:
    item = _find_catalog_item(db, item_id)
    if item is None:
        return None

    item.product_name = payload.product_name.strip()
    item.product_code = payload.product_code.strip()
    item.goods_name = payload.product_name.strip()
    item.color = payload.color.strip()
    item.image_url = payload.image_url
    item.sort_no = payload.sort_no
    item.status = payload.status
    item.remark = payload.remark
    db.commit()
    db.refresh(item)
    return item


def delete_product_catalog_item(db: Session, item_id: int) -> bool:
    item = _find_catalog_item(db, item_id)
    if item is None:
        return False
    if _product_catalog_has_inventory_reference(db, item):
        raise ValueError(INVENTORY_REFERENCE_BLOCK_MESSAGE)
    if _product_catalog_has_order_reference(db, item):
        raise ValueError(REFERENCE_BLOCK_MESSAGE)
    db.delete(item)
    db.commit()
    return True


def import_product_catalog_items(
    db: Session,
    *,
    file_name: str,
    content: bytes,
) -> ProductCatalogImportResult:
    lower_name = file_name.lower()
    if lower_name.endswith(".csv"):
        rows = _parse_product_catalog_csv_rows(content)
    elif lower_name.endswith(".xlsx"):
        rows = _parse_product_catalog_excel_rows(content)
    else:
        raise ValueError("UNSUPPORTED_IMPORT_FILE")

    rows = _strip_product_catalog_header(rows)
    result = ProductCatalogImportResult()

    for image_url, product_name, product_code, color in rows:
        normalized_image_url = _normalize_text(image_url) or None
        normalized_product_name = _normalize_text(product_name)
        normalized_product_code = _normalize_text(product_code)
        normalized_color = _normalize_text(color)

        if not normalized_product_name or not normalized_product_code or not normalized_color:
            result.skipped_count += 1
            continue

        existing = _find_product_catalog_duplicate(
            db,
            product_code=normalized_product_code,
            color=normalized_color,
        )
        if existing is not None:
            existing.product_name = normalized_product_name
            existing.product_code = normalized_product_code
            existing.goods_name = normalized_product_name
            existing.color = normalized_color
            existing.image_url = normalized_image_url
            result.updated_count += 1
            continue
        db.add(
            ProductCatalog(
                product_name=normalized_product_name,
                product_code=normalized_product_code,
                goods_name=normalized_product_name,
                color=normalized_color,
                image_url=normalized_image_url,
                sort_no=0,
                status=1,
                remark=None,
            )
        )
        db.flush()
        result.created_count += 1

    db.commit()
    return result


def build_product_catalog_import_template() -> bytes:
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "产品SKU导入模板"
    sheet.append(["图片URL", "产品名称", "SKU", "颜色"])
    sheet.append(["https://example.com/demo-1.jpg", "示例产品A", "SKU-A001", "红色"])
    sheet.append(["https://example.com/demo-2.jpg", "示例产品B", "SKU-B001", "黑色"])

    output = BytesIO()
    workbook.save(output)
    workbook.close()
    return output.getvalue()


