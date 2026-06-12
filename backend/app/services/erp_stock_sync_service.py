import asyncio
import base64
import json
import re
import tempfile
import time
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path

import requests
from playwright.async_api import async_playwright
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.models.config_option import ConfigOption
from app.models.erp_stock_sync_config import ErpStockSyncConfig
from app.models.erp_stock_sync_detail import ErpStockSyncDetail
from app.models.erp_stock_sync_job import ErpStockSyncJob
from app.models.erp_stock_sync_mapping import ErpStockSyncMapping
from app.models.inventory_stock import InventoryStock
from app.models.inventory_transaction import InventoryTransaction
from app.models.system_api_config import SystemApiConfig
from app.schemas.system_settings import (
    ErpStockSyncConfigItem,
    ErpStockSyncConfigPayload,
    ErpStockSyncDetailItem,
    ErpStockSyncJobItem,
    ErpStockSyncMappingItem,
    ErpStockSyncMappingPayload,
)
from app.services.system_settings_service import get_active_captcha_platform_config


ERP_STOCK_SYNC_CONFIG_TYPE = "erp_stock_sync"
TOPWMS_PROVIDER_CODE = "topwms"
TOPWMS_PROVIDER_NAME = "TopWMS"
ANTCOOR_PROVIDER_CODE = "antcoor"
ANTCOOR_PROVIDER_NAME = "羚羊ERP"
BORURIO_PROVIDER_CODE = "borurio"
BORURIO_PROVIDER_NAME = "Borurio OMS"
BIGSELLER_PROVIDER_CODE = "bigseller"
BIGSELLER_PROVIDER_NAME = "BigSeller"
QIANYI_PROVIDER_CODE = "qianyierp"
QIANYI_PROVIDER_NAME = "千易ERP"
BINGTOP_CAPTCHA_API_URL = "http://www.bingtop.com/ocr/upload/"
BINGTOP_CAPTCHA_POINTS_URL = "http://www.bingtop.com/ocr/check_points/"
ANTCOOR_MAX_CAPTCHA_RETRY = 5

JOB_STATUS_RUNNING = "RUNNING"
JOB_STATUS_SUCCESS = "SUCCESS"
JOB_STATUS_PARTIAL_FAILED = "PARTIAL_FAILED"
JOB_STATUS_FAILED = "FAILED"


@dataclass
class ExternalInventoryRecord:
    sku: str
    warehouse_name: str
    available_qty: int | None
    product_name: str | None = None
    reserved_qty: int | None = None
    pending_putaway_qty: int | None = None
    in_transit_qty: int | None = None
    defective_qty: int | None = None
    pending_confirm_qty: int | None = None
    pending_submit_qty: int | None = None


def _normalize_text(value) -> str:
    return str(value or "").strip()


def _normalize_label(value: str | None) -> str:
    normalized = _normalize_text(value)
    normalized = normalized.replace("：", ":")
    normalized = normalized.replace(" ", "")
    normalized = normalized.replace("\n", "")
    normalized = normalized.replace("\r", "")
    normalized = normalized.rstrip(":")
    return normalized.lower()


def _format_dt(value: datetime | None) -> str | None:
    if value is None:
        return None
    return value.strftime("%Y-%m-%d %H:%M:%S")


def _to_config_item(system_config: SystemApiConfig, detail_config: ErpStockSyncConfig) -> ErpStockSyncConfigItem:
    return ErpStockSyncConfigItem(
        id=system_config.id,
        config_type=system_config.config_type,
        provider_code=system_config.provider_code,
        provider_name=system_config.provider_name,
        polling_interval_minutes=system_config.polling_interval_minutes,
        status=system_config.status,
        remark=system_config.remark,
        login_url=detail_config.login_url,
        stock_url=detail_config.stock_url,
        account=detail_config.account,
        password=detail_config.password,
        captcha_account=detail_config.captcha_account,
        captcha_password=detail_config.captcha_password,
    )


def _to_mapping_item(item: ErpStockSyncMapping) -> ErpStockSyncMappingItem:
    return ErpStockSyncMappingItem(
        id=item.id,
        config_id=item.config_id,
        external_warehouse_name=item.external_warehouse_name,
        internal_warehouse_region=item.internal_warehouse_region,
        status=item.status,
        remark=item.remark,
        created_at=_format_dt(item.created_at),
        updated_at=_format_dt(item.updated_at),
    )


def _to_job_item(job: ErpStockSyncJob, provider_name: str) -> ErpStockSyncJobItem:
    return ErpStockSyncJobItem(
        id=job.id,
        config_id=job.config_id,
        provider_name=provider_name,
        trigger_type=job.trigger_type,
        status=job.status,
        started_at=_format_dt(job.started_at),
        finished_at=_format_dt(job.finished_at),
        total_rows=job.total_rows,
        matched_rows=job.matched_rows,
        updated_rows=job.updated_rows,
        failed_rows=job.failed_rows,
        error_message=job.error_message,
        operator_id=job.operator_id,
        operator_name=job.operator_name,
    )


def _to_detail_item(item: ErpStockSyncDetail) -> ErpStockSyncDetailItem:
    return ErpStockSyncDetailItem(
        id=item.id,
        job_id=item.job_id,
        external_warehouse_name=item.external_warehouse_name,
        external_sku=item.external_sku,
        available_qty=item.available_qty,
        internal_warehouse_region=item.internal_warehouse_region,
        before_qty=item.before_qty,
        after_qty=item.after_qty,
        result_status=item.result_status,
        failure_reason=item.failure_reason,
        raw_payload=item.raw_payload,
        created_at=_format_dt(item.created_at),
    )


def _get_system_erp_config_row(db: Session, config_id: int) -> SystemApiConfig | None:
    return (
        db.query(SystemApiConfig)
        .filter(
            SystemApiConfig.id == config_id,
            SystemApiConfig.config_type == ERP_STOCK_SYNC_CONFIG_TYPE,
        )
        .first()
    )


