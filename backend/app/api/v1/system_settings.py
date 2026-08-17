from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.auth import get_current_user, require_roles
from app.core.database import get_db
from app.models.user import User
from app.schemas.system_settings import (
    CaptchaPlatformConfigItem,
    CaptchaPlatformConfigListResponse,
    CaptchaPlatformConfigPayload,
    ErpStockSyncConfigItem,
    ErpStockSyncConfigListResponse,
    ErpStockSyncConfigPayload,
    ErpStockSyncDetailListResponse,
    ErpStockSyncJobItem,
    ErpStockSyncJobListResponse,
    ErpStockSyncMappingItem,
    ErpStockSyncMappingListResponse,
    ErpStockSyncMappingPayload,
    ExpressApiConfigItem,
    ExpressApiConfigListResponse,
    ExpressApiConfigPayload,
    TransitSyncLogListResponse,
    TransitWarehouseConfigItem,
    TransitWarehouseConfigListResponse,
    TransitWarehouseConfigPayload,
)
from app.services.erp_stock_sync_scheduler import refresh_erp_stock_sync_jobs
from app.services.erp_stock_sync_service import (
    create_erp_stock_sync_config,
    create_erp_stock_sync_mapping,
    delete_erp_stock_sync_config,
    delete_erp_stock_sync_mapping,
    execute_erp_stock_sync,
    list_erp_stock_sync_configs,
    list_erp_stock_sync_job_details,
    list_erp_stock_sync_jobs,
    list_erp_stock_sync_mappings,
    update_erp_stock_sync_config,
    update_erp_stock_sync_mapping,
)
from app.services.system_settings_service import (
    BINGTOP_API_URL,
    BINGTOP_PROVIDER_CODE,
    BINGTOP_PROVIDER_NAME,
    MULUPOST_PROVIDER_CODE,
    MULUPOST_PROVIDER_NAME,
    create_captcha_platform_config,
    create_express_api_config,
    create_transit_warehouse_config,
    delete_captcha_platform_config,
    delete_express_api_config,
    delete_transit_warehouse_config,
    list_captcha_platform_configs,
    list_express_api_configs,
    list_transit_sync_logs,
    list_transit_warehouse_configs,
    serialize_transit_warehouse_config,
    update_captcha_platform_config,
    update_express_api_config,
    update_transit_warehouse_config,
)
from app.services.transit_warehouse_sync_scheduler import refresh_transit_warehouse_sync_jobs


router = APIRouter()
settings_user = require_roles("admin", "purchaser")


@router.get("/express-configs", response_model=ExpressApiConfigListResponse)
def get_express_configs(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
    keyword: str | None = Query(default=None),
    db: Session = Depends(get_db),
    _: User = Depends(settings_user),
):
    items, total = list_express_api_configs(db, page=page, page_size=page_size, keyword=keyword)
    return ExpressApiConfigListResponse(
        items=[ExpressApiConfigItem.model_validate(item) for item in items],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.post("/express-configs", response_model=ExpressApiConfigItem, status_code=status.HTTP_201_CREATED)
def create_express_config(
    payload: ExpressApiConfigPayload,
    db: Session = Depends(get_db),
    user: User = Depends(settings_user),
):
    try:
        item = create_express_api_config(db, payload=payload, operator_id=user.id)
    except ValueError as exc:
        if str(exc) == "EXPRESS_CONFIG_EXISTS":
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="该快递100配置已存在") from exc
        raise
    return ExpressApiConfigItem.model_validate(item)


@router.put("/express-configs/{config_id}", response_model=ExpressApiConfigItem)
def update_express_config(
    config_id: int,
    payload: ExpressApiConfigPayload,
    db: Session = Depends(get_db),
    user: User = Depends(settings_user),
):
    try:
        item = update_express_api_config(db, config_id=config_id, payload=payload, operator_id=user.id)
    except ValueError as exc:
        if str(exc) == "EXPRESS_CONFIG_EXISTS":
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="该快递100配置已存在") from exc
        raise
    if item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Express config not found")
    return ExpressApiConfigItem.model_validate(item)


@router.delete("/express-configs/{config_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_express_config(
    config_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(settings_user),
):
    deleted = delete_express_api_config(db, config_id)
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Express config not found")


@router.get("/captcha-platform-configs", response_model=CaptchaPlatformConfigListResponse)
def get_captcha_platform_configs(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
    keyword: str | None = Query(default=None),
    db: Session = Depends(get_db),
    _: User = Depends(settings_user),
):
    items, total = list_captcha_platform_configs(db, page=page, page_size=page_size, keyword=keyword)
    return CaptchaPlatformConfigListResponse(
        items=[CaptchaPlatformConfigItem.model_validate(item) for item in items],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.post("/captcha-platform-configs", response_model=CaptchaPlatformConfigItem, status_code=status.HTTP_201_CREATED)
def create_captcha_platform_config_api(
    payload: CaptchaPlatformConfigPayload,
    db: Session = Depends(get_db),
    user: User = Depends(settings_user),
):
    try:
        item = create_captcha_platform_config(db, payload=payload, operator_id=user.id)
    except ValueError as exc:
        if str(exc) == "CAPTCHA_PLATFORM_CONFIG_EXISTS":
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="该打码平台配置已存在") from exc
        raise
    return CaptchaPlatformConfigItem.model_validate(item)


