import csv
from dataclasses import dataclass
from io import BytesIO, StringIO

from openpyxl import load_workbook
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.models.order_tracking_no import OrderTrackingNo
from app.models.shipping_company import ShippingCompany
from app.schemas.settings import ShippingCompanyManagePayload


@dataclass
class ShippingCompanyImportResult:
    created_count: int = 0
    updated_count: int = 0
    skipped_count: int = 0

    @property
    def total_count(self) -> int:
        return self.created_count + self.updated_count + self.skipped_count


def _normalize_text(value: str | None) -> str:
    return str(value or "").strip()


def _normalize_code(value: str | None) -> str:
    return _normalize_text(value).lower()


def list_active_shipping_companies(db: Session) -> list[ShippingCompany]:
    return (
        db.query(ShippingCompany)
        .filter(ShippingCompany.status == 1)
        .order_by(ShippingCompany.company_name.asc(), ShippingCompany.id.asc())
        .all()
    )


def list_all_shipping_companies(
    db: Session,
    *,
    page: int = 1,
    page_size: int = 50,
    keyword: str | None = None,
) -> tuple[list[ShippingCompany], int]:
    query = db.query(ShippingCompany)
    normalized_keyword = (keyword or "").strip()
    if normalized_keyword:
        like_keyword = f"%{normalized_keyword}%"
        query = query.filter(
            or_(
                ShippingCompany.company_name.like(like_keyword),
                ShippingCompany.company_code.like(like_keyword),
                ShippingCompany.company_type.like(like_keyword),
            )
        )
    total = query.count()
    items = (
        query.order_by(ShippingCompany.company_name.asc(), ShippingCompany.id.asc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return items, total


def _get_shipping_company_by_code(db: Session, company_code: str) -> ShippingCompany | None:
    normalized_code = _normalize_code(company_code)
    if not normalized_code:
        return None
    return (
        db.query(ShippingCompany)
        .filter(ShippingCompany.company_code == normalized_code)
        .first()
    )


def get_shipping_company_by_code_or_name(db: Session, value: str | None) -> ShippingCompany | None:
    normalized_text = _normalize_text(value)
    normalized_code = _normalize_code(value)
    if not normalized_text:
        return None
    return (
        db.query(ShippingCompany)
        .filter(
            or_(
                ShippingCompany.company_code == normalized_code,
                ShippingCompany.company_name == normalized_text,
            )
        )
        .first()
    )


def create_shipping_company(
    db: Session,
    *,
    payload: ShippingCompanyManagePayload,
    operator_id: int | None,
) -> ShippingCompany:
    company_code = _normalize_code(payload.company_code)
    if _get_shipping_company_by_code(db, company_code) is not None:
        raise ValueError("SHIPPING_COMPANY_CODE_EXISTS")

    item = ShippingCompany(
        company_name=_normalize_text(payload.company_name),
        company_code=company_code,
        company_type=_normalize_text(payload.company_type),
        status=payload.status,
        created_by=operator_id,
        updated_by=operator_id,
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


def update_shipping_company(
    db: Session,
    *,
    company_id: int,
    payload: ShippingCompanyManagePayload,
    operator_id: int | None,
) -> ShippingCompany | None:
    item = db.query(ShippingCompany).filter(ShippingCompany.id == company_id).first()
    if item is None:
        return None

    company_code = _normalize_code(payload.company_code)
    duplicate = _get_shipping_company_by_code(db, company_code)
    if duplicate is not None and duplicate.id != company_id:
        raise ValueError("SHIPPING_COMPANY_CODE_EXISTS")

    old_code = item.company_code
    old_name = item.company_name
    item.company_name = _normalize_text(payload.company_name)
    item.company_code = company_code
    item.company_type = _normalize_text(payload.company_type)
    item.status = payload.status
    item.updated_by = operator_id

    if old_code != item.company_code:
        (
            db.query(OrderTrackingNo)
            .filter(
                or_(
                    OrderTrackingNo.shipping_company == old_code,
                    OrderTrackingNo.shipping_company == old_name,
                )
            )
            .update({OrderTrackingNo.shipping_company: item.company_code}, synchronize_session=False)
        )

    db.commit()
    db.refresh(item)
    return item


def delete_shipping_company(db: Session, *, company_id: int) -> bool:
    item = db.query(ShippingCompany).filter(ShippingCompany.id == company_id).first()
    if item is None:
        return False
    if (
        db.query(OrderTrackingNo.id)
        .filter(
            or_(
                OrderTrackingNo.shipping_company == item.company_code,
                OrderTrackingNo.shipping_company == item.company_name,
            )
        )
        .first()
        is not None
    ):
        raise ValueError("SHIPPING_COMPANY_IN_USE")
    db.delete(item)
    db.commit()
    return True


def _parse_csv_rows(content: bytes) -> list[tuple[str, str, str]]:
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ValueError("INVALID_IMPORT_FILE") from exc
    reader = csv.reader(StringIO(text))
    rows: list[tuple[str, str, str]] = []
    for row in reader:
        if not any(_normalize_text(cell) for cell in row):
            continue
        padded = list(row[:3]) + [""] * max(0, 3 - len(row))
        rows.append((_normalize_text(padded[0]), _normalize_text(padded[1]), _normalize_text(padded[2])))
    return rows


def _parse_excel_rows(content: bytes) -> list[tuple[str, str, str]]:
    try:
        workbook = load_workbook(filename=BytesIO(content), read_only=True, data_only=True)
    except Exception as exc:
        raise ValueError("INVALID_IMPORT_FILE") from exc
    sheet = workbook.active
    rows: list[tuple[str, str, str]] = []
    for row in sheet.iter_rows(values_only=True):
        values = [_normalize_text(cell) for cell in row[:3]]
        values += [""] * max(0, 3 - len(values))
        if not any(values):
            continue
        rows.append((values[0], values[1], values[2]))
    workbook.close()
    return rows


def _strip_header(rows: list[tuple[str, str, str]]) -> list[tuple[str, str, str]]:
    if not rows:
        return rows
    first = tuple(_normalize_text(value) for value in rows[0])
    if first == ("公司名称", "公司编码", "公司类型"):
        return rows[1:]
    return rows


def import_shipping_companies(
    db: Session,
    *,
    file_name: str,
    content: bytes,
    operator_id: int | None,
    overwrite_existing: bool = True,
) -> ShippingCompanyImportResult:
    lower_name = file_name.lower()
    if lower_name.endswith(".csv"):
        rows = _parse_csv_rows(content)
    elif lower_name.endswith(".xlsx"):
        rows = _parse_excel_rows(content)
    else:
        raise ValueError("UNSUPPORTED_IMPORT_FILE")

    rows = _strip_header(rows)
    result = ShippingCompanyImportResult()

    for company_name, company_code, company_type in rows:
        if not company_name or not company_code or not company_type:
            result.skipped_count += 1
            continue

        normalized_code = _normalize_code(company_code)
        existing = _get_shipping_company_by_code(db, normalized_code)
        if existing is None:
            db.add(
                ShippingCompany(
                    company_name=company_name,
                    company_code=normalized_code,
                    company_type=company_type,
                    status=1,
                    created_by=operator_id,
                    updated_by=operator_id,
                )
            )
            db.flush()
            result.created_count += 1
            continue

        if not overwrite_existing:
            result.skipped_count += 1
            continue

        old_code = existing.company_code
        old_name = existing.company_name
        existing.company_name = company_name
        existing.company_type = company_type
        existing.status = 1
        existing.updated_by = operator_id
        if old_code != normalized_code:
            (
                db.query(OrderTrackingNo)
                .filter(
                    or_(
                        OrderTrackingNo.shipping_company == old_code,
                        OrderTrackingNo.shipping_company == old_name,
                    )
                )
                .update({OrderTrackingNo.shipping_company: normalized_code}, synchronize_session=False)
            )
        result.updated_count += 1

    db.commit()
    return result