def list_erp_stock_sync_configs(
    db: Session,
    *,
    page: int = 1,
    page_size: int = 50,
    keyword: str | None = None,
) -> tuple[list[ErpStockSyncConfigItem], int]:
    query = (
        db.query(SystemApiConfig, ErpStockSyncConfig)
        .join(ErpStockSyncConfig, ErpStockSyncConfig.config_id == SystemApiConfig.id)
        .filter(SystemApiConfig.config_type == ERP_STOCK_SYNC_CONFIG_TYPE)
    )
    normalized_keyword = _normalize_text(keyword)
    if normalized_keyword:
        like_keyword = f"%{normalized_keyword}%"
        query = query.filter(
            or_(
                SystemApiConfig.provider_name.like(like_keyword),
                SystemApiConfig.provider_code.like(like_keyword),
                ErpStockSyncConfig.account.like(like_keyword),
                ErpStockSyncConfig.captcha_account.like(like_keyword),
                ErpStockSyncConfig.login_url.like(like_keyword),
                ErpStockSyncConfig.stock_url.like(like_keyword),
                SystemApiConfig.remark.like(like_keyword),
            )
        )
    total = query.count()
    rows = (
        query.order_by(SystemApiConfig.status.desc(), SystemApiConfig.id.asc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return [_to_config_item(system_config, detail_config) for system_config, detail_config in rows], total


def list_enabled_erp_stock_sync_configs(db: Session) -> list[ErpStockSyncConfigItem]:
    rows = (
        db.query(SystemApiConfig, ErpStockSyncConfig)
        .join(ErpStockSyncConfig, ErpStockSyncConfig.config_id == SystemApiConfig.id)
        .filter(
            SystemApiConfig.config_type == ERP_STOCK_SYNC_CONFIG_TYPE,
            SystemApiConfig.status == 1,
        )
        .order_by(SystemApiConfig.id.asc())
        .all()
    )
    return [_to_config_item(system_config, detail_config) for system_config, detail_config in rows]


def get_erp_stock_sync_config(db: Session, config_id: int) -> ErpStockSyncConfigItem | None:
    row = (
        db.query(SystemApiConfig, ErpStockSyncConfig)
        .join(ErpStockSyncConfig, ErpStockSyncConfig.config_id == SystemApiConfig.id)
        .filter(
            SystemApiConfig.id == config_id,
            SystemApiConfig.config_type == ERP_STOCK_SYNC_CONFIG_TYPE,
        )
        .first()
    )
    if row is None:
        return None
    return _to_config_item(row[0], row[1])


def create_erp_stock_sync_config(
    db: Session,
    *,
    payload: ErpStockSyncConfigPayload,
    operator_id: int | None,
) -> ErpStockSyncConfigItem:
    provider_code = _normalize_text(payload.provider_code)
    account = _normalize_text(payload.account)
    existing = (
        db.query(SystemApiConfig, ErpStockSyncConfig)
        .join(ErpStockSyncConfig, ErpStockSyncConfig.config_id == SystemApiConfig.id)
        .filter(
            SystemApiConfig.config_type == ERP_STOCK_SYNC_CONFIG_TYPE,
            SystemApiConfig.provider_code == provider_code,
            ErpStockSyncConfig.account == account,
        )
        .first()
    )
    if existing is not None:
        raise ValueError("ERP_STOCK_SYNC_CONFIG_EXISTS")

    system_config = SystemApiConfig(
        config_type=ERP_STOCK_SYNC_CONFIG_TYPE,
        provider_code=provider_code,
        provider_name=_normalize_text(payload.provider_name),
        api_base_url=None,
        api_key=None,
        api_secret=None,
        polling_interval_minutes=payload.polling_interval_minutes,
        status=payload.status,
        remark=_normalize_text(payload.remark) or None,
        created_by=operator_id,
        updated_by=operator_id,
    )
    db.add(system_config)
    db.flush()

    detail_config = ErpStockSyncConfig(
        config_id=system_config.id,
        login_url=_normalize_text(payload.login_url),
        stock_url=_normalize_text(payload.stock_url),
        account=account,
        password=_normalize_text(payload.password),
        captcha_account=_normalize_text(payload.captcha_account) or None,
        captcha_password=_normalize_text(payload.captcha_password) or None,
    )
    db.add(detail_config)
    db.commit()
    db.refresh(system_config)
    db.refresh(detail_config)
    return _to_config_item(system_config, detail_config)


def update_erp_stock_sync_config(
    db: Session,
    *,
    config_id: int,
    payload: ErpStockSyncConfigPayload,
    operator_id: int | None,
) -> ErpStockSyncConfigItem | None:
    row = (
        db.query(SystemApiConfig, ErpStockSyncConfig)
        .join(ErpStockSyncConfig, ErpStockSyncConfig.config_id == SystemApiConfig.id)
        .filter(
            SystemApiConfig.id == config_id,
            SystemApiConfig.config_type == ERP_STOCK_SYNC_CONFIG_TYPE,
        )
        .first()
    )
    if row is None:
        return None

    system_config, detail_config = row
    provider_code = _normalize_text(payload.provider_code)
    account = _normalize_text(payload.account)
    duplicate = (
        db.query(SystemApiConfig, ErpStockSyncConfig)
        .join(ErpStockSyncConfig, ErpStockSyncConfig.config_id == SystemApiConfig.id)
        .filter(
            SystemApiConfig.config_type == ERP_STOCK_SYNC_CONFIG_TYPE,
            SystemApiConfig.provider_code == provider_code,
            ErpStockSyncConfig.account == account,
            SystemApiConfig.id != config_id,
        )
        .first()
    )
    if duplicate is not None:
        raise ValueError("ERP_STOCK_SYNC_CONFIG_EXISTS")

    system_config.provider_code = provider_code
    system_config.provider_name = _normalize_text(payload.provider_name)
    system_config.polling_interval_minutes = payload.polling_interval_minutes
    system_config.status = payload.status
    system_config.remark = _normalize_text(payload.remark) or None
    system_config.updated_by = operator_id

    detail_config.login_url = _normalize_text(payload.login_url)
    detail_config.stock_url = _normalize_text(payload.stock_url)
    detail_config.account = account
    detail_config.password = _normalize_text(payload.password)
    detail_config.captcha_account = _normalize_text(payload.captcha_account) or None
    detail_config.captcha_password = _normalize_text(payload.captcha_password) or None
    db.commit()
    db.refresh(system_config)
    db.refresh(detail_config)
    return _to_config_item(system_config, detail_config)


def delete_erp_stock_sync_config(db: Session, config_id: int) -> bool:
    system_config = _get_system_erp_config_row(db, config_id)
    if system_config is None:
        return False

    job_ids = [item[0] for item in db.query(ErpStockSyncJob.id).filter(ErpStockSyncJob.config_id == config_id).all()]
    if job_ids:
        db.query(ErpStockSyncDetail).filter(ErpStockSyncDetail.job_id.in_(job_ids)).delete(synchronize_session=False)
    db.query(ErpStockSyncJob).filter(ErpStockSyncJob.config_id == config_id).delete(synchronize_session=False)
    db.query(ErpStockSyncMapping).filter(ErpStockSyncMapping.config_id == config_id).delete(synchronize_session=False)
    db.query(ErpStockSyncConfig).filter(ErpStockSyncConfig.config_id == config_id).delete(synchronize_session=False)
    db.delete(system_config)
    db.commit()
    return True


def list_erp_stock_sync_mappings(db: Session, config_id: int) -> tuple[list[ErpStockSyncMappingItem], int]:
    if _get_system_erp_config_row(db, config_id) is None:
        return [], 0
    items = (
        db.query(ErpStockSyncMapping)
        .filter(ErpStockSyncMapping.config_id == config_id)
        .order_by(ErpStockSyncMapping.status.desc(), ErpStockSyncMapping.id.asc())
        .all()
    )
    return [_to_mapping_item(item) for item in items], len(items)


def create_erp_stock_sync_mapping(
    db: Session,
    *,
    config_id: int,
    payload: ErpStockSyncMappingPayload,
) -> ErpStockSyncMappingItem:
    if _get_system_erp_config_row(db, config_id) is None:
        raise ValueError("ERP_STOCK_SYNC_CONFIG_NOT_FOUND")

    external_warehouse_name = _normalize_text(payload.external_warehouse_name)
    existing = (
        db.query(ErpStockSyncMapping)
        .filter(
            ErpStockSyncMapping.config_id == config_id,
            ErpStockSyncMapping.external_warehouse_name == external_warehouse_name,
        )
        .first()
    )
    if existing is not None:
        raise ValueError("ERP_STOCK_SYNC_MAPPING_EXISTS")

    item = ErpStockSyncMapping(
        config_id=config_id,
        external_warehouse_name=external_warehouse_name,
        internal_warehouse_region=_normalize_text(payload.internal_warehouse_region),
        status=payload.status,
        remark=_normalize_text(payload.remark) or None,
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return _to_mapping_item(item)


def update_erp_stock_sync_mapping(
    db: Session,
    *,
    config_id: int,
    mapping_id: int,
    payload: ErpStockSyncMappingPayload,
) -> ErpStockSyncMappingItem | None:
    if _get_system_erp_config_row(db, config_id) is None:
        raise ValueError("ERP_STOCK_SYNC_CONFIG_NOT_FOUND")

    item = (
        db.query(ErpStockSyncMapping)
        .filter(
            ErpStockSyncMapping.id == mapping_id,
            ErpStockSyncMapping.config_id == config_id,
        )
        .first()
    )
    if item is None:
        return None

    external_warehouse_name = _normalize_text(payload.external_warehouse_name)
    duplicate = (
        db.query(ErpStockSyncMapping)
        .filter(
            ErpStockSyncMapping.config_id == config_id,
            ErpStockSyncMapping.external_warehouse_name == external_warehouse_name,
            ErpStockSyncMapping.id != mapping_id,
        )
        .first()
    )
    if duplicate is not None:
        raise ValueError("ERP_STOCK_SYNC_MAPPING_EXISTS")

    item.external_warehouse_name = external_warehouse_name
    item.internal_warehouse_region = _normalize_text(payload.internal_warehouse_region)
    item.status = payload.status
    item.remark = _normalize_text(payload.remark) or None
    db.commit()
    db.refresh(item)
    return _to_mapping_item(item)


def delete_erp_stock_sync_mapping(db: Session, config_id: int, mapping_id: int) -> bool:
    if _get_system_erp_config_row(db, config_id) is None:
        return False
    item = (
        db.query(ErpStockSyncMapping)
        .filter(
            ErpStockSyncMapping.id == mapping_id,
            ErpStockSyncMapping.config_id == config_id,
        )
        .first()
    )
    if item is None:
        return False
    db.delete(item)
    db.commit()
    return True


def list_erp_stock_sync_jobs(
    db: Session,
    *,
    page: int = 1,
    page_size: int = 50,
    config_id: int | None = None,
) -> tuple[list[ErpStockSyncJobItem], int]:
    query = (
        db.query(ErpStockSyncJob, SystemApiConfig.provider_name)
        .join(SystemApiConfig, SystemApiConfig.id == ErpStockSyncJob.config_id)
        .filter(SystemApiConfig.config_type == ERP_STOCK_SYNC_CONFIG_TYPE)
    )
    if config_id:
        query = query.filter(ErpStockSyncJob.config_id == config_id)

    total = query.count()
    rows = (
        query.order_by(ErpStockSyncJob.started_at.desc(), ErpStockSyncJob.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return [_to_job_item(job, provider_name) for job, provider_name in rows], total


def list_erp_stock_sync_job_details(db: Session, job_id: int) -> list[ErpStockSyncDetailItem]:
    items = (
        db.query(ErpStockSyncDetail)
        .filter(ErpStockSyncDetail.job_id == job_id)
        .order_by(ErpStockSyncDetail.id.asc())
        .all()
    )
    return [_to_detail_item(item) for item in items]


def _create_job(
    db: Session,
    *,
    config_id: int,
    trigger_type: str,
    operator_id: int | None,
    operator_name: str | None,
) -> ErpStockSyncJob:
    job = ErpStockSyncJob(
        config_id=config_id,
        trigger_type=trigger_type,
        status=JOB_STATUS_RUNNING,
        operator_id=operator_id,
        operator_name=operator_name,
    )
    db.add(job)
    db.commit()
    db.refresh(job)
    return job


def _finalize_job(
    db: Session,
    *,
    job: ErpStockSyncJob,
    status: str,
    total_rows: int,
    matched_rows: int,
    updated_rows: int,
    failed_rows: int,
    error_message: str | None = None,
):
    job.status = status
    job.finished_at = datetime.now()
    job.total_rows = total_rows
    job.matched_rows = matched_rows
    job.updated_rows = updated_rows
    job.failed_rows = failed_rows
    job.error_message = error_message
    db.commit()
    db.refresh(job)


def _add_job_detail(
    db: Session,
    *,
    job_id: int,
    record: ExternalInventoryRecord,
    result_status: str,
    failure_reason: str | None = None,
    internal_warehouse_region: str | None = None,
    before_qty: int | None = None,
    after_qty: int | None = None,
):
    db.add(
        ErpStockSyncDetail(
            job_id=job_id,
            external_warehouse_name=record.warehouse_name,
            external_sku=record.sku,
            available_qty=record.available_qty,
            internal_warehouse_region=internal_warehouse_region,
            before_qty=before_qty,
            after_qty=after_qty,
            result_status=result_status,
            failure_reason=failure_reason,
            raw_payload=json.dumps(asdict(record), ensure_ascii=False),
        )
    )


def _add_inventory_txn(
    db: Session,
    *,
    stock: InventoryStock,
    change_qty: int,
    before_qty: int,
    after_qty: int,
    operator_id: int | None,
    operator_name: str | None,
    provider_name: str,
):
    db.add(
        InventoryTransaction(
            stock_id=stock.id,
            country=stock.country,
            warehouse_region=stock.warehouse_region,
            product_code=stock.product_code,
            color=stock.color,
            change_type="ADJUST",
            change_qty=change_qty,
            before_qty=before_qty,
            after_qty=after_qty,
            biz_remark=f"ERP库存同步: {provider_name} / {stock.warehouse_region}",
            operator_id=operator_id,
            operator_name=operator_name,
        )
    )


def _get_country_by_warehouse_region(db: Session, warehouse_region: str) -> str | None:
    option = (
        db.query(ConfigOption)
        .filter(
            ConfigOption.config_type == "warehouse_region",
            ConfigOption.config_value == warehouse_region,
            ConfigOption.status == 1,
        )
        .first()
    )
    if option is None:
        return None
    return _normalize_text(option.country_value) or None


def _resolve_mapping_for_record(
    record: ExternalInventoryRecord,
    enabled_mappings: list[ErpStockSyncMappingItem],
) -> tuple[list[ErpStockSyncMappingItem], str | None]:
    if not enabled_mappings:
        return [], "未配置启用中的仓区映射"

    warehouse_name = _normalize_text(record.warehouse_name)
    if not warehouse_name:
        if len(enabled_mappings) == 1:
            return enabled_mappings, None
        return [], "外部系统未返回仓区名称，且当前启用了多条仓区映射"

    matched_mappings = [
        item
        for item in enabled_mappings
        if _normalize_text(item.external_warehouse_name) == warehouse_name
    ]
    if not matched_mappings:
        return [], f"未找到与 TopWMS 仓区[{warehouse_name}]匹配的仓区映射"

    return matched_mappings, None


def _find_unique_inventory_stock(
    db: Session,
    *,
    sku: str,
    warehouse_region: str,
) -> list[InventoryStock]:
    rows = (
        db.query(InventoryStock)
        .filter(
            InventoryStock.product_code == sku,
            InventoryStock.warehouse_region == warehouse_region,
        )
        .order_by(InventoryStock.id.asc())
        .all()
    )
    return rows


def execute_erp_stock_sync(
    db: Session,
    *,
    config_id: int,
    trigger_type: str,
    operator_id: int | None = None,
    operator_name: str | None = None,
) -> ErpStockSyncJobItem:
    config = get_erp_stock_sync_config(db, config_id)
    if config is None:
        raise ValueError("ERP_STOCK_SYNC_CONFIG_NOT_FOUND")
    captcha_account, captcha_password = _resolve_captcha_credentials(db)
    if captcha_account:
        config.captcha_account = captcha_account
    if captcha_password:
        config.captcha_password = captcha_password

    job = _create_job(
        db,
        config_id=config_id,
        trigger_type=trigger_type,
        operator_id=operator_id,
        operator_name=operator_name,
    )

    try:
        records = asyncio.run(fetch_erp_inventory_records(config))
        mappings, _ = list_erp_stock_sync_mappings(db, config_id)
        enabled_mappings = [item for item in mappings if item.status == 1]

        total_rows = len(records)
        matched_rows = 0
        updated_rows = 0
        failed_rows = 0

        for record in records:
            if not record.sku:
                failed_rows += 1
                _add_job_detail(
                    db,
                    job_id=job.id,
                    record=record,
                    result_status="FAILED",
                    failure_reason="缺少商品SKU",
                )
                continue

            if record.available_qty is None:
                failed_rows += 1
                _add_job_detail(
                    db,
                    job_id=job.id,
                    record=record,
                    result_status="FAILED",
                    failure_reason="可用库存为空或格式非法",
                )
                continue

            matched_mapping_count = 0
            updated_for_record = 0
            candidate_mappings, mapping_error = _resolve_mapping_for_record(record, enabled_mappings)
            if not candidate_mappings:
                if mapping_error and "匹配的仓区映射" in mapping_error:
                    continue
                failed_rows += 1
                _add_job_detail(
                    db,
                    job_id=job.id,
                    record=record,
                    result_status="FAILED",
                    failure_reason=mapping_error or "未找到仓区映射",
                )
                continue

            for mapping in candidate_mappings:
                stocks = _find_unique_inventory_stock(
                    db,
                    sku=record.sku,
                    warehouse_region=mapping.internal_warehouse_region,
                )
                if not stocks:
                    _add_job_detail(
                        db,
                        job_id=job.id,
                        record=record,
                        result_status="FAILED",
                        failure_reason="库存管理中不存在该 SKU + ERP仓库地区 的记录",
                        internal_warehouse_region=mapping.internal_warehouse_region,
                    )
                    continue

                if len(stocks) > 1:
                    _add_job_detail(
                        db,
                        job_id=job.id,
                        record=record,
                        result_status="FAILED",
                        failure_reason="库存管理中存在多条相同 SKU + ERP仓库地区 的记录，无法唯一匹配",
                        internal_warehouse_region=mapping.internal_warehouse_region,
                    )
                    continue

                matched_mapping_count += len(stocks)
                for stock in stocks:
                    before_qty = int(stock.current_qty or 0)
                    after_qty = int(record.available_qty or 0)
                    before_in_transit_qty = int(getattr(stock, "in_transit_qty", 0) or 0)
                    after_in_transit_qty = int(record.in_transit_qty or 0)
                    stock.in_transit_qty = after_in_transit_qty
                    if before_qty != after_qty:
                        stock.current_qty = after_qty
                        _add_inventory_txn(
                            db,
                            stock=stock,
                            change_qty=after_qty - before_qty,
                            before_qty=before_qty,
                            after_qty=after_qty,
                            operator_id=operator_id,
                            operator_name=operator_name,
                            provider_name=config.provider_name,
                        )
                        updated_rows += 1
                        updated_for_record += 1
                    elif before_in_transit_qty != after_in_transit_qty:
                        updated_rows += 1
                        updated_for_record += 1

                    _add_job_detail(
                        db,
                        job_id=job.id,
                        record=record,
                        result_status="SUCCESS",
                        internal_warehouse_region=mapping.internal_warehouse_region,
                        before_qty=before_qty,
                        after_qty=after_qty,
                    )

            if matched_mapping_count == 0:
                failed_rows += 1
            else:
                matched_rows += matched_mapping_count

        db.commit()
        if failed_rows == 0:
            final_status = JOB_STATUS_SUCCESS
            error_message = None
        elif matched_rows == 0 and updated_rows == 0:
            final_status = JOB_STATUS_FAILED
            error_message = "同步失败，未成功处理任何库存记录"
        else:
            final_status = JOB_STATUS_PARTIAL_FAILED
            error_message = f"同步部分失败，共失败 {failed_rows} 条"

        _finalize_job(
            db,
            job=job,
            status=final_status,
            total_rows=total_rows,
            matched_rows=matched_rows,
            updated_rows=updated_rows,
            failed_rows=failed_rows,
            error_message=error_message,
        )
    except Exception as exc:  # noqa: BLE001
        db.rollback()
        _finalize_job(
            db,
            job=job,
            status=JOB_STATUS_FAILED,
            total_rows=0,
            matched_rows=0,
            updated_rows=0,
            failed_rows=0,
            error_message=str(exc),
        )

    refreshed_job = db.query(ErpStockSyncJob).filter(ErpStockSyncJob.id == job.id).first()
    return _to_job_item(refreshed_job, config.provider_name)


async def fetch_erp_inventory_records(config: ErpStockSyncConfigItem) -> list[ExternalInventoryRecord]:
    if config.provider_code == TOPWMS_PROVIDER_CODE:
        adapter = TopWmsStockAdapter(config=config)
    elif config.provider_code == ANTCOOR_PROVIDER_CODE:
        adapter = AntCoorStockAdapter(config=config)
    elif config.provider_code == BORURIO_PROVIDER_CODE:
        adapter = BorurioStockAdapter(config=config)
    elif config.provider_code == BIGSELLER_PROVIDER_CODE:
        adapter = BigSellerStockAdapter(config=config)
    elif config.provider_code == QIANYI_PROVIDER_CODE:
        adapter = QianyiErpStockAdapter(config=config)
    else:
        raise ValueError(f"暂不支持的ERP类型: {config.provider_code}")
    return await adapter.fetch_inventory()


def _resolve_captcha_credentials(db: Session) -> tuple[str | None, str | None]:
    config = get_active_captcha_platform_config(db)
    if config is None:
        return None, None
    return _normalize_text(config.api_key) or None, _normalize_text(config.api_secret) or None


class AntCoorStockAdapter:
    def __init__(self, *, config: ErpStockSyncConfigItem):
        self.config = config

    async def fetch_inventory(self) -> list[ExternalInventoryRecord]:
        async with async_playwright() as playwright:
            browser = await playwright.chromium.launch(
                headless=True,
                args=["--disable-blink-features=AutomationControlled", "--no-sandbox"],
            )
            context = await browser.new_context(
                viewport={"width": 1440, "height": 900},
                user_agent=(
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/124.0.0.0 Safari/537.36"
                ),
            )
            page = await context.new_page()
            try:
                await self._open_inventory(page)
                return await self._read_rows(page)
            finally:
                await context.close()
                await browser.close()

    async def _open_inventory(self, page):
        await page.goto(self.config.stock_url, wait_until="domcontentloaded")
        await page.wait_for_timeout(2000)
        if await self._needs_login(page):
            await self._login(page)
            await page.goto(self.config.stock_url, wait_until="domcontentloaded")
            await page.wait_for_timeout(2000)
        await page.wait_for_selector("table, .el-table, [class*='table']", timeout=15000)
        for selector in ('button:has-text("查询")', 'button:has-text("搜索")'):
            button = page.locator(selector).first
            if await button.count() > 0:
                await button.click()
                await page.wait_for_timeout(1500)
                break

    async def _needs_login(self, page) -> bool:
        if "login" in page.url.lower():
            return True
        login_inputs = page.locator("input.login-input, input[type='password']")
        if await login_inputs.count() > 0:
            try:
                await login_inputs.first.wait_for(state="visible", timeout=1200)
                return True
            except Exception:  # noqa: BLE001
                return False
        return False

    async def _login(self, page):
        await page.goto(self.config.login_url, wait_until="domcontentloaded")
        await page.wait_for_selector("input.login-input, input[type='password']", timeout=15000)
        captcha_input = page.locator('input.login-input.code, input[placeholder*="验证码"]').first
        has_captcha = await captcha_input.count() > 0
        if not has_captcha:
            await self._submit_login(page, captcha_code=None)
            return

        captcha_account = _normalize_text(self.config.captcha_account)
        captcha_password = _normalize_text(self.config.captcha_password)
        if not captcha_account or not captcha_password:
            raise RuntimeError("羚羊ERP 需要填写冰拓打码平台账号和密码")

        for attempt in range(1, ANTCOOR_MAX_CAPTCHA_RETRY + 1):
            captcha_path = await self._capture_captcha(page, attempt)
            captcha_code = self._recognize_captcha(captcha_path, captcha_account, captcha_password)
            if not captcha_code:
                await self._refresh_captcha(page)
                continue
            result = await self._submit_login(page, captcha_code=captcha_code)
            if result == "success":
                return
            if result == "captcha":
                await self._refresh_captcha(page)
                await page.wait_for_timeout(1000)
                continue
            raise RuntimeError("羚羊ERP 登录失败，请检查账号密码")

        points = self._check_captcha_points(captcha_account, captcha_password)
        if points == 0:
            raise RuntimeError("冰拓打码平台点数已用尽，请充值后重试")
        if points is not None and points > 0:
            raise RuntimeError(f"验证码连续识别失败，冰拓剩余点数: {points}")
        raise RuntimeError("验证码连续识别失败，请检查冰拓打码账号、密码或验证码类型")

    async def _submit_login(self, page, *, captcha_code: str | None) -> str:
        account_input = page.locator('input.login-input:not([type="password"]):not(.code), input[placeholder*="账号"], input[type="text"]').first
        password_input = page.locator('input[type="password"].login-input, input[type="password"]').first
        await account_input.fill(self.config.account)
        await password_input.fill(self.config.password)
        if captcha_code is not None:
            captcha_input = page.locator('input.login-input.code, input[placeholder*="验证码"]').first
            await captcha_input.fill(captcha_code)

        login_button = page.locator('button:has-text("登录"), input[type="submit"]').first
        await login_button.click()
        try:
            await page.wait_for_url(lambda url: "login" not in url.lower(), timeout=8000)
            return "success"
        except Exception:  # noqa: BLE001
            pass

        await page.wait_for_timeout(1500)
        if "login" not in page.url.lower():
            return "success"

        error_message = await self._get_login_error(page)
        lowered = error_message.lower()
        if any(token in lowered for token in ("验证码", "captcha", "图形码", "code", "错误")):
            return "captcha"
        return "failed"

    async def _capture_captcha(self, page, attempt: int) -> str:
        debug_dir = Path(tempfile.gettempdir()) / "erp_stock_sync_debug"
        debug_dir.mkdir(parents=True, exist_ok=True)
        captcha_path = debug_dir / f"antcoor_captcha_{datetime.now().strftime('%Y%m%d_%H%M%S_%f')}_{attempt}.png"
        selectors = [
            "img.code-img",
            "img.captcha",
            "img[src*='captcha']",
            "img[src*='verify']",
            "img[src*='code']",
            ".code-box img",
            ".captcha-box img",
            ".login-code img",
            'img[class*="code"]',
        ]
        for selector in selectors:
            locator = page.locator(selector).first
            if await locator.count() == 0:
                continue
            try:
                await locator.wait_for(state="visible", timeout=1500)
                await locator.screenshot(path=str(captcha_path))
                return str(captcha_path)
            except Exception:  # noqa: BLE001
                continue
        raise RuntimeError("未找到羚羊ERP验证码图片")

    async def _refresh_captcha(self, page):
        selectors = [
            "img.code-img",
            "img.captcha",
            "img[src*='captcha']",
            "img[src*='verify']",
            "img[src*='code']",
            ".code-box img",
            ".captcha-box img",
            ".login-code img",
            'img[class*="code"]',
        ]
        for selector in selectors:
            locator = page.locator(selector).first
            if await locator.count() == 0:
                continue
            try:
                await locator.click()
                await page.wait_for_timeout(800)
                return
            except Exception:  # noqa: BLE001
                continue

    def _recognize_captcha(self, img_path: str, account: str, password: str, captcha_type: int = 1001) -> str:
        with open(img_path, "rb") as file_handle:
            captcha_data = base64.b64encode(file_handle.read())
        response = requests.post(
            BINGTOP_CAPTCHA_API_URL,
            data={
                "username": account,
                "password": password,
                "captchaData": captcha_data,
                "captchaType": captcha_type,
            },
            timeout=60,
        )
        data = response.json()
        if data.get("code") == 0:
            return _normalize_text(data.get("data", {}).get("recognition"))
        return ""

    def _check_captcha_points(self, account: str, password: str) -> int | None:
        try:
            response = requests.post(
                BINGTOP_CAPTCHA_POINTS_URL,
                data={"username": account, "password": password},
                timeout=15,
            )
            data = response.json()
        except Exception:  # noqa: BLE001
            return None
        if data.get("code") != 0:
            return None
        try:
            return int(data.get("data", {}).get("points"))
        except Exception:  # noqa: BLE001
            return None

    async def _get_login_error(self, page) -> str:
        selectors = [
            ".el-message--error",
            "[class*='error']",
            ".tips",
            "[class*='tip']",
            ".alert",
            "[class*='alert']",
        ]
        for selector in selectors:
            locator = page.locator(selector).first
            if await locator.count() == 0:
                continue
            try:
                return _normalize_text(await locator.inner_text())
            except Exception:  # noqa: BLE001
                continue
        return ""

    async def _read_rows(self, page) -> list[ExternalInventoryRecord]:
        rows = await page.locator("tr.el-table__row, tr[class*='table__row'], tbody tr").all()
        result: list[ExternalInventoryRecord] = []
        for row in rows:
            record = await self._parse_row(row)
            if record is not None and record.sku:
                result.append(record)
        return result

    async def _parse_row(self, row) -> ExternalInventoryRecord | None:
        cells = await row.locator("td").all()
        if not cells:
            return None
        raw = [_normalize_text(await cell.inner_text()) for cell in cells]
        if not any(raw):
            return None

        sku_raw = raw[2] if len(raw) > 2 else ""
        sku_parts = [part.strip() for part in sku_raw.splitlines() if part.strip()]
        sku = sku_parts[0] if sku_parts else ""
        warehouse_name = raw[4] if len(raw) > 4 else ""
        available_qty = self._parse_int(raw[5] if len(raw) > 5 else "")
        in_transit_qty = self._parse_int(raw[8] if len(raw) > 8 else "")
        if not sku:
            return None
        return ExternalInventoryRecord(
            sku=sku,
            warehouse_name=warehouse_name,
            available_qty=available_qty,
            in_transit_qty=in_transit_qty,
        )

    def _parse_int(self, value: str | None) -> int | None:
        normalized = _normalize_text(value)
        if not normalized:
            return None
        match = re.search(r"-?\d+", normalized.replace(",", ""))
        if not match:
            return None
        return int(match.group(0))


class BorurioStockAdapter:
    def __init__(self, *, config: ErpStockSyncConfigItem):
        self.config = config

    async def fetch_inventory(self) -> list[ExternalInventoryRecord]:
        async with async_playwright() as playwright:
            browser = await playwright.chromium.launch(
                headless=True,
                args=["--disable-blink-features=AutomationControlled", "--no-sandbox"],
            )
            context = await browser.new_context(
                viewport={"width": 1440, "height": 900},
                user_agent=(
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/124.0.0.0 Safari/537.36"
                ),
            )
            page = await context.new_page()
            try:
                await self._open_inventory(page)
                return await self._read_rows(page)
            finally:
                await context.close()
                await browser.close()

    async def _open_inventory(self, page):
        await page.goto(self.config.stock_url, wait_until="domcontentloaded")
        await page.wait_for_timeout(2000)
        if await self._needs_login(page):
            success = await self._login(page, context=None)
            if not success:
                raise RuntimeError("Borurio OMS 登录失败，请检查账号密码")
            await page.goto(self.config.stock_url, wait_until="domcontentloaded")
            await page.wait_for_timeout(2000)

        in_stock_tab = page.locator("div.menu_item#menu_item_3").first
        if await in_stock_tab.count() > 0:
            await in_stock_tab.click()
            await page.wait_for_timeout(2000)

        await page.wait_for_selector("tr.vxe-body--row", timeout=15000)

    async def _needs_login(self, page) -> bool:
        if "login" in page.url.lower():
            return True
        login_form = page.locator(
            'input[type="text"], input[placeholder*="账号"], input[placeholder*="用户"], input[type="password"]'
        )
        if await login_form.count() > 0:
            try:
                await login_form.first.wait_for(state="visible", timeout=1200)
                return True
            except Exception:  # noqa: BLE001
                return False
        return False

    async def _login(self, page, context) -> bool:
        await page.goto(self.config.login_url, wait_until="domcontentloaded")
        await page.wait_for_timeout(2000)
        await page.wait_for_selector(
            'input[type="text"], input[placeholder*="账号"], input[placeholder*="用户"], input[type="password"]',
            timeout=15000,
        )

        account_selectors = [
            'input[placeholder*="账号"]',
            'input[placeholder*="用户名"]',
            'input[placeholder*="手机"]',
            'input[name="username"]',
            'input[type="text"]',
        ]
        filled = False
        for selector in account_selectors:
            locator = page.locator(selector).first
            if await locator.count() == 0:
                continue
            try:
                await locator.fill(self.config.account)
                filled = True
                break
            except Exception:  # noqa: BLE001
                continue
        if not filled:
            raise RuntimeError("未找到 Borurio OMS 登录账号输入框")

        password_input = page.locator('input[type="password"]').first
        await password_input.fill(self.config.password)

        login_button_selectors = [
            'button:has-text("登录")',
            'button[type="submit"]',
            'input[type="submit"]',
            ".login-btn",
        ]
        clicked = False
        for selector in login_button_selectors:
            locator = page.locator(selector).first
            if await locator.count() == 0:
                continue
            try:
                await locator.click()
                clicked = True
                break
            except Exception:  # noqa: BLE001
                continue
        if not clicked:
            raise RuntimeError("未找到 Borurio OMS 登录按钮")

        try:
            await page.wait_for_url(lambda url: "login" not in url.lower(), timeout=15000)
            return True
        except Exception:  # noqa: BLE001
            await page.wait_for_timeout(2000)
            return "login" not in page.url.lower()

    async def _read_rows(self, page) -> list[ExternalInventoryRecord]:
        rows = await page.locator("tr.vxe-body--row").all()
        result: list[ExternalInventoryRecord] = []
        for row in rows:
            record = await self._parse_row(row)
            if record is not None and record.sku:
                result.append(record)
        return result

    async def _parse_row(self, row) -> ExternalInventoryRecord | None:
        sku_locator = row.locator("td[colid='col_7'] .text_ov").first
        stock_locator = row.locator("td[colid='col_9'] .color-success").first
        transit_locator = row.locator("td[colid='col_9'] button span").first
        warehouse_locator = row.locator("td[colid='col_14'] p").nth(1)

        sku = _normalize_text(await sku_locator.inner_text()) if await sku_locator.count() > 0 else ""
        stock_text = _normalize_text(await stock_locator.inner_text()) if await stock_locator.count() > 0 else ""
        transit_text = _normalize_text(await transit_locator.inner_text()) if await transit_locator.count() > 0 else ""
        warehouse_name = _normalize_text(await warehouse_locator.inner_text()) if await warehouse_locator.count() > 0 else ""

        if not sku:
            return None

        available_qty = self._parse_int(stock_text.split("/")[0] if stock_text else stock_text)
        in_transit_qty = self._parse_int(transit_text.split("|")[-1] if transit_text else transit_text)
        return ExternalInventoryRecord(
            sku=sku,
            warehouse_name=warehouse_name,
            available_qty=available_qty,
            in_transit_qty=in_transit_qty,
        )

    def _parse_int(self, value: str | None) -> int | None:
        normalized = _normalize_text(value)
        if not normalized:
            return None
        match = re.search(r"-?\d+", normalized.replace(",", ""))
        if not match:
            return None
        return int(match.group(0))


class BigSellerStockAdapter:
    def __init__(self, *, config: ErpStockSyncConfigItem):
        self.config = config
        self._auth_state_path = Path(tempfile.gettempdir()) / "auth_bigseller.json"

    async def fetch_inventory(self) -> list[ExternalInventoryRecord]:
        async with async_playwright() as playwright:
            browser = await playwright.chromium.launch(
                headless=True,
                args=["--disable-blink-features=AutomationControlled", "--no-sandbox"],
            )
            context_kwargs = dict(
                viewport={"width": 1440, "height": 900},
                user_agent=(
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/124.0.0.0 Safari/537.36"
                ),
            )
            if self._auth_state_path.exists():
                context_kwargs["storage_state"] = str(self._auth_state_path)
            context = await browser.new_context(
                **context_kwargs,
            )
            page = await context.new_page()
            try:
                await self._open_inventory(page, context)
                return await self._read_inventory_v2(page)
            finally:
                await context.close()
                await browser.close()


    async def _open_inventory(self, page, context):
        await page.goto(self.config.stock_url, wait_until="domcontentloaded")
        await page.wait_for_timeout(2000)
        if await self._needs_login(page):
            await self._login(page, context)
            await page.goto(self.config.stock_url, wait_until="domcontentloaded")
            await page.wait_for_timeout(2000)

        await self._wait_for_loading(page)
        await self._dismiss_blocking_modal(page)
        await self._ensure_inventory_ready(page)
        try:
            await page.wait_for_selector("table, .ant-table, [class*='table']", timeout=15000)
        except Exception:  # noqa: BLE001
            pass

        await self._switch_to_single_sku_v2(page)

    async def _select_package_category_v2(self, page):
        category_btn = page.locator("a.bs-micro-dropdown-trigger.tree_box").first
        if await category_btn.count() == 0:
            return

        await self._ensure_inventory_ready(page)
        await category_btn.wait_for(state="visible", timeout=15000)
        await self._click_with_retry(page, category_btn, timeout=15000)
        await page.wait_for_timeout(800)

        await page.wait_for_selector(
            "a.bs-micro-dropdown-trigger.bs-micro-dropdown-open",
            state="attached",
            timeout=10000,
        )
        await page.wait_for_selector(".bs-micro-dropdown-menu", state="visible", timeout=10000)
        await page.wait_for_timeout(300)

        package_option = page.locator(
            '.bs-micro-dropdown-menu span.classify_name[title="\u5305\u5305"]'
        ).first
        if await package_option.count() == 0:
            package_option = page.locator('span.classify_name[title="\u5305\u5305"]').first
        if await package_option.count() == 0:
            return

        await self._ensure_inventory_ready(page)
        box = await package_option.bounding_box()
        if box and box["width"] > 0:
            center_x = box["x"] + box["width"] / 2
            center_y = box["y"] + box["height"] / 2
            await page.mouse.move(center_x, center_y)
            await page.wait_for_timeout(150)
            await page.mouse.click(center_x, center_y)
        else:
            await package_option.click(force=True, timeout=5000)
        await page.wait_for_timeout(1000)

        search_input = page.locator(
            'input.bs-micro-input[placeholder="\u6279\u91cf\u641c\u7d22\u7528\u9017\u53f7\u8fdb\u884c\u9694\u5f00"]'
        ).first
        if await search_input.count() == 0:
            return
        await search_input.wait_for(state="visible", timeout=10000)
        await self._click_with_retry(page, search_input, timeout=10000)
        await page.wait_for_timeout(300)

    async def _switch_to_single_sku_v2(self, page):
        await self._ensure_inventory_ready(page)
        await self._close_open_dropdowns(page)
        switched = await page.evaluate(
            """
            () => {
                function visible(el) {
                    const rect = el.getBoundingClientRect();
                    const style = window.getComputedStyle(el);
                    return rect.width > 0 && rect.height > 0 &&
                        style.display !== 'none' &&
                        style.visibility !== 'hidden';
                }

                const tabButtons = Array.from(
                    document.querySelectorAll('div[role="tab"].bs-micro-tabs-tab-btn, div[role="tab"]')
                ).filter(visible);

                const singleSkuTab = tabButtons.find((el) => {
                    const text = (el.innerText || el.textContent || '').replace(/\\s+/g, '');
                    return text.includes('单个SKU');
                });

                if (!singleSkuTab) {
                    return false;
                }

                if (singleSkuTab.getAttribute('aria-selected') === 'true') {
                    return true;
                }

                singleSkuTab.scrollIntoView({ block: 'center', inline: 'center' });
                singleSkuTab.click();
                return true;
            }
            """
        )
        if not switched:
            single_sku_btn = await self._find_first_visible_locator(
                page,
                [
                    'div[role="tab"].bs-micro-tabs-tab-btn:has-text("\u5355\u4e2aSKU"):visible',
                    'div[role="tab"]:has-text("\u5355\u4e2aSKU"):visible',
                    '.bs-micro-tabs-tab:has(.bs-micro-tabs-tab-btn:has-text("\u5355\u4e2aSKU")):visible',
                    'button:has-text("\u5355\u4e2aSKU"):visible',
                    '[role="button"]:has-text("\u5355\u4e2aSKU"):visible',
                    'label:has-text("\u5355\u4e2aSKU"):visible',
                    '.ant-radio-wrapper:has-text("\u5355\u4e2aSKU"):visible',
                    '.el-radio:has-text("\u5355\u4e2aSKU"):visible',
                    'span:has-text("\u5355\u4e2aSKU"):visible',
                ],
            )
            if single_sku_btn is None:
                raise RuntimeError("BigSeller 页面未找到“单个SKU”页签")
            await self._click_with_retry(page, single_sku_btn, timeout=10000)

        await page.wait_for_timeout(1000)
        try:
            await page.wait_for_function(
                """
                () => {
                    const activeTab = document.querySelector(
                        'div[role="tab"].bs-micro-tabs-tab-btn[aria-selected="true"]'
                    );
                    if (!activeTab) {
                        return false;
                    }
                    const text = (activeTab.innerText || activeTab.textContent || '').replace(/\\s+/g, '');
                    return text.includes('单个SKU');
                }
                """,
                timeout=10000,
            )
        except Exception:  # noqa: BLE001
            pass
        await page.wait_for_timeout(1000)
        await self._wait_for_loading(page)

    async def _select_package_category(self, page):
        category_btn = page.locator("a.bs-micro-dropdown-trigger.tree_box").first
        if await category_btn.count() == 0:
            return

        await self._dismiss_blocking_modal(page)
        await category_btn.wait_for(state="visible", timeout=15000)
        try:
            await category_btn.click(timeout=5000)
        except Exception:  # noqa: BLE001
            await category_btn.click(force=True, timeout=5000)
        await page.wait_for_timeout(800)

        try:
            await page.wait_for_selector(
                "a.bs-micro-dropdown-trigger.bs-micro-dropdown-open",
                state="attached",
                timeout=10000,
            )
        except Exception:  # noqa: BLE001
            pass
        await page.wait_for_selector(".bs-micro-dropdown-menu", state="visible", timeout=10000)
        await page.wait_for_timeout(300)

        package_option = page.locator(
            '.bs-micro-dropdown-menu span.classify_name[title="包包"]:visible'
        ).first
        if await package_option.count() == 0:
            package_option = page.locator('span.classify_name[title="包包"]:visible').first
        if await package_option.count() == 0:
            return

        await package_option.scroll_into_view_if_needed()
        await page.wait_for_timeout(200)
        box = await package_option.bounding_box()
        if box and box["width"] > 0 and box["height"] > 0:
            center_x = box["x"] + box["width"] / 2
            center_y = box["y"] + box["height"] / 2
            await page.mouse.move(center_x, center_y)
            await page.wait_for_timeout(150)
            await page.mouse.click(center_x, center_y)
        else:
            try:
                await package_option.click(timeout=5000)
            except Exception:  # noqa: BLE001
                await package_option.click(force=True, timeout=5000)
        await page.wait_for_timeout(1000)

        search_input = page.locator('input.bs-micro-input[placeholder="批量搜索用逗号进行隔开"]').first
        if await search_input.count() > 0:
            await search_input.wait_for(state="visible", timeout=10000)
            await search_input.click()
            await page.wait_for_timeout(300)

    async def _switch_to_single_sku(self, page):
        single_sku_btn = page.locator('span:has-text("单个SKU")').first
        if await single_sku_btn.count() == 0:
            return

        await self._dismiss_blocking_modal(page)
        try:
            await single_sku_btn.click(timeout=5000)
        except Exception:  # noqa: BLE001
            await single_sku_btn.click(force=True, timeout=5000)
        await page.wait_for_timeout(1000)
        await self._wait_for_loading(page)
    async def _needs_login(self, page) -> bool:
        if "login" in page.url.lower():
            return True
        login_inputs = page.locator('input[type="text"], input[type="password"]')
        if await login_inputs.count() > 0:
            try:
                await login_inputs.first.wait_for(state="visible", timeout=1200)
                return True
            except Exception:  # noqa: BLE001
                return False
        return False

    async def _login(self, page, context):
        captcha_account = _normalize_text(self.config.captcha_account)
        captcha_password = _normalize_text(self.config.captcha_password)
        if not captcha_account or not captcha_password:
            raise RuntimeError("BigSeller 需要先在系统设置中配置冰拓打码平台账号")

        for attempt in range(1, ANTCOOR_MAX_CAPTCHA_RETRY + 1):
            await page.goto(self.config.login_url, wait_until="domcontentloaded")
            await page.wait_for_timeout(1500)
            await page.wait_for_selector('input[type="text"], input[type="password"]', timeout=15000)

            captcha_path = await self._capture_captcha(page, attempt)
            captcha_code = self._recognize_captcha(captcha_path, captcha_account, captcha_password, captcha_type=1003)
            if not captcha_code:
                continue

            result = await self._try_login_once(page, context, captcha_code)
            if result == "success":
                return
            if result == "captcha":
                continue
            raise RuntimeError("BigSeller 登录失败，请检查账号密码")

        points = self._check_captcha_points(captcha_account, captcha_password)
        if points == 0:
            raise RuntimeError("冰拓打码平台点数已用尽，请充值后重试")
        if points is not None and points > 0:
            raise RuntimeError(f"BigSeller 验证码连续识别失败，冰拓剩余点数: {points}")
        raise RuntimeError("BigSeller 验证码连续识别失败，请检查冰拓账号或验证码类型")

    async def _try_login_once(self, page, context, captcha_code: str) -> str:
        account_selectors = [
            'input[placeholder*="账号"]',
            'input[placeholder*="用户名"]',
            'input[placeholder*="邮箱"]',
            'input[type="text"]',
            'input[name="username"]',
            'input[name="account"]',
        ]
        account_filled = False
        for selector in account_selectors:
            locator = page.locator(selector).first
            if await locator.count() == 0:
                continue
            try:
                await locator.click(click_count=3)
                await locator.fill(self.config.account)
                account_filled = True
                break
            except Exception:  # noqa: BLE001
                continue
        if not account_filled:
            return "failed"

        password_input = page.locator('input[type="password"]').first
        if await password_input.count() == 0:
            return "failed"
        await password_input.click(click_count=3)
        await password_input.fill(self.config.password)

        for selector in [
            'input[placeholder*="验证码"]',
            'input[placeholder*="图形"]',
            'input[name="captcha"]',
            'input[name="validCode"]',
            'input[name="kaptcha"]',
        ]:
            locator = page.locator(selector).first
            if await locator.count() == 0:
                continue
            await locator.click(click_count=3)
            await locator.fill(captcha_code)
            break

        checkbox = page.locator('input.el-checkbox__original').first
        if await checkbox.count() > 0:
            try:
                if not await checkbox.is_checked():
                    await page.locator(".el-checkbox__inner").first.click()
                    await page.wait_for_timeout(300)
            except Exception:  # noqa: BLE001
                pass

        login_button = page.locator(
            'button:has-text("登录"), input[type="submit"], button[type="submit"], .login-btn, .btn-login'
        ).first
        if await login_button.count() == 0:
            return "failed"
        await login_button.click()

        for _ in range(100):
            if "login" not in page.url.lower():
                await context.storage_state(path=str(self._auth_state_path))
                return "success"
            await page.wait_for_timeout(100)

        error_message = await self._read_login_error_message(page)
        if any(token in error_message for token in ["图形验证码错误", "验证码", "captcha", "错误", "不正确"]):
            return "captcha"
        return "failed"

    async def _capture_captcha(self, page, attempt: int) -> str:
        debug_dir = Path(tempfile.gettempdir()) / "erp_stock_sync_debug"
        debug_dir.mkdir(parents=True, exist_ok=True)
        captcha_path = debug_dir / f"bigseller_captcha_{datetime.now().strftime('%Y%m%d_%H%M%S_%f')}_{attempt}.png"
        selectors = [
            "img.comb-code-img",
            "img.captcha",
            "img[src*='captcha']",
            "img[src*='verify']",
            "img[src*='code']",
            "img[src*='kaptcha']",
            "img[src*='validCode']",
            ".captcha-img img",
            ".login-captcha img",
            "img.code-img",
        ]
        for selector in selectors:
            locator = page.locator(selector).first
            if await locator.count() == 0:
                continue
            try:
                await locator.screenshot(path=str(captcha_path))
                return str(captcha_path)
            except Exception:  # noqa: BLE001
                continue
        raise RuntimeError("未找到 BigSeller 验证码图片")

    async def _read_login_error_message(self, page) -> str:
        selectors = [
            "p.el-message__content",
            ".el-message__content",
            ".error-msg",
            "[class*='error']",
            ".tips",
            ".alert",
            "[class*='tip']",
            "[class*='warning']",
            ".el-message",
        ]
        messages: list[str] = []
        for selector in selectors:
            locator = page.locator(selector)
            count = await locator.count()
            for index in range(min(count, 5)):
                try:
                    text = _normalize_text(await locator.nth(index).inner_text(timeout=1000))
                    if text and text not in messages:
                        messages.append(text)
                except Exception:  # noqa: BLE001
                    continue
        return " | ".join(messages).strip()

    async def _wait_for_loading(self, page, timeout: int = 30000):
        try:
            loading_selectors = [
                ".full_loading.ant-spin-spinning",
                ".full_loading",
                ".ant-spin-spinning",
                ".ant-spin-dot",
                ".ant-spin",
                '[class*="spin"]',
                '[class*="loading"]',
            ]
            for selector in loading_selectors:
                loading = page.locator(selector).first
                if await loading.count() == 0:
                    continue
                try:
                    if await loading.is_visible():
                        await loading.wait_for(state="hidden", timeout=timeout)
                except Exception:  # noqa: BLE001
                    continue
            await page.wait_for_timeout(500)
        except Exception:  # noqa: BLE001
            return

    async def _ensure_inventory_ready(self, page, attempts: int = 4):
        for _ in range(attempts):
            await self._wait_for_loading(page, timeout=15000)
            await self._dismiss_blocking_modal(page)
            await self._wait_for_loading(page, timeout=5000)
            if not await self._has_visible_loading_or_modal(page):
                return
            await page.wait_for_timeout(500)

    async def _has_visible_loading_or_modal(self, page) -> bool:
        blockers = [
            ".full_loading.ant-spin-spinning",
            ".full_loading",
            ".ant-spin-spinning",
            "div.bs-micro-modal-wrap[role='dialog']",
            "div.bs-micro-modal-wrap",
        ]
        for selector in blockers:
            locator = page.locator(selector).first
            if await locator.count() == 0:
                continue
            try:
                if await locator.is_visible():
                    return True
            except Exception:  # noqa: BLE001
                continue
        return False

    async def _click_with_retry(self, page, locator, *, timeout: int = 10000, attempts: int = 4):
        last_error = None
        for attempt in range(attempts):
            await self._ensure_inventory_ready(page)
            try:
                await locator.scroll_into_view_if_needed()
            except Exception:  # noqa: BLE001
                pass
            try:
                await locator.click(timeout=timeout)
                return
            except Exception as exc:  # noqa: BLE001
                last_error = exc
                error_text = str(exc)
                if "intercepts pointer events" in error_text:
                    await self._close_open_dropdowns(page)
                    try:
                        await locator.click(force=True, timeout=min(timeout, 5000))
                        return
                    except Exception as force_exc:  # noqa: BLE001
                        last_error = force_exc
                    try:
                        await locator.evaluate("(node) => node.click()")
                        return
                    except Exception as eval_exc:  # noqa: BLE001
                        last_error = eval_exc
                if attempt == attempts - 1:
                    break
                await page.wait_for_timeout(500)
        if last_error is not None:
            raise last_error

    async def _find_first_visible_locator(self, page, selectors: list[str]):
        for selector in selectors:
            locator = page.locator(selector).first
            if await locator.count() == 0:
                continue
            try:
                if await locator.is_visible():
                    return locator
            except Exception:  # noqa: BLE001
                continue
        return None

    async def _close_open_dropdowns(self, page):
        open_trigger = page.locator(
            "a.bs-micro-dropdown-trigger.bs-micro-dropdown-open"
        ).first
        dropdown_menu = page.locator(".bs-micro-dropdown-menu").first

        is_open = False
        for locator in (open_trigger, dropdown_menu):
            if await locator.count() == 0:
                continue
            try:
                if await locator.is_visible():
                    is_open = True
                    break
            except Exception:  # noqa: BLE001
                continue
        if not is_open:
            return

        try:
            await page.keyboard.press("Escape")
        except Exception:  # noqa: BLE001
            pass

        try:
            await dropdown_menu.wait_for(state="hidden", timeout=1500)
            return
        except Exception:  # noqa: BLE001
            pass

        try:
            await page.mouse.click(24, 24)
        except Exception:  # noqa: BLE001
            pass

        try:
            await dropdown_menu.wait_for(state="hidden", timeout=1500)
            return
        except Exception:  # noqa: BLE001
            pass

        if await open_trigger.count() == 0:
            return
        try:
            await open_trigger.click(force=True, timeout=1500)
            await dropdown_menu.wait_for(state="hidden", timeout=1500)
        except Exception:  # noqa: BLE001
            return

    async def _dismiss_blocking_modal(self, page):
        modal = page.locator("div.bs-micro-modal-wrap[role='dialog'], div.bs-micro-modal-wrap").first
        if await modal.count() == 0:
            return

        try:
            if not await modal.is_visible():
                return
        except Exception:  # noqa: BLE001
            return

        for _ in range(12):
            next_button = modal.locator('button.ant-btn.ant-btn-primary:has-text("下一条")').first
            if await next_button.count() == 0:
                break
            try:
                await next_button.click(timeout=1500)
                await page.wait_for_timeout(400)
            except Exception:  # noqa: BLE001
                break

        close_button = modal.locator('button.ant-btn.ant-btn-default:has-text("关 闭"), button.ant-btn.ant-btn-default:has-text("关闭")').first
        if await close_button.count() > 0:
            try:
                await close_button.click(timeout=2000)
                await modal.wait_for(state="hidden", timeout=3000)
                return
            except Exception:  # noqa: BLE001
                pass

        close_selectors = [
            ".bs-micro-modal-close",
            ".bs-micro-modal-close-x",
            ".ant-modal-close",
            'button[aria-label="Close"]',
            'button:has-text("关闭")',
            'button:has-text("知道了")',
            'button:has-text("取消")',
            'button:has-text("Skip")',
        ]
        for selector in close_selectors:
            locator = page.locator(selector).first
            if await locator.count() == 0:
                continue
            try:
                await locator.click(timeout=1500)
                await modal.wait_for(state="hidden", timeout=3000)
                return
            except Exception:  # noqa: BLE001
                continue

        try:
            await page.keyboard.press("Escape")
            await modal.wait_for(state="hidden", timeout=2000)
            return
        except Exception:  # noqa: BLE001
            pass

        try:
            await page.locator(".bs-micro-modal-mask, .ant-modal-mask").first.click(position={"x": 5, "y": 5}, timeout=1500)
            await modal.wait_for(state="hidden", timeout=2000)
        except Exception:  # noqa: BLE001
            return

    def _recognize_captcha(self, img_path: str, account: str, password: str, *, captcha_type: int) -> str:
        with open(img_path, "rb") as file_handle:
            captcha_data = base64.b64encode(file_handle.read())
        response = requests.post(
            BINGTOP_CAPTCHA_API_URL,
            data={
                "username": account,
                "password": password,
                "captchaData": captcha_data,
                "captchaType": captcha_type,
            },
            timeout=60,
        )
        data = response.json()
        if data.get("code") == 0:
            return _normalize_text(data.get("data", {}).get("recognition"))
        return ""

    def _check_captcha_points(self, account: str, password: str) -> int | None:
        try:
            response = requests.post(
                BINGTOP_CAPTCHA_POINTS_URL,
                data={"username": account, "password": password},
                timeout=15,
            )
            data = response.json()
        except Exception:  # noqa: BLE001
            return None
        if data.get("code") != 0:
            return None
        try:
            return int(data.get("data", {}).get("points"))
        except Exception:  # noqa: BLE001
            return None

    async def _read_inventory(self, page) -> list[ExternalInventoryRecord]:
        result: list[ExternalInventoryRecord] = []
        seen_skus: set[str] = set()
        scroll_step = 450
        page_size = 50
        page_index = 1
        max_pages = 80
        max_runtime_seconds = 180
        started_at = time.monotonic()
        total_count = await self._read_total_count(page)
        total_unknown = total_count <= 0
        if total_unknown:
            total_count = page_size

        async def extract_visible_rows() -> int:
            added = 0
            rows = await page.locator("tr[data-rowindex], tr.bs_newtable-row").all()
            for row in rows:
                try:
                    sku_el = row.locator(".sku_flex .line_ellipsis span").first
                    sku = _normalize_text(await sku_el.inner_text()) if await sku_el.count() > 0 else ""
                    if not sku or sku in seen_skus:
                        continue
                    category_el = row.locator("td:nth-child(5) .line_ellipsis").first
                    category = _normalize_text(await category_el.inner_text()) if await category_el.count() > 0 else ""
                    stock_el = row.locator("td:nth-child(9) button span").first
                    stock_text = _normalize_text(await stock_el.inner_text()) if await stock_el.count() > 0 else ""
                    seen_skus.add(sku)
                    result.append(
                        ExternalInventoryRecord(
                            sku=sku,
                            warehouse_name=category,
                            available_qty=self._parse_int(stock_text),
                            in_transit_qty=0,
                        )
                    )
                    added += 1
                except Exception:  # noqa: BLE001
                    continue
            return added

        while len(result) < total_count:
            if time.monotonic() - started_at >= max_runtime_seconds:
                break
            if page_index > max_pages:
                break

            page_start_count = len(result)
            page_target_count = min(page_size, total_count - page_start_count)
            await page.evaluate("window.scrollTo(0, 0)")
            await self._scroll_table(page, direction="top", step=scroll_step)
            await page.wait_for_timeout(600)
            no_new_rounds = 0

            while (len(result) - page_start_count) < page_target_count:
                added = await extract_visible_rows()
                current_page_count = len(result) - page_start_count
                if current_page_count >= page_target_count:
                    break
                scroll_info = await self._scroll_table(page, direction="down", step=scroll_step)
                await page.wait_for_timeout(700)
                if added > 0:
                    no_new_rounds = 0
                elif not scroll_info.get("moved") or scroll_info.get("atBottom"):
                    no_new_rounds += 1
                else:
                    no_new_rounds = 0
                if no_new_rounds >= 5:
                    break

            page_added_count = len(result) - page_start_count
            if total_unknown:
                if page_added_count == 0:
                    break
                total_count = len(result) + page_size

            if len(result) >= total_count:
                break
            if not await self._has_next_page(page):
                break
            clicked = await self._click_next_page(page)
            if not clicked:
                break
            await page.wait_for_timeout(1500)
            await self._wait_for_loading(page)
            page_index += 1

        return result

    async def _read_inventory_v2(self, page) -> list[ExternalInventoryRecord]:
        result: list[ExternalInventoryRecord] = []
        seen_skus: set[str] = set()
        scroll_step = 450
        page_size = 50
        page_index = 1
        max_pages = 80
        max_runtime_seconds = 180
        started_at = time.monotonic()
        total_count = await self._read_total_count(page)
        if total_count <= 0:
            total_count = 10**9

        async def extract_visible_rows() -> int:
            added = 0
            rows = await page.locator("tr[data-rowindex], tr.bs_newtable-row").all()

            for row in rows:
                try:
                    sku_el = row.locator(".sku_flex .line_ellipsis span").first
                    sku = _normalize_text(await sku_el.inner_text()) if await sku_el.count() > 0 else ""
                    if not sku or sku in seen_skus:
                        continue

                    name_el = row.locator("td:nth-child(4) .line_ellipsis span").first
                    name = _normalize_text(await name_el.inner_text()) if await name_el.count() > 0 else ""
                    category_el = row.locator("td:nth-child(5) .line_ellipsis").first
                    category = _normalize_text(await category_el.inner_text()) if await category_el.count() > 0 else ""

                    stock_el = row.locator("td:nth-child(9) button span").first
                    stock_text = _normalize_text(await stock_el.inner_text()) if await stock_el.count() > 0 else ""

                    seen_skus.add(sku)
                    result.append(
                        ExternalInventoryRecord(
                            sku=sku,
                            warehouse_name=category,
                            available_qty=self._parse_int(stock_text),
                            product_name=name or None,
                            in_transit_qty=0,
                        )
                    )
                    added += 1
                except Exception:  # noqa: BLE001
                    continue

            return added

        while len(result) < total_count:
            if time.monotonic() - started_at >= max_runtime_seconds or page_index > max_pages:
                break

            page_start_count = len(result)
            page_target_count = min(page_size, total_count - page_start_count)

            await page.evaluate("window.scrollTo(0, 0)")
            await self._scroll_table(page, direction="top", step=scroll_step)
            await page.wait_for_timeout(600)

            no_new_rounds = 0
            while (len(result) - page_start_count) < page_target_count:
                added = await extract_visible_rows()
                current_page_count = len(result) - page_start_count
                if current_page_count >= page_target_count:
                    break

                scroll_info = await self._scroll_table(page, direction="down", step=scroll_step)
                await page.wait_for_timeout(700)

                if added > 0:
                    no_new_rounds = 0
                elif not scroll_info.get("moved") or scroll_info.get("atBottom"):
                    no_new_rounds += 1
                else:
                    no_new_rounds = 0

                if no_new_rounds >= 5:
                    break

            if len(result) >= total_count:
                break
            if len(result) == page_start_count:
                break
            if not await self._has_next_page(page):
                break

            clicked = await self._click_next_page(page)
            if not clicked:
                break

            await page.wait_for_timeout(1500)
            await self._wait_for_loading(page)
            page_index += 1

        return result

    async def _read_total_count(self, page) -> int:
        total_texts = await page.locator("li.bs-micro-pagination-total-text").all_inner_texts()
        for text in total_texts:
            digits = "".join(ch for ch in text if ch.isdigit())
            if digits:
                return int(digits)
        return 0

    async def _scroll_table(self, page, *, direction: str, step: int) -> dict:
        return await page.evaluate(
            """
            ({direction, step}) => {
                const selectors = [
                    '.bs_newtable-body',
                    '.bs-micro-table-body',
                    '.ant-table-body',
                    '[class*="newtable-body"]',
                    '[class*="table-body"]',
                    '[class*="virtual"]',
                    '[class*="scroll"]'
                ];

                function visible(el) {
                    const r = el.getBoundingClientRect();
                    const s = window.getComputedStyle(el);
                    return r.width > 0 && r.height > 0 && s.display !== 'none' && s.visibility !== 'hidden';
                }

                const candidates = [];
                for (const sel of selectors) {
                    document.querySelectorAll(sel).forEach(el => {
                        if (visible(el) && el.scrollHeight > el.clientHeight + 5) {
                            candidates.push(el);
                        }
                    });
                }

                const uniq = [...new Set(candidates)];
                let el =
                    uniq.find(x => x.querySelector && x.querySelector('tr[data-rowindex], tr.bs_newtable-row')) ||
                    uniq[0];

                let useWindow = false;
                if (!el) {
                    el = document.scrollingElement || document.documentElement;
                    useWindow = true;
                }

                const before = useWindow ? window.scrollY : el.scrollTop;

                if (direction === 'top') {
                    if (useWindow) {
                        window.scrollTo(0, 0);
                    } else {
                        el.scrollTop = 0;
                    }
                } else {
                    if (useWindow) {
                        window.scrollBy(0, step);
                    } else {
                        el.scrollTop = Math.min(el.scrollTop + step, el.scrollHeight);
                    }
                }

                el.dispatchEvent(new Event('scroll', { bubbles: true }));
                window.dispatchEvent(new Event('scroll'));

                const after = useWindow ? window.scrollY : el.scrollTop;
                const maxTop = useWindow
                    ? ((document.scrollingElement || document.documentElement).scrollHeight - window.innerHeight)
                    : (el.scrollHeight - el.clientHeight);

                return {
                    before,
                    after,
                    moved: after !== before,
                    atBottom: after >= maxTop - 2,
                    maxTop
                };
            }
            """,
            {"direction": direction, "step": step},
        )

    async def _has_next_page(self, page) -> bool:
        return await page.evaluate(
            """
            () => {
                const items = Array.from(document.querySelectorAll('li.bs-micro-pagination-next'));
                return items.some(el =>
                    el.getAttribute('aria-disabled') !== 'true' &&
                    !el.classList.contains('bs-micro-pagination-disabled')
                );
            }
            """
        )

    async def _click_next_page(self, page) -> bool:
        await page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
        await page.wait_for_timeout(300)
        return await page.evaluate(
            """
            () => {
                const items = Array.from(document.querySelectorAll('li.bs-micro-pagination-next'))
                    .filter(el =>
                        el.getAttribute('aria-disabled') !== 'true' &&
                        !el.classList.contains('bs-micro-pagination-disabled')
                    );

                if (!items.length) return false;

                function visible(el) {
                    const r = el.getBoundingClientRect();
                    const s = window.getComputedStyle(el);
                    return r.width > 0 && r.height > 0 && s.display !== 'none' && s.visibility !== 'hidden';
                }

                const visibleItems = items.filter(visible);
                const el = visibleItems[visibleItems.length - 1] || items[items.length - 1];
                el.scrollIntoView({ block: 'center', inline: 'center' });

                const btn = el.querySelector('button') || el;
                btn.click();
                return true;
            }
            """
        )

    def _parse_int(self, value: str | None) -> int | None:
        normalized = _normalize_text(value)
        if not normalized:
            return None
        match = re.search(r"-?\d+", normalized.replace(",", ""))
        if not match:
            return None
        return int(match.group(0))


class QianyiErpStockAdapter:
    def __init__(self, *, config: ErpStockSyncConfigItem):
        self.config = config

    async def fetch_inventory(self) -> list[ExternalInventoryRecord]:
        async with async_playwright() as playwright:
            browser = await playwright.chromium.launch(
                headless=True,
                args=["--disable-blink-features=AutomationControlled", "--no-sandbox"],
            )
            context = await browser.new_context(
                viewport={"width": 1440, "height": 900},
                user_agent=(
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/124.0.0.0 Safari/537.36"
                ),
            )
            page = await context.new_page()
            try:
                await self._open_inventory(page, context)
                return await self._read_inventory(page)
            finally:
                await context.close()
                await browser.close()

    async def _open_inventory(self, page, context):
        await page.goto(self.config.stock_url, wait_until="domcontentloaded")
        await page.wait_for_timeout(2000)
        if await self._needs_login(page):
            await self._login(page, context)
            await page.goto(self.config.stock_url, wait_until="domcontentloaded")
            await page.wait_for_timeout(2000)

        await self._wait_for_loading(page)
        await self._set_page_size_200(page)
        await self._wait_for_loading(page)
        try:
            await page.wait_for_selector("tr.ant-table-row", timeout=15000)
        except Exception:  # noqa: BLE001
            return

    async def _needs_login(self, page) -> bool:
        if "login" in page.url.lower():
            return True
        expired = page.locator(
            'p:has-text("登录状态已过期"), div:has-text("请重新登录"), .session-expired, div:has-text("登录已过期")'
        ).first
        if await expired.count() > 0:
            return True
        inputs = page.locator('input[type="text"], input[type="password"]')
        if await inputs.count() > 0:
            try:
                await inputs.first.wait_for(state="visible", timeout=1200)
                return True
            except Exception:  # noqa: BLE001
                return False
        return False

    async def _login(self, page, context):
        captcha_account = _normalize_text(self.config.captcha_account)
        captcha_password = _normalize_text(self.config.captcha_password)

        await page.goto(self.config.login_url, wait_until="domcontentloaded")
        await page.wait_for_timeout(2000)
        await page.wait_for_selector('input[type="text"], input[type="password"]', timeout=15000)

        has_captcha = await self._has_captcha(page)
        if not has_captcha:
            result = await self._try_login_once(page, context, "")
            if result == "success":
                return
            raise RuntimeError("千易ERP 登录失败，请检查账号密码")

        if not captcha_account or not captcha_password:
            raise RuntimeError("千易ERP 需要先在系统设置中配置冰拓打码平台账号")

        for attempt in range(1, ANTCOOR_MAX_CAPTCHA_RETRY + 1):
            captcha_path = await self._capture_captcha(page, attempt)
            captcha_code = self._recognize_captcha(captcha_path, captcha_account, captcha_password, captcha_type=1001)
            if not captcha_code:
                await self._refresh_captcha(page)
                await page.wait_for_timeout(1000)
                continue

            result = await self._try_login_once(page, context, captcha_code)
            if result == "success":
                return
            if result == "captcha":
                await self._refresh_captcha(page)
                await page.wait_for_timeout(1000)
                continue
            raise RuntimeError("千易ERP 登录失败，请检查账号密码")

        points = self._check_captcha_points(captcha_account, captcha_password)
        if points == 0:
            raise RuntimeError("冰拓打码平台点数已用尽，请充值后重试")
        if points is not None and points > 0:
            raise RuntimeError(f"千易ERP 验证码连续识别失败，冰拓剩余点数: {points}")
        raise RuntimeError("千易ERP 验证码连续识别失败，请检查冰拓账号或验证码类型")

    async def _has_captcha(self, page) -> bool:
        selectors = [
            "img.comb-code-img",
            "img.captcha",
            "img[src*='captcha']",
            "img[src*='verify']",
            "img[src*='kaptcha']",
            "img[src*='code']",
            "img[src*='validCode']",
            ".captcha-img img",
            ".login-captcha img",
            "img.code-img",
        ]
        for selector in selectors:
            if await page.locator(selector).first.count() > 0:
                return True
        return False

    async def _try_login_once(self, page, context, captcha_code: str) -> str:
        for selector in [
            'input[placeholder*="账号"]',
            'input[placeholder*="用户名"]',
            'input[placeholder*="手机"]',
            'input[name="username"]',
            'input[name="account"]',
            'input[type="text"]',
        ]:
            locator = page.locator(selector).first
            if await locator.count() == 0:
                continue
            await locator.fill(self.config.account)
            break

        password_input = page.locator('input[type="password"]').first
        await password_input.fill(self.config.password)

        if captcha_code:
            for selector in [
                'input[placeholder*="验证码"]',
                'input[placeholder*="图形"]',
                'input[name="captcha"]',
                'input[name="validCode"]',
                'input[name="kaptcha"]',
                'input[placeholder*="请输入验证码"]',
            ]:
                locator = page.locator(selector).first
                if await locator.count() == 0:
                    continue
                await locator.fill(captcha_code)
                break

        for selector in [
            'button:has-text("登录")',
            'button[type="submit"]',
            'input[type="submit"]',
            ".login-btn",
            ".btn-login",
        ]:
            locator = page.locator(selector).first
            if await locator.count() == 0:
                continue
            await locator.click()
            break

        try:
            await page.wait_for_url(lambda url: "login" not in url.lower(), timeout=10000)
            await context.storage_state(path=str(Path(tempfile.gettempdir()) / "auth_qianyierp.json"))
            return "success"
        except Exception:  # noqa: BLE001
            pass

        await page.wait_for_timeout(2000)
        if "login" not in page.url.lower():
            await context.storage_state(path=str(Path(tempfile.gettempdir()) / "auth_qianyierp.json"))
            return "success"

        err_msg = ""
        error_el = page.locator(
            '.error-msg, [class*="error"], .tips, .alert, [class*="tip"], [class*="warning"], .ant-message-notice'
        ).first
        if await error_el.count() > 0:
            try:
                err_msg = _normalize_text(await error_el.inner_text())
            except Exception:  # noqa: BLE001
                err_msg = ""

        if any(token in err_msg for token in ["验证码", "captcha", "图形码", "错误", "不正确"]):
            return "captcha"
        return "failed"

    async def _capture_captcha(self, page, attempt: int) -> str:
        debug_dir = Path(tempfile.gettempdir()) / "erp_stock_sync_debug"
        debug_dir.mkdir(parents=True, exist_ok=True)
        captcha_path = debug_dir / f"qianyierp_captcha_{datetime.now().strftime('%Y%m%d_%H%M%S_%f')}_{attempt}.png"
        selectors = [
            "img.comb-code-img",
            "img.captcha",
            "img[src*='captcha']",
            "img[src*='verify']",
            "img[src*='kaptcha']",
            "img[src*='code']",
            "img[src*='validCode']",
            ".captcha-img img",
            ".login-captcha img",
            "img.code-img",
        ]
        for selector in selectors:
            locator = page.locator(selector).first
            if await locator.count() == 0:
                continue
            try:
                await locator.screenshot(path=str(captcha_path))
                return str(captcha_path)
            except Exception:  # noqa: BLE001
                continue
        raise RuntimeError("未找到千易ERP验证码图片")

    async def _refresh_captcha(self, page):
        selectors = [
            "img.comb-code-img",
            "img.captcha",
            "img[src*='captcha']",
            "img[src*='verify']",
            "img[src*='kaptcha']",
            "img[src*='code']",
            "img[src*='validCode']",
            ".login-captcha img",
            "img.code-img",
        ]
        for selector in selectors:
            locator = page.locator(selector).first
            if await locator.count() == 0:
                continue
            try:
                await locator.click()
                await page.wait_for_timeout(800)
                return
            except Exception:  # noqa: BLE001
                continue

    async def _wait_for_loading(self, page, timeout: int = 30000):
        try:
            loading = page.locator('.ant-spin-dot, .ant-spin-spinning, [class*="spin"], [class*="loading"]').first
            if await loading.count() > 0:
                await loading.wait_for(state="hidden", timeout=timeout)
            await page.wait_for_timeout(500)
        except Exception:  # noqa: BLE001
            return

    async def _set_page_size_200(self, page):
        try:
            page_size_selector = page.locator("li.ant-pagination-options .ant-select-selection").first
            await page_size_selector.wait_for(timeout=10000)
            await page_size_selector.click()
            await page.wait_for_timeout(500)
            option_200 = page.locator('li.ant-select-dropdown-menu-item:has-text("200")').first
            await option_200.wait_for(timeout=10000)
            await option_200.click()
            await page.wait_for_timeout(2000)
        except Exception:  # noqa: BLE001
            return

    async def _read_inventory(self, page) -> list[ExternalInventoryRecord]:
        result: list[ExternalInventoryRecord] = []
        seen_keys: set[tuple[str, str]] = set()
        await self._wait_for_loading(page)
        try:
            rows = await page.locator("tr.ant-table-row").all()
        except Exception:  # noqa: BLE001
            return result

        for row in rows:
            try:
                key = await row.get_attribute("data-row-key")
                if key == "0":
                    continue
                sku_el = row.locator("section.text-link").first
                warehouse_el = row.locator("div.text-ellipsis").first
                stock_el = row.locator("td.ant-table-column-has-sorters a").first

                sku = (_normalize_text(await sku_el.get_attribute("title")) if await sku_el.count() > 0 else "") or ""
                warehouse_name = (
                    _normalize_text(await warehouse_el.get_attribute("title")) if await warehouse_el.count() > 0 else ""
                ) or ""
                stock_text = _normalize_text(await stock_el.inner_text()) if await stock_el.count() > 0 else ""
                available_qty = self._parse_int(stock_text)
                if not sku or not warehouse_name or available_qty is None:
                    continue
                row_key = (sku, warehouse_name)
                if row_key in seen_keys:
                    continue
                seen_keys.add(row_key)
                result.append(
                    ExternalInventoryRecord(
                        sku=sku,
                        warehouse_name=warehouse_name,
                        available_qty=available_qty,
                        in_transit_qty=0,
                    )
                )
            except Exception:  # noqa: BLE001
                continue
        return result

    def _recognize_captcha(self, img_path: str, account: str, password: str, *, captcha_type: int) -> str:
        with open(img_path, "rb") as file_handle:
            captcha_data = base64.b64encode(file_handle.read())
        response = requests.post(
            BINGTOP_CAPTCHA_API_URL,
            data={
                "username": account,
                "password": password,
                "captchaData": captcha_data,
                "captchaType": captcha_type,
            },
            timeout=60,
        )
        data = response.json()
        if data.get("code") == 0:
            return _normalize_text(data.get("data", {}).get("recognition"))
        return ""

    def _check_captcha_points(self, account: str, password: str) -> int | None:
        try:
            response = requests.post(
                BINGTOP_CAPTCHA_POINTS_URL,
                data={"username": account, "password": password},
                timeout=15,
            )
            data = response.json()
        except Exception:  # noqa: BLE001
            return None
        if data.get("code") != 0:
            return None
        try:
            return int(data.get("data", {}).get("points"))
        except Exception:  # noqa: BLE001
            return None

    def _parse_int(self, value: str | None) -> int | None:
        normalized = _normalize_text(value)
        if not normalized:
            return None
        match = re.search(r"-?\d+", normalized.replace(",", ""))
        if not match:
            return None
        return int(match.group(0))


class TopWmsStockAdapter:
    def __init__(self, *, config: ErpStockSyncConfigItem):
        self.config = config

    async def fetch_inventory(self) -> list[ExternalInventoryRecord]:
        async with async_playwright() as playwright:
            browser = await playwright.chromium.launch(
                headless=True,
                args=["--disable-blink-features=AutomationControlled", "--no-sandbox"],
            )
            context = await browser.new_context(
                viewport={"width": 1440, "height": 900},
                user_agent=(
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/124.0.0.0 Safari/537.36"
                ),
            )
            page = await context.new_page()
            try:
                await self._open_and_login(page)
                await self._open_inventory(page)
                await self._set_page_size(page)
                return await self._read_rows(page)
            finally:
                await context.close()
                await browser.close()

    async def _open_and_login(self, page):
        await page.goto(self.config.login_url, wait_until="domcontentloaded")
        await page.wait_for_timeout(1200)
        try:
            account_input = await self._find_account_input(page)
            password_input = await self._find_password_input(page)
            await account_input.fill(self.config.account)
            await password_input.fill(self.config.password)
            login_button = await self._find_login_button(page)
            await login_button.click()
            await page.wait_for_timeout(1500)
            await page.wait_for_url(lambda url: "login" not in url.lower(), timeout=15000)
        except Exception as exc:  # noqa: BLE001
            debug_message = await self._build_login_debug_message(page, exc)
            raise RuntimeError(debug_message) from exc

    async def _open_inventory(self, page):
        await page.goto(self.config.stock_url, wait_until="domcontentloaded")
        await page.wait_for_timeout(1500)
        await page.wait_for_selector("table", timeout=15000)
        query_btn = page.locator('button:has-text("查询")').first
        if await query_btn.count() > 0:
            await query_btn.click()
            await page.wait_for_timeout(2500)

    async def _set_page_size(self, page):
        try:
            await page.mouse.wheel(0, 2500)
            await page.wait_for_timeout(800)
            dropdown = page.locator('input[placeholder="请选择"][readonly]').last
            if await dropdown.count() == 0:
                return
            await dropdown.click()
            await page.wait_for_timeout(500)
            option = page.locator('li.jx-select-dropdown__item:has-text("200条/页")').last
            if await option.count() > 0:
                await option.click()
                await page.wait_for_timeout(2500)
        except Exception:  # noqa: BLE001
            return

    async def _read_rows(self, page) -> list[ExternalInventoryRecord]:
        await page.wait_for_selector("tr.jx-table__row", timeout=15000)
        rows = await page.locator("tr.jx-table__row").all()
        result: list[ExternalInventoryRecord] = []
        for row in rows:
            record = await self._parse_row(row)
            if record is not None and record.sku:
                result.append(record)
        return result

    async def _parse_row(self, row) -> ExternalInventoryRecord | None:
        cells = row.locator("td")
        cell_count = await cells.count()
        if cell_count == 0:
            return None

        info_map: dict[str, str] = {}
        product_name = ""
        for cell_index in range(cell_count):
            cell = cells.nth(cell_index)
            title_locator = cell.locator(".goods-title-bar .item-title").first
            if await title_locator.count() > 0 and not product_name:
                product_name = _normalize_text(await title_locator.inner_text())
            info_items = await cell.locator(".column-item-info").all()
            for item in info_items:
                label_el = item.locator(".column-item-label").first
                value_el = item.locator(".column-item-value").first
                if await label_el.count() == 0 or await value_el.count() == 0:
                    continue
                label = _normalize_label(await label_el.inner_text())
                value = _normalize_text(await value_el.inner_text())
                if label:
                    info_map[label] = value

        product_cell_text = _normalize_text(await cells.nth(1).inner_text()) if cell_count > 1 else ""
        inventory_cell_text = _normalize_text(await cells.nth(3).inner_text()) if cell_count > 3 else ""
        warehouse_cell_text = _normalize_text(await cells.nth(8).inner_text()) if cell_count > 8 else ""

        sku = self._pick_value(info_map, ["商品sku", "sku", "产品sku", "merchantsku"])
        if not sku:
            sku = self._extract_value_by_label(product_cell_text, ["Merchant SKU", "商品SKU", "SKU"])

        warehouse_name = self._pick_value(info_map, ["仓库", "仓区", "仓库名称", "仓库地区", "erp仓库地区", "warehouse"])
        if not warehouse_name:
            warehouse_name = warehouse_cell_text.splitlines()[0].strip() if warehouse_cell_text else ""

        available_qty = self._parse_int(self._pick_value(info_map, ["可用", "可用库存", "available"]))
        if available_qty is None:
            available_qty = self._parse_int(self._extract_value_by_label(inventory_cell_text, ["Available"]))

        reserved_qty = self._parse_int(self._pick_value(info_map, ["预占", "预占库存", "reserved"]))
        if reserved_qty is None:
            reserved_qty = self._parse_int(self._extract_value_by_label(inventory_cell_text, ["Reserved"]))

        pending_putaway_qty = self._parse_int(self._pick_value(info_map, ["待上架", "notstocked-in"]))
        if pending_putaway_qty is None:
            pending_putaway_qty = self._parse_int(self._extract_value_by_label(inventory_cell_text, ["Not Stocked-In"]))

        in_transit_qty = self._parse_int(self._pick_value(info_map, ["在途", "在途库存", "ontheway"]))
        if in_transit_qty is None:
            in_transit_qty = self._parse_int(self._extract_value_by_label(inventory_cell_text, ["On the Way"]))

        defective_qty = self._parse_int(self._pick_value(info_map, ["次品", "defective"]))
        if defective_qty is None:
            defective_qty = self._parse_int(self._extract_value_by_label(inventory_cell_text, ["Defective"]))

        pending_values = self._extract_all_values_by_label(inventory_cell_text, "Pending")
        pending_confirm_qty = self._parse_int(self._pick_value(info_map, ["待确认"]))
        pending_submit_qty = self._parse_int(self._pick_value(info_map, ["待提交"]))
        if pending_confirm_qty is None and pending_values:
            pending_confirm_qty = self._parse_int(pending_values[0])
        if pending_submit_qty is None and len(pending_values) > 1:
            pending_submit_qty = self._parse_int(pending_values[1])

        return ExternalInventoryRecord(
            sku=sku,
            warehouse_name=warehouse_name,
            available_qty=available_qty,
            product_name=product_name or None,
            reserved_qty=reserved_qty,
            pending_putaway_qty=pending_putaway_qty,
            in_transit_qty=in_transit_qty,
            defective_qty=defective_qty,
            pending_confirm_qty=pending_confirm_qty,
            pending_submit_qty=pending_submit_qty,
        )

    def _pick_value(self, info_map: dict[str, str], label_candidates: list[str]) -> str:
        normalized_candidates = {_normalize_label(item) for item in label_candidates}
        for label, value in info_map.items():
            if label in normalized_candidates:
                return value
        return ""

    def _parse_int(self, value: str | None) -> int | None:
        normalized = _normalize_text(value)
        if not normalized:
            return None
        match = re.search(r"-?\d+", normalized.replace(",", ""))
        if not match:
            return None
        return int(match.group(0))

    def _extract_value_by_label(self, text: str, labels: list[str]) -> str:
        for label in labels:
            pattern = rf"{re.escape(label)}\s*[:：]?\s*([^\n]+)"
            match = re.search(pattern, text, flags=re.IGNORECASE)
            if match:
                return _normalize_text(match.group(1))
        return ""

    def _extract_all_values_by_label(self, text: str, label: str) -> list[str]:
        pattern = rf"{re.escape(label)}\s*[:：]?\s*([^\n]+)"
        return [_normalize_text(item) for item in re.findall(pattern, text, flags=re.IGNORECASE)]

    async def _find_account_input(self, page):
        selectors = [
            'input[type="tel"]',
            'input[autocomplete="username"]',
            'input[name*="user" i]',
            'input[name*="account" i]',
            'input[name*="phone" i]',
            'input[placeholder="请输入手机号"]',
            'input[placeholder*="手机号"]',
            'input[placeholder*="手机"]',
            'input[placeholder*="账号"]',
            'input[placeholder*="用户名"]',
            'input[placeholder*="account" i]',
            'input[placeholder*="user" i]',
            'input[placeholder*="phone" i]',
            'input[type="tel"]',
            'input[type="text"]',
        ]
        locator = await self._find_visible_locator_across_contexts(
            page,
            selectors=selectors,
            fallback=self._find_best_account_input_fallback,
        )
        if locator is None:
            raise RuntimeError("未找到 TopWMS 登录账号输入框")
        return locator

    async def _find_password_input(self, page):
        selectors = [
            'input[type="password"]',
            'input[autocomplete="current-password"]',
            'input[name*="password" i]',
            'input[placeholder="请输入密码"]',
            'input[placeholder*="密码"]',
            'input[placeholder*="password" i]',
        ]
        locator = await self._find_visible_locator_across_contexts(page, selectors=selectors)
        if locator is None:
            raise RuntimeError("未找到 TopWMS 登录密码输入框")
        return locator

    async def _find_login_button(self, page):
        selectors = [
            "button.login-btn",
            'button[type="submit"]',
            'button:has-text("登录")',
            'button:has-text("登 录")',
            'button:has-text("Login")',
            'button:has-text("Sign in")',
            'input[type="submit"]',
            ".login-btn",
            '[role="button"]:has-text("登录")',
            '[role="button"]:has-text("Login")',
        ]
        locator = await self._find_visible_locator_across_contexts(
            page,
            selectors=selectors,
            fallback=self._find_best_login_button_fallback,
        )
        if locator is None:
            raise RuntimeError("未找到 TopWMS 登录按钮")
        return locator

    async def _find_visible_locator_across_contexts(self, page, *, selectors: list[str], fallback=None):
        for context in self._iter_login_contexts(page):
            for selector in selectors:
                locator = context.locator(selector).first
                if await locator.count() == 0:
                    continue
                try:
                    await locator.wait_for(state="visible", timeout=2000)
                    return locator
                except Exception:  # noqa: BLE001
                    continue
            if fallback is not None:
                locator = await fallback(context)
                if locator is not None:
                    return locator
        return None

    def _iter_login_contexts(self, page):
        return [page, *page.frames]

    async def _find_best_account_input_fallback(self, context):
        candidates: list[tuple[int, object]] = []
        inputs = context.locator("input")
        count = await inputs.count()
        for index in range(count):
            locator = inputs.nth(index)
            input_type = (_normalize_text(await locator.get_attribute("type")) or "text").lower()
            if input_type in {"hidden", "password", "checkbox", "radio", "file", "submit"}:
                continue
            if not await self._is_locator_visible(locator):
                continue
            score = await self._score_account_input(locator)
            candidates.append((score, locator))
        if not candidates:
            return None
        candidates.sort(key=lambda item: item[0], reverse=True)
        return candidates[0][1]

    async def _find_best_login_button_fallback(self, context):
        candidates: list[tuple[int, object]] = []
        locators = [
            context.locator("button"),
            context.locator('input[type="button"]'),
            context.locator('input[type="submit"]'),
            context.locator('[role="button"]'),
        ]
        for group in locators:
            count = await group.count()
            for index in range(count):
                locator = group.nth(index)
                if not await self._is_locator_visible(locator):
                    continue
                score = await self._score_login_button(locator)
                candidates.append((score, locator))
        if not candidates:
            return None
        candidates.sort(key=lambda item: item[0], reverse=True)
        return candidates[0][1]

    async def _score_account_input(self, locator) -> int:
        score = 1
        attrs = await self._collect_locator_text_hints(locator)
        haystack = " ".join(attrs).lower()
        for token, bonus in {
            "phone": 5,
            "mobile": 5,
            "account": 5,
            "user": 4,
            "username": 4,
            "login": 3,
            "手机号": 5,
            "手机": 4,
            "账号": 5,
            "用户": 4,
            "用户名": 4,
            "邮箱": 3,
            "email": 3,
        }.items():
            if token in haystack:
                score += bonus
        input_type = (_normalize_text(await locator.get_attribute("type")) or "text").lower()
        if input_type in {"tel", "email"}:
            score += 3
        return score

    async def _score_login_button(self, locator) -> int:
        score = 1
        attrs = await self._collect_locator_text_hints(locator, include_text=True)
        haystack = " ".join(attrs).lower()
        for token, bonus in {
            "login": 6,
            "sign in": 6,
            "登录": 6,
            "submit": 3,
            "signin": 5,
        }.items():
            if token in haystack:
                score += bonus
        class_name = (_normalize_text(await locator.get_attribute("class")) or "").lower()
        if "login" in class_name or "submit" in class_name:
            score += 3
        return score

    async def _collect_locator_text_hints(self, locator, *, include_text: bool = False) -> list[str]:
        hints: list[str] = []
        for attr_name in ("placeholder", "name", "id", "type", "autocomplete", "class", "aria-label"):
            value = _normalize_text(await locator.get_attribute(attr_name))
            if value:
                hints.append(value)
        if include_text:
            try:
                text = _normalize_text(await locator.inner_text())
                if text:
                    hints.append(text)
            except Exception:  # noqa: BLE001
                pass
            try:
                value = _normalize_text(await locator.input_value())
                if value:
                    hints.append(value)
            except Exception:  # noqa: BLE001
                pass
        return hints

    async def _is_locator_visible(self, locator) -> bool:
        try:
            await locator.wait_for(state="visible", timeout=800)
            return True
        except Exception:  # noqa: BLE001
            return False

    async def _build_login_debug_message(self, page, exc: Exception) -> str:
        screenshot_path, html_path = await self._save_login_debug_artifacts(page)
        context_summaries = []
        for context in self._iter_login_contexts(page):
            context_summaries.append(await self._summarize_login_context(context))
        context_text = " | ".join(item for item in context_summaries if item)
        return (
            f"TopWMS 登录失败: {exc}. "
            f"当前URL: {page.url}. "
            f"调试截图: {screenshot_path}. "
            f"调试HTML: {html_path}. "
            f"页面输入概览: {context_text}"
        )

    async def _save_login_debug_artifacts(self, page) -> tuple[str, str]:
        debug_dir = Path(tempfile.gettempdir()) / "erp_stock_sync_debug"
        debug_dir.mkdir(parents=True, exist_ok=True)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        screenshot_path = debug_dir / f"topwms_login_{timestamp}.png"
        html_path = debug_dir / f"topwms_login_{timestamp}.html"
        try:
            await page.screenshot(path=str(screenshot_path), full_page=True)
        except Exception:  # noqa: BLE001
            screenshot_path.write_text("screenshot_failed", encoding="utf-8")
        try:
            html_content = await page.content()
            html_path.write_text(html_content, encoding="utf-8")
        except Exception:  # noqa: BLE001
            html_path.write_text("html_dump_failed", encoding="utf-8")
        return str(screenshot_path), str(html_path)

    async def _summarize_login_context(self, context) -> str:
        try:
            url = getattr(context, "url", "") or ""
        except Exception:  # noqa: BLE001
            url = ""
        input_summaries: list[str] = []
        inputs = context.locator("input")
        count = await inputs.count()
        for index in range(min(count, 6)):
            locator = inputs.nth(index)
            try:
                if not await self._is_locator_visible(locator):
                    continue
                attrs = await self._collect_locator_text_hints(locator)
                if attrs:
                    input_summaries.append("/".join(attrs[:3]))
            except Exception:  # noqa: BLE001
                continue
        summary = ", ".join(input_summaries) if input_summaries else "no-visible-input"
        return f"[{url or 'main'} -> {summary}]"