@router.put("/captcha-platform-configs/{config_id}", response_model=CaptchaPlatformConfigItem)
def update_captcha_platform_config_api(
    config_id: int,
    payload: CaptchaPlatformConfigPayload,
    db: Session = Depends(get_db),
    user: User = Depends(settings_user),
):
    try:
        item = update_captcha_platform_config(db, config_id=config_id, payload=payload, operator_id=user.id)
    except ValueError as exc:
        if str(exc) == "CAPTCHA_PLATFORM_CONFIG_EXISTS":
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="该打码平台配置已存在") from exc
        raise
    if item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Captcha platform config not found")
    return CaptchaPlatformConfigItem.model_validate(item)


@router.delete("/captcha-platform-configs/{config_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_captcha_platform_config_api(
    config_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(settings_user),
):
    deleted = delete_captcha_platform_config(db, config_id)
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Captcha platform config not found")


@router.get("/transit-warehouse-configs", response_model=TransitWarehouseConfigListResponse)
def get_transit_warehouse_configs(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
    keyword: str | None = Query(default=None),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    items, total = list_transit_warehouse_configs(db, page=page, page_size=page_size, keyword=keyword)
    return TransitWarehouseConfigListResponse(
        items=[TransitWarehouseConfigItem.model_validate(serialize_transit_warehouse_config(item)) for item in items],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.post("/transit-warehouse-configs", response_model=TransitWarehouseConfigItem, status_code=status.HTTP_201_CREATED)
def create_transit_warehouse_config_api(
    payload: TransitWarehouseConfigPayload,
    db: Session = Depends(get_db),
    user: User = Depends(settings_user),
):
    try:
        item = create_transit_warehouse_config(db, payload=payload, operator_id=user.id)
    except ValueError as exc:
        if str(exc) == "TRANSIT_WAREHOUSE_CONFIG_EXISTS":
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Transit warehouse config already exists") from exc
        raise
    refresh_transit_warehouse_sync_jobs()
    return TransitWarehouseConfigItem.model_validate(serialize_transit_warehouse_config(item))


@router.put("/transit-warehouse-configs/{config_id}", response_model=TransitWarehouseConfigItem)
def update_transit_warehouse_config_api(
    config_id: int,
    payload: TransitWarehouseConfigPayload,
    db: Session = Depends(get_db),
    user: User = Depends(settings_user),
):
    try:
        item = update_transit_warehouse_config(db, config_id=config_id, payload=payload, operator_id=user.id)
    except ValueError as exc:
        if str(exc) == "TRANSIT_WAREHOUSE_CONFIG_EXISTS":
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Transit warehouse config already exists") from exc
        raise
    if item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Transit warehouse config not found")
    refresh_transit_warehouse_sync_jobs()
    return TransitWarehouseConfigItem.model_validate(serialize_transit_warehouse_config(item))


@router.delete("/transit-warehouse-configs/{config_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_transit_warehouse_config_api(
    config_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(settings_user),
):
    deleted = delete_transit_warehouse_config(db, config_id)
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Transit warehouse config not found")
    refresh_transit_warehouse_sync_jobs()


@router.get("/transit-sync-logs", response_model=TransitSyncLogListResponse)
def get_transit_sync_logs_api(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=200),
    keyword: str | None = Query(default=None),
    order_id: int | None = Query(default=None),
    db: Session = Depends(get_db),
    _: User = Depends(settings_user),
):
    items, total = list_transit_sync_logs(db, page=page, page_size=page_size, keyword=keyword, order_id=order_id)
    return TransitSyncLogListResponse(items=items, total=total, page=page, page_size=page_size)


@router.get("/erp-stock-configs", response_model=ErpStockSyncConfigListResponse)
def get_erp_stock_sync_configs(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
    keyword: str | None = Query(default=None),
    db: Session = Depends(get_db),
    _: User = Depends(settings_user),
):
    items, total = list_erp_stock_sync_configs(db, page=page, page_size=page_size, keyword=keyword)
    return ErpStockSyncConfigListResponse(items=items, total=total, page=page, page_size=page_size)


@router.post("/erp-stock-configs", response_model=ErpStockSyncConfigItem, status_code=status.HTTP_201_CREATED)
def create_erp_stock_sync_config_api(
    payload: ErpStockSyncConfigPayload,
    db: Session = Depends(get_db),
    user: User = Depends(settings_user),
):
    try:
        item = create_erp_stock_sync_config(db, payload=payload, operator_id=user.id)
    except ValueError as exc:
        if str(exc) == "ERP_STOCK_SYNC_CONFIG_EXISTS":
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="同一 ERP 下该账号配置已存在") from exc
        raise
    refresh_erp_stock_sync_jobs()
    return item


