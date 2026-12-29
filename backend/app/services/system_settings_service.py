import requests
from datetime import datetime
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.models.system_api_config import SystemApiConfig
from app.models.transit_sync_log import TransitSyncLog
from app.schemas.system_settings import (
    CaptchaPlatformConfigPayload,
    ExpressApiConfigPayload,
    TransitWarehouseConfigPayload,
)
from app.services.notification_service import create_captcha_balance_low_notifications


EXPRESS_CONFIG_TYPE = "express_api"
KUAIDI100_PROVIDER_CODE = "kuaidi100"
KUAIDI100_PROVIDER_NAME = "\u5feb\u9012100"
KUAIDI100_QUERY_URL = "https://poll.kuaidi100.com/poll/query.do"

CAPTCHA_PLATFORM_CONFIG_TYPE = "captcha_platform"
BINGTOP_PROVIDER_CODE = "bingtop"
BINGTOP_PROVIDER_NAME = "\u51b0\u62d3\u6253\u7801\u5e73\u53f0"
BINGTOP_API_URL = "http://www.bingtop.com/ocr/upload/"
BINGTOP_POINTS_URL = "http://www.bingtop.com/ocr/check_points/"
BINGTOP_BALANCE_THRESHOLD = 100

TRANSIT_WAREHOUSE_CONFIG_TYPE = "transit_warehouse"
MULUPOST_PROVIDER_CODE = "mulupost"
MULUPOST_PROVIDER_NAME = "Mulupost"
BEST800_PROVIDER_CODE = "best800"
BEST800_PROVIDER_NAME = "\u767e\u4e16\u5feb\u9012"
BAOHAN_PROVIDER_CODE = "baohan"
BAOHAN_PROVIDER_NAME = "\u5b9d\u6db5\u7269\u6d41"
AMYIGO_PROVIDER_CODE = "amyigo"
AMYIGO_PROVIDER_NAME = "\u9cb2\u8fd0\u7269\u6d41"


def _normalize_text(value: str | None) -> str:
    return str(value or "").strip()


def _normalize_transit_log_message(message: str | None, sync_status: str | None) -> str | None:
    text = _normalize_text(message)
    if not text:
        return None
    if text and set(text) <= {"?"}:
        defaults = {
            "RUNNING": "\u540c\u6b65\u4e2d",
            "SUCCESS": "\u540c\u6b65\u6210\u529f",
            "NO_MATCH": "\u672a\u5339\u914d\u5230\u7269\u6d41\u4e2d\u8f6c\u4ed3\u7ed3\u679c",
            "SKIPPED": "\u672a\u6267\u884c\u4e2d\u8f6c\u4ed3\u540c\u6b65",
            "FAILED": "\u540c\u6b65\u5931\u8d25",
            "IGNORED": "\u5df2\u5ffd\u7565",
        }
        return defaults.get(sync_status or "", "\u540c\u6b65\u7ed3\u679c\u672a\u77e5")
    return text


def _normalize_region_values(
    warehouse_regions: list[str] | None = None,
    warehouse_region: str | None = None,
) -> list[str]:
    values = warehouse_regions
    if values is None:
        normalized_single = _normalize_text(warehouse_region)
        values = normalized_single.split(",") if normalized_single else []
    normalized: list[str] = []
    for value in values:
        item = _normalize_text(value)
        if item and item not in normalized:
            normalized.append(item)
    return sorted(normalized)


def _serialize_region_values(regions: list[str]) -> str | None:
    return ", ".join(regions) if regions else None


def _parse_region_values(warehouse_region: str | None) -> list[str]:
    return _normalize_region_values(warehouse_region=warehouse_region)


def _matches_region(config_regions: list[str], warehouse_region: str | None) -> bool:
    normalized_region = _normalize_text(warehouse_region)
    return bool(normalized_region and normalized_region in config_regions)


def serialize_transit_warehouse_config(item: SystemApiConfig) -> dict:
    regions = _parse_region_values(item.warehouse_region)
    return {
        "id": item.id,
        "config_type": item.config_type,
        "provider_code": item.provider_code,
        "provider_name": item.provider_name,
        "api_base_url": item.api_base_url,
        "api_key": item.api_key,
        "api_secret": item.api_secret,
        "warehouse_region": item.warehouse_region,
        "warehouse_regions": regions,
        "polling_interval_minutes": item.polling_interval_minutes,
        "status": item.status,
        "remark": item.remark,
    }


