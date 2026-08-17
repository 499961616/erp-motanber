from io import BytesIO

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.core.auth import require_roles
from app.core.database import get_db
from app.models.user import User
from app.schemas.settings import (
    ConfigOptionManageItem,
    ConfigOptionManageListResponse,
    ConfigOptionManagePayload,
    ProductCatalogImageUploadResponse,
    ProductCatalogImportResponse,
    ProductCatalogManageItem,
    ProductCatalogManageListResponse,
    ProductCatalogManagePayload,
    ShippingCompanyImportResponse,
    ShippingCompanyManageItem,
    ShippingCompanyManageListResponse,
    ShippingCompanyManagePayload,
)
from app.services.file_service import save_product_catalog_image
from app.services.shipping_company_service import (
    create_shipping_company,
    delete_shipping_company,
    import_shipping_companies,
    list_all_shipping_companies,
    update_shipping_company,
)
from app.services.settings_service import (
    build_product_catalog_groups,
    build_product_catalog_import_template,
    create_config_option,
    create_product_catalog_item,
    delete_config_option,
    delete_product_catalog_item,
    import_product_catalog_items,
    list_all_config_options,
    list_all_product_catalog_items,
    update_config_option,
    update_product_catalog_item,
)


router = APIRouter()
ALLOWED_CONFIG_TYPES = {"country_type", "warehouse_region", "supplier"}
settings_user = require_roles("admin", "purchaser")


def _ensure_config_type(config_type: str) -> str:
    if config_type not in ALLOWED_CONFIG_TYPES:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Unsupported config type")
    return config_type


def _build_product_catalog_response_item(db: Session, item_id: int) -> ProductCatalogManageItem:
    items = list_all_product_catalog_items(db)
    groups = build_product_catalog_groups(items)
    target = next(
        (item for item in groups if item["id"] == item_id),
        None,
    )
    if target is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product catalog item not found")
    return ProductCatalogManageItem.model_validate(target)


@router.get("/config-options/{config_type}", response_model=ConfigOptionManageListResponse)
def get_manage_config_options(
    config_type: str,
    db: Session = Depends(get_db),
    _: User = Depends(settings_user),
):
    config_type = _ensure_config_type(config_type)
    items = list_all_config_options(db, config_type)
    return ConfigOptionManageListResponse(items=[ConfigOptionManageItem.model_validate(item) for item in items])


@router.post("/config-options/{config_type}", response_model=ConfigOptionManageItem, status_code=status.HTTP_201_CREATED)
def create_manage_config_option(
    config_type: str,
    payload: ConfigOptionManagePayload,
    db: Session = Depends(get_db),
    user: User = Depends(settings_user),
):
    config_type = _ensure_config_type(config_type)
    if config_type == "warehouse_region" and not (payload.country_value or "").strip():
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="ERP 仓库地区必须选择国家")
    item = create_config_option(db, config_type=config_type, payload=payload, operator_id=user.id)
    return ConfigOptionManageItem.model_validate(item)


@router.put("/config-options/{config_type}/{option_id}", response_model=ConfigOptionManageItem)
def update_manage_config_option(
    config_type: str,
    option_id: int,
    payload: ConfigOptionManagePayload,
    db: Session = Depends(get_db),
    user: User = Depends(settings_user),
):
    config_type = _ensure_config_type(config_type)
    if config_type == "warehouse_region" and not (payload.country_value or "").strip():
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="ERP 仓库地区必须选择国家")
    item = update_config_option(db, config_type=config_type, option_id=option_id, payload=payload, operator_id=user.id)
    if item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Config option not found")
    return ConfigOptionManageItem.model_validate(item)


@router.delete("/config-options/{config_type}/{option_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_manage_config_option(
    config_type: str,
    option_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(settings_user),
):
    config_type = _ensure_config_type(config_type)
    try:
        deleted = delete_config_option(db, config_type=config_type, option_id=option_id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Config option not found")


@router.get("/shipping-companies", response_model=ShippingCompanyManageListResponse)
def get_manage_shipping_companies(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
    keyword: str | None = Query(default=None),
    db: Session = Depends(get_db),
    _: User = Depends(settings_user),
):
    items, total = list_all_shipping_companies(db, page=page, page_size=page_size, keyword=keyword)
    return ShippingCompanyManageListResponse(
        items=[ShippingCompanyManageItem.model_validate(item) for item in items],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.post("/shipping-companies", response_model=ShippingCompanyManageItem, status_code=status.HTTP_201_CREATED)
def create_manage_shipping_company(
    payload: ShippingCompanyManagePayload,
    db: Session = Depends(get_db),
    user: User = Depends(settings_user),
):
    try:
        item = create_shipping_company(db, payload=payload, operator_id=user.id)
    except ValueError as exc:
        if str(exc) == "SHIPPING_COMPANY_CODE_EXISTS":
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="快递公司编码已存在") from exc
        raise
    return ShippingCompanyManageItem.model_validate(item)


@router.put("/shipping-companies/{company_id}", response_model=ShippingCompanyManageItem)
def update_manage_shipping_company(
    company_id: int,
    payload: ShippingCompanyManagePayload,
    db: Session = Depends(get_db),
    user: User = Depends(settings_user),
):
    try:
        item = update_shipping_company(db, company_id=company_id, payload=payload, operator_id=user.id)
    except ValueError as exc:
        if str(exc) == "SHIPPING_COMPANY_CODE_EXISTS":
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="快递公司编码已存在") from exc
        raise
    if item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="快递公司不存在")
    return ShippingCompanyManageItem.model_validate(item)