@router.put("/erp-stock-configs/{config_id}", response_model=ErpStockSyncConfigItem)
def update_erp_stock_sync_config_api(
    config_id: int,
    payload: ErpStockSyncConfigPayload,
    db: Session = Depends(get_db),
    user: User = Depends(settings_user),
):
    try:
        item = update_erp_stock_sync_config(db, config_id=config_id, payload=payload, operator_id=user.id)
    except ValueError as exc:
        if str(exc) == "ERP_STOCK_SYNC_CONFIG_EXISTS":
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="同一 ERP 下该账号配置已存在") from exc
        raise
    if item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="ERP config not found")
    refresh_erp_stock_sync_jobs()
    return item


@router.delete("/erp-stock-configs/{config_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_erp_stock_sync_config_api(
    config_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(settings_user),
):
    deleted = delete_erp_stock_sync_config(db, config_id)
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="ERP config not found")
    refresh_erp_stock_sync_jobs()


@router.get("/erp-stock-configs/{config_id}/mappings", response_model=ErpStockSyncMappingListResponse)
def get_erp_stock_sync_mappings(
    config_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(settings_user),
):
    items, total = list_erp_stock_sync_mappings(db, config_id)
    return ErpStockSyncMappingListResponse(items=items, total=total)


@router.post("/erp-stock-configs/{config_id}/mappings", response_model=ErpStockSyncMappingItem, status_code=status.HTTP_201_CREATED)
def create_erp_stock_sync_mapping_api(
    config_id: int,
    payload: ErpStockSyncMappingPayload,
    db: Session = Depends(get_db),
    _: User = Depends(settings_user),
):
    try:
        return create_erp_stock_sync_mapping(db, config_id=config_id, payload=payload)
    except ValueError as exc:
        if str(exc) == "ERP_STOCK_SYNC_CONFIG_NOT_FOUND":
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="ERP config not found") from exc
        if str(exc) == "ERP_STOCK_SYNC_MAPPING_EXISTS":
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="该外部仓区映射已存在") from exc
        raise


@router.put("/erp-stock-configs/{config_id}/mappings/{mapping_id}", response_model=ErpStockSyncMappingItem)
def update_erp_stock_sync_mapping_api(
    config_id: int,
    mapping_id: int,
    payload: ErpStockSyncMappingPayload,
    db: Session = Depends(get_db),
    _: User = Depends(settings_user),
):
    try:
        item = update_erp_stock_sync_mapping(db, config_id=config_id, mapping_id=mapping_id, payload=payload)
    except ValueError as exc:
        if str(exc) == "ERP_STOCK_SYNC_CONFIG_NOT_FOUND":
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="ERP config not found") from exc
        if str(exc) == "ERP_STOCK_SYNC_MAPPING_EXISTS":
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="该外部仓区映射已存在") from exc
        raise
    if item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="ERP mapping not found")
    return item


@router.delete("/erp-stock-configs/{config_id}/mappings/{mapping_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_erp_stock_sync_mapping_api(
    config_id: int,
    mapping_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(settings_user),
):
    deleted = delete_erp_stock_sync_mapping(db, config_id, mapping_id)
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="ERP mapping not found")


@router.post("/erp-stock-configs/{config_id}/sync", response_model=ErpStockSyncJobItem)
def trigger_erp_stock_sync_api(
    config_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(settings_user),
):
    try:
        return execute_erp_stock_sync(
            db,
            config_id=config_id,
            trigger_type="MANUAL",
            operator_id=user.id,
            operator_name=user.real_name or user.username,
        )
    except ValueError as exc:
        if str(exc) == "ERP_STOCK_SYNC_CONFIG_NOT_FOUND":
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="ERP config not found") from exc
        raise


@router.get("/erp-stock-sync-jobs", response_model=ErpStockSyncJobListResponse)
def get_erp_stock_sync_jobs_api(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
    config_id: int | None = Query(default=None),
    db: Session = Depends(get_db),
    _: User = Depends(settings_user),
):
    items, total = list_erp_stock_sync_jobs(db, page=page, page_size=page_size, config_id=config_id)
    return ErpStockSyncJobListResponse(items=items, total=total, page=page, page_size=page_size)


@router.get("/erp-stock-sync-jobs/{job_id}/details", response_model=ErpStockSyncDetailListResponse)
def get_erp_stock_sync_job_details_api(
    job_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(settings_user),
):
    return ErpStockSyncDetailListResponse(items=list_erp_stock_sync_job_details(db, job_id))