def _format_dt(value: datetime | None) -> str | None:
    if value is None:
        return None
    return value.strftime("%Y-%m-%d %H:%M:%S")


def _check_bingtop_points(account: str, password: str) -> tuple[int | None, str | None]:
    try:
        response = requests.post(
            BINGTOP_POINTS_URL,
            data={"username": account, "password": password},
            timeout=15,
        )
        data = response.json()
    except Exception:  # noqa: BLE001
        return None, "查询失败"

    if data.get("code") != 0:
        return None, _normalize_text(data.get("msg")) or "查询失败"

    try:
        return int(data.get("data", {}).get("points")), None
    except Exception:  # noqa: BLE001
        return None, "查询失败"


def enrich_captcha_platform_balance(db: Session, items: list[SystemApiConfig]) -> list[SystemApiConfig]:
    notification_created = False
    for item in items:
        account = _normalize_text(item.api_key)
        password = _normalize_text(item.api_secret)
        if not account or not password:
            item.balance_points = None
            item.balance_status = "未配置账号"
            continue

        points, error_message = _check_bingtop_points(account, password)
        item.balance_points = points
        item.balance_status = error_message
        if points is not None and points < BINGTOP_BALANCE_THRESHOLD:
            notification_created = (
                create_captcha_balance_low_notifications(
                    db,
                    account=account,
                    balance_points=points,
                    threshold=BINGTOP_BALANCE_THRESHOLD,
                )
                or notification_created
            )
    if notification_created:
        db.commit()
    return items