@router.delete("/shipping-companies/{company_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_manage_shipping_company(
    company_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(settings_user),
):
    try:
        deleted = delete_shipping_company(db, company_id=company_id)
    except ValueError as exc:
        if str(exc) == "SHIPPING_COMPANY_IN_USE":
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="已有物流单号引用该快递公司，无法删除") from exc
        raise
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="快递公司不存在")


@router.post("/shipping-companies/import", response_model=ShippingCompanyImportResponse)
async def import_manage_shipping_companies(
    file: UploadFile = File(...),
    overwrite_existing: bool = Form(True),
    db: Session = Depends(get_db),
    user: User = Depends(settings_user),
):
    content = await file.read()
    try:
        result = import_shipping_companies(
            db,
            file_name=file.filename or "",
            content=content,
            operator_id=user.id,
            overwrite_existing=overwrite_existing,
        )
    except ValueError as exc:
        if str(exc) == "UNSUPPORTED_IMPORT_FILE":
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="仅支持导入 .xlsx 或 .csv 文件") from exc
        if str(exc) == "INVALID_IMPORT_FILE":
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="导入文件无法解析，请检查表格格式") from exc
        raise
    return ShippingCompanyImportResponse(
        created_count=result.created_count,
        updated_count=result.updated_count,
        skipped_count=result.skipped_count,
        total_count=result.total_count,
    )


@router.get("/product-catalog", response_model=ProductCatalogManageListResponse)
def get_manage_product_catalog(
    db: Session = Depends(get_db),
    _: User = Depends(settings_user),
):
    items = list_all_product_catalog_items(db)
    groups = build_product_catalog_groups(items)
    return ProductCatalogManageListResponse(
        items=[ProductCatalogManageItem.model_validate(item) for item in groups]
    )


@router.post("/product-catalog/upload-image", response_model=ProductCatalogImageUploadResponse)
def upload_product_catalog_image(
    file: UploadFile = File(...),
    _: User = Depends(settings_user),
):
    try:
        image_url = save_product_catalog_image(file)
    except ValueError as exc:
        error_key = str(exc)
        if error_key == "PRODUCT_IMAGE_SIZE_EXCEEDED":
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="产品图大小不能超过 5MB") from exc
        if error_key == "PRODUCT_IMAGE_INVALID":
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="请上传有效的图片文件") from exc
        raise
    return ProductCatalogImageUploadResponse(image_url=image_url)


@router.post("/product-catalog/import", response_model=ProductCatalogImportResponse)
async def import_manage_product_catalog(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    _: User = Depends(settings_user),
):
    content = await file.read()
    try:
        result = import_product_catalog_items(
            db,
            file_name=file.filename or "",
            content=content,
        )
    except ValueError as exc:
        if str(exc) == "UNSUPPORTED_IMPORT_FILE":
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="仅支持导入 .xlsx 或 .csv 文件") from exc
        if str(exc) == "INVALID_IMPORT_FILE":
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="导入文件无法解析，请检查表格格式") from exc
        raise
    return ProductCatalogImportResponse(
        created_count=result.created_count,
        updated_count=result.updated_count,
        skipped_count=result.skipped_count,
        total_count=result.total_count,
    )


@router.get("/product-catalog/import-template")
def download_product_catalog_import_template(
    _: User = Depends(settings_user),
):
    content = build_product_catalog_import_template()
    headers = {
        "Content-Disposition": 'attachment; filename="product-catalog-import-template.xlsx"'
    }
    return StreamingResponse(
        BytesIO(content),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers=headers,
    )


@router.post("/product-catalog", response_model=ProductCatalogManageItem, status_code=status.HTTP_201_CREATED)
def create_manage_product_catalog(
    payload: ProductCatalogManagePayload,
    db: Session = Depends(get_db),
    _: User = Depends(settings_user),
):
    item = create_product_catalog_item(db, payload)
    return _build_product_catalog_response_item(db, item.id)


@router.put("/product-catalog/{item_id}", response_model=ProductCatalogManageItem)
def update_manage_product_catalog(
    item_id: int,
    payload: ProductCatalogManagePayload,
    db: Session = Depends(get_db),
    _: User = Depends(settings_user),
):
    item = update_product_catalog_item(db, item_id=item_id, payload=payload)
    if item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product catalog item not found")
    return _build_product_catalog_response_item(db, item.id)


@router.delete("/product-catalog/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_manage_product_catalog(
    item_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(settings_user),
):
    try:
        deleted = delete_product_catalog_item(db, item_id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product catalog item not found")