def _list_system_api_configs(
    db: Session,
    *,
    config_type: str,
    page: int,
    page_size: int,
    keyword: str | None,
) -> tuple[list[SystemApiConfig], int]:
    query = db.query(SystemApiConfig).filter(SystemApiConfig.config_type == config_type)
    normalized_keyword = (keyword or "").strip()
    if normalized_keyword:
        like_keyword = f"%{normalized_keyword}%"
        query = query.filter(
            or_(
                SystemApiConfig.provider_name.like(like_keyword),
                SystemApiConfig.provider_code.like(like_keyword),
                SystemApiConfig.api_base_url.like(like_keyword),
                SystemApiConfig.api_key.like(like_keyword),
                SystemApiConfig.warehouse_region.like(like_keyword),
                SystemApiConfig.remark.like(like_keyword),
            )
        )
    items = (
        query.order_by(SystemApiConfig.status.desc(), SystemApiConfig.id.asc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    total = len(items) if page == 1 and len(items) < page_size else query.count()
    return items, total


def _get_active_system_api_config(db: Session, *, config_type: str, provider_code: str) -> SystemApiConfig | None:
    return (
        db.query(SystemApiConfig)
        .filter(
            SystemApiConfig.config_type == config_type,
            SystemApiConfig.provider_code == provider_code,
            SystemApiConfig.status == 1,
        )
        .order_by(SystemApiConfig.id.asc())
        .first()
    )


def _create_system_api_config(
    db: Session,
    *,
    config_type: str,
    provider_code: str,
    provider_name: str,
    api_base_url: str | None,
    api_key: str | None,
    api_secret: str | None,
    warehouse_region: str | None,
    polling_interval_minutes: int,
    status: int,
    remark: str | None,
    operator_id: int | None,
    duplicate_error: str,
) -> SystemApiConfig:
    existing = (
        db.query(SystemApiConfig)
        .filter(
            SystemApiConfig.config_type == config_type,
            SystemApiConfig.provider_code == provider_code,
        )
        .first()
    )
    if existing is not None:
        raise ValueError(duplicate_error)

    item = SystemApiConfig(
        config_type=config_type,
        provider_code=provider_code,
        provider_name=provider_name,
        api_base_url=api_base_url,
        api_key=api_key,
        api_secret=api_secret,
        warehouse_region=warehouse_region,
        polling_interval_minutes=polling_interval_minutes,
        status=status,
        remark=remark,
        created_by=operator_id,
        updated_by=operator_id,
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


def _update_system_api_config(
    db: Session,
    *,
    config_id: int,
    config_type: str,
    provider_code: str,
    provider_name: str,
    api_base_url: str | None,
    api_key: str | None,
    api_secret: str | None,
    warehouse_region: str | None,
    polling_interval_minutes: int,
    status: int,
    remark: str | None,
    operator_id: int | None,
    duplicate_error: str,
) -> SystemApiConfig | None:
    item = db.query(SystemApiConfig).filter(SystemApiConfig.id == config_id, SystemApiConfig.config_type == config_type).first()
    if item is None:
        return None

    duplicate = (
        db.query(SystemApiConfig)
        .filter(
            SystemApiConfig.config_type == config_type,
            SystemApiConfig.provider_code == provider_code,
            SystemApiConfig.id != config_id,
        )
        .first()
    )
    if duplicate is not None:
        raise ValueError(duplicate_error)

    item.provider_code = provider_code
    item.provider_name = provider_name
    item.api_base_url = api_base_url
    item.api_key = api_key
    item.api_secret = api_secret
    item.warehouse_region = warehouse_region
    item.polling_interval_minutes = polling_interval_minutes
    item.status = status
    item.remark = remark
    item.updated_by = operator_id
    db.commit()
    db.refresh(item)
    return item


def _delete_system_api_config(db: Session, *, config_id: int, config_type: str) -> bool:
    item = db.query(SystemApiConfig).filter(SystemApiConfig.id == config_id, SystemApiConfig.config_type == config_type).first()
    if item is None:
        return False
    db.delete(item)
    db.commit()
    return True


def list_express_api_configs(
    db: Session,
    *,
    page: int = 1,
    page_size: int = 50,
    keyword: str | None = None,
) -> tuple[list[SystemApiConfig], int]:
    return _list_system_api_configs(
        db,
        config_type=EXPRESS_CONFIG_TYPE,
        page=page,
        page_size=page_size,
        keyword=keyword,
    )


def get_active_express_api_config(db: Session, provider_code: str = KUAIDI100_PROVIDER_CODE) -> SystemApiConfig | None:
    return _get_active_system_api_config(db, config_type=EXPRESS_CONFIG_TYPE, provider_code=provider_code)


def create_express_api_config(
    db: Session,
    *,
    payload: ExpressApiConfigPayload,
    operator_id: int | None,
) -> SystemApiConfig:
    return _create_system_api_config(
        db,
        config_type=EXPRESS_CONFIG_TYPE,
        provider_code=payload.provider_code.strip(),
        provider_name=payload.provider_name.strip(),
        api_base_url=payload.api_base_url.strip() if payload.api_base_url else KUAIDI100_QUERY_URL,
        api_key=payload.api_key.strip() if payload.api_key else None,
        api_secret=payload.api_secret.strip() if payload.api_secret else None,
        warehouse_region=None,
        polling_interval_minutes=payload.polling_interval_minutes,
        status=payload.status,
        remark=payload.remark,
        operator_id=operator_id,
        duplicate_error="EXPRESS_CONFIG_EXISTS",
    )


def update_express_api_config(
    db: Session,
    *,
    config_id: int,
    payload: ExpressApiConfigPayload,
    operator_id: int | None,
) -> SystemApiConfig | None:
    return _update_system_api_config(
        db,
        config_id=config_id,
        config_type=EXPRESS_CONFIG_TYPE,
        provider_code=payload.provider_code.strip(),
        provider_name=payload.provider_name.strip(),
        api_base_url=payload.api_base_url.strip() if payload.api_base_url else KUAIDI100_QUERY_URL,
        api_key=payload.api_key.strip() if payload.api_key else None,
        api_secret=payload.api_secret.strip() if payload.api_secret else None,
        warehouse_region=None,
        polling_interval_minutes=payload.polling_interval_minutes,
        status=payload.status,
        remark=payload.remark,
        operator_id=operator_id,
        duplicate_error="EXPRESS_CONFIG_EXISTS",
    )


def delete_express_api_config(db: Session, config_id: int) -> bool:
    return _delete_system_api_config(db, config_id=config_id, config_type=EXPRESS_CONFIG_TYPE)


def list_captcha_platform_configs(
    db: Session,
    *,
    page: int = 1,
    page_size: int = 50,
    keyword: str | None = None,
    refresh_balance: bool = False,
) -> tuple[list[SystemApiConfig], int]:
    items, total = _list_system_api_configs(
        db,
        config_type=CAPTCHA_PLATFORM_CONFIG_TYPE,
        page=page,
        page_size=page_size,
        keyword=keyword,
    )
    # GET 列表默认只返回已存的余额字段，不触发外呼刷新（保持只读语义）。
    # 后台任务可显式传入 refresh_balance=True 调用 enrich 以刷新余额。
    if refresh_balance:
        items = enrich_captcha_platform_balance(db, items)
    return items, total


def get_active_captcha_platform_config(db: Session, provider_code: str = BINGTOP_PROVIDER_CODE) -> SystemApiConfig | None:
    return _get_active_system_api_config(db, config_type=CAPTCHA_PLATFORM_CONFIG_TYPE, provider_code=provider_code)


def create_captcha_platform_config(
    db: Session,
    *,
    payload: CaptchaPlatformConfigPayload,
    operator_id: int | None,
) -> SystemApiConfig:
    return _create_system_api_config(
        db,
        config_type=CAPTCHA_PLATFORM_CONFIG_TYPE,
        provider_code=payload.provider_code.strip(),
        provider_name=payload.provider_name.strip(),
        api_base_url=payload.api_base_url.strip() if payload.api_base_url else BINGTOP_API_URL,
        api_key=payload.api_key.strip() if payload.api_key else None,
        api_secret=payload.api_secret.strip() if payload.api_secret else None,
        warehouse_region=None,
        polling_interval_minutes=payload.polling_interval_minutes,
        status=payload.status,
        remark=payload.remark,
        operator_id=operator_id,
        duplicate_error="CAPTCHA_PLATFORM_CONFIG_EXISTS",
    )


def update_captcha_platform_config(
    db: Session,
    *,
    config_id: int,
    payload: CaptchaPlatformConfigPayload,
    operator_id: int | None,
) -> SystemApiConfig | None:
    return _update_system_api_config(
        db,
        config_id=config_id,
        config_type=CAPTCHA_PLATFORM_CONFIG_TYPE,
        provider_code=payload.provider_code.strip(),
        provider_name=payload.provider_name.strip(),
        api_base_url=payload.api_base_url.strip() if payload.api_base_url else BINGTOP_API_URL,
        api_key=payload.api_key.strip() if payload.api_key else None,
        api_secret=payload.api_secret.strip() if payload.api_secret else None,
        warehouse_region=None,
        polling_interval_minutes=payload.polling_interval_minutes,
        status=payload.status,
        remark=payload.remark,
        operator_id=operator_id,
        duplicate_error="CAPTCHA_PLATFORM_CONFIG_EXISTS",
    )


def delete_captcha_platform_config(db: Session, config_id: int) -> bool:
    return _delete_system_api_config(db, config_id=config_id, config_type=CAPTCHA_PLATFORM_CONFIG_TYPE)


def list_transit_warehouse_configs(
    db: Session,
    *,
    page: int = 1,
    page_size: int = 50,
    keyword: str | None = None,
) -> tuple[list[SystemApiConfig], int]:
    return _list_system_api_configs(
        db,
        config_type=TRANSIT_WAREHOUSE_CONFIG_TYPE,
        page=page,
        page_size=page_size,
        keyword=keyword,
    )


def list_active_transit_warehouse_configs(db: Session) -> list[SystemApiConfig]:
    return (
        db.query(SystemApiConfig)
        .filter(
            SystemApiConfig.config_type == TRANSIT_WAREHOUSE_CONFIG_TYPE,
            SystemApiConfig.status == 1,
        )
        .order_by(SystemApiConfig.warehouse_region.asc(), SystemApiConfig.id.asc())
        .all()
    )


def get_active_transit_warehouse_config(
    db: Session,
    provider_code: str | None = MULUPOST_PROVIDER_CODE,
    warehouse_region: str | None = None,
) -> SystemApiConfig | None:
    query = db.query(SystemApiConfig).filter(
        SystemApiConfig.config_type == TRANSIT_WAREHOUSE_CONFIG_TYPE,
        SystemApiConfig.status == 1,
    )
    if _normalize_text(provider_code):
        query = query.filter(SystemApiConfig.provider_code == provider_code)
    if _normalize_text(warehouse_region):
        for candidate in query.order_by(SystemApiConfig.id.asc()).all():
            if _matches_region(_parse_region_values(candidate.warehouse_region), warehouse_region):
                return candidate
    return (
        query.filter(
            or_(
                SystemApiConfig.warehouse_region.is_(None),
                SystemApiConfig.warehouse_region == "",
            )
        )
        .order_by(SystemApiConfig.id.asc())
        .first()
    )


def create_transit_warehouse_config(
    db: Session,
    *,
    payload: TransitWarehouseConfigPayload,
    operator_id: int | None,
) -> SystemApiConfig:
    normalized_regions = _normalize_region_values(payload.warehouse_regions, payload.warehouse_region)
    serialized_regions = _serialize_region_values(normalized_regions)
    item = SystemApiConfig(
        config_type=TRANSIT_WAREHOUSE_CONFIG_TYPE,
        provider_code=payload.provider_code.strip(),
        provider_name=payload.provider_name.strip(),
        api_base_url=None,
        api_key=payload.api_key.strip() if payload.api_key else None,
        api_secret=payload.api_secret.strip() if payload.api_secret else None,
        warehouse_region=serialized_regions,
        polling_interval_minutes=payload.polling_interval_minutes,
        status=payload.status,
        remark=payload.remark,
        created_by=operator_id,
        updated_by=operator_id,
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


def update_transit_warehouse_config(
    db: Session,
    *,
    config_id: int,
    payload: TransitWarehouseConfigPayload,
    operator_id: int | None,
) -> SystemApiConfig | None:
    item = db.query(SystemApiConfig).filter(SystemApiConfig.id == config_id, SystemApiConfig.config_type == TRANSIT_WAREHOUSE_CONFIG_TYPE).first()
    if item is None:
        return None

    normalized_regions = _normalize_region_values(payload.warehouse_regions, payload.warehouse_region)
    serialized_regions = _serialize_region_values(normalized_regions)

    item.provider_code = payload.provider_code.strip()
    item.provider_name = payload.provider_name.strip()
    item.api_base_url = None
    item.api_key = payload.api_key.strip() if payload.api_key else None
    item.api_secret = payload.api_secret.strip() if payload.api_secret else None
    item.warehouse_region = serialized_regions
    item.polling_interval_minutes = payload.polling_interval_minutes
    item.status = payload.status
    item.remark = payload.remark
    item.updated_by = operator_id
    db.commit()
    db.refresh(item)
    return item


def delete_transit_warehouse_config(db: Session, config_id: int) -> bool:
    return _delete_system_api_config(db, config_id=config_id, config_type=TRANSIT_WAREHOUSE_CONFIG_TYPE)


def list_transit_sync_logs(
    db: Session,
    *,
    page: int = 1,
    page_size: int = 20,
    keyword: str | None = None,
    order_id: int | None = None,
) -> tuple[list[dict], int]:
    query = db.query(TransitSyncLog)
    if order_id is not None:
        query = query.filter(TransitSyncLog.order_id == order_id)
    normalized_keyword = _normalize_text(keyword)
    if normalized_keyword:
        like_keyword = f"%{normalized_keyword}%"
        query = query.filter(
            or_(
                TransitSyncLog.order_no.like(like_keyword),
                TransitSyncLog.provider_name.like(like_keyword),
                TransitSyncLog.warehouse_region.like(like_keyword),
                TransitSyncLog.tracking_no.like(like_keyword),
                TransitSyncLog.erp_shipping_no.like(like_keyword),
                TransitSyncLog.message.like(like_keyword),
            )
        )
    total = query.count()
    items = (
        query.order_by(TransitSyncLog.started_at.desc(), TransitSyncLog.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return (
        [
            {
                "id": item.id,
                "config_id": item.config_id,
                "order_id": item.order_id,
                "order_no": item.order_no,
                "provider_name": item.provider_name,
                "warehouse_region": item.warehouse_region,
                "tracking_no": item.tracking_no,
                "erp_shipping_no": item.erp_shipping_no,
                "trigger_type": item.trigger_type,
                "sync_status": item.sync_status,
                "message": _normalize_transit_log_message(item.message, item.sync_status),
                "operator_name": item.operator_name,
                "started_at": _format_dt(item.started_at),
                "finished_at": _format_dt(item.finished_at),
            }
            for item in items
        ],
        total,
    )
