from io import BytesIO

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.core.auth import get_current_user, require_roles, user_has_any_role
from app.core.database import get_db
from app.models.user import User
from app.schemas.config import ConfigOptionItem
from app.schemas.inventory import (
    InventoryAdjustmentRequest,
    InventoryImportResponse,
    InventoryStockCreateRequest,
    InventoryStockItem,
    InventoryStockListResponse,
    InventoryStockUpdateRequest,
    InventoryTransactionItem,
    InventoryTransactionListResponse,
)
from app.services.inventory_service import (
    adjust_inventory_stock,
    build_inventory_import_template,
    create_inventory_stock,
    delete_inventory_stock,
    import_inventory_stocks,
    list_inventory_stocks,
    list_inventory_transactions,
    list_inventory_warehouse_regions,
    update_inventory_stock,
)


router = APIRouter()
inventory_user = require_roles("admin", "purchaser")


def _raise_inventory_error(error_key: str, *, creating: bool = False, updating: bool = False) -> None:
    if error_key == "PRODUCT_SKU_NOT_FOUND":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="SKU does not exist or is disabled")
    if error_key == "WAREHOUSE_NOT_FOUND":
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Warehouse region not found")
    if error_key == "WAREHOUSE_DISABLED":
        detail = "Warehouse region is disabled"
        if creating:
            detail = "Warehouse region is disabled and cannot be used for new inventory"
        if updating:
            detail = "Warehouse region is disabled and cannot be used for inventory updates"
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=detail)
    if error_key == "STOCK_ALREADY_EXISTS":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Inventory already exists for the same SKU, country, and warehouse region",
        )


@router.get("/warehouse-regions", response_model=list[ConfigOptionItem])
def get_inventory_warehouse_regions(
    db: Session = Depends(get_db),
    _: User = Depends(inventory_user),
):
    items = list_inventory_warehouse_regions(db)
    return [ConfigOptionItem.model_validate(item) for item in items]


@router.get("/import-template")
def download_inventory_import_template(
    db: Session = Depends(get_db),
    _: User = Depends(inventory_user),
):
    content = build_inventory_import_template(db)
    headers = {
        "Content-Disposition": 'attachment; filename="inventory-import-template.xlsx"',
    }
    return StreamingResponse(
        BytesIO(content),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers=headers,
    )


@router.post("/import", response_model=InventoryImportResponse)
async def import_inventory_stock_api(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    user: User = Depends(inventory_user),
):
    content = await file.read()
    try:
        result = import_inventory_stocks(
            db,
            file_name=file.filename or "",
            content=content,
            operator_id=user.id,
            operator_name=user.real_name or user.username,
        )
    except ValueError as exc:
        error_key = str(exc)
        if error_key == "UNSUPPORTED_IMPORT_FILE":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Only .xlsx and .csv files are supported",
            ) from exc
        if error_key == "INVALID_IMPORT_FILE":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="The import file could not be parsed",
            ) from exc
        raise

    return InventoryImportResponse(
        created_count=result.created_count,
        skipped_count=result.skipped_count,
        total_count=result.total_count,
    )


@router.get("/stocks", response_model=InventoryStockListResponse)
def get_inventory_stocks(
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=100),
    keyword: str | None = Query(None),
    product_name: str | None = Query(None),
    product_code: str | None = Query(None),
    color: str | None = Query(None),
    country: str | None = Query(None),
    warehouse_region: str | None = Query(None),
    low_stock_threshold: int | None = Query(None, ge=0),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    if not user_has_any_role(user, "admin", "purchaser", "user"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Permission denied")

    items, total = list_inventory_stocks(
        db,
        page=page,
        page_size=page_size,
        keyword=keyword,
        product_name=product_name,
        product_code=product_code,
        color=color,
        country=country,
        warehouse_region=warehouse_region,
        low_stock_threshold=low_stock_threshold,
    )
    return InventoryStockListResponse(items=items, total=total, page=page, page_size=page_size)


@router.post("/stocks", response_model=InventoryStockItem, status_code=status.HTTP_201_CREATED)
def create_inventory_stock_api(
    payload: InventoryStockCreateRequest,
    db: Session = Depends(get_db),
    user: User = Depends(inventory_user),
):
    try:
        return create_inventory_stock(
            db,
            payload=payload,
            operator_id=user.id,
            operator_name=user.real_name or user.username,
        )
    except ValueError as exc:
        _raise_inventory_error(str(exc), creating=True)
        raise


@router.put("/stocks/{stock_id}", response_model=InventoryStockItem)
def update_inventory_stock_api(
    stock_id: int,
    payload: InventoryStockUpdateRequest,
    db: Session = Depends(get_db),
    _: User = Depends(inventory_user),
):
    try:
        item = update_inventory_stock(db, stock_id=stock_id, payload=payload)
    except ValueError as exc:
        _raise_inventory_error(str(exc), updating=True)
        raise
    if item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Inventory stock not found")
    return item


@router.delete("/stocks/{stock_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_inventory_stock_api(
    stock_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(inventory_user),
):
    deleted = delete_inventory_stock(db, stock_id)
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Inventory stock not found")


@router.post("/stocks/{stock_id}/adjustments", response_model=InventoryStockItem)
def adjust_inventory_stock_api(
    stock_id: int,
    payload: InventoryAdjustmentRequest,
    db: Session = Depends(get_db),
    user: User = Depends(inventory_user),
):
    try:
        item = adjust_inventory_stock(
            db,
            stock_id=stock_id,
            payload=payload,
            operator_id=user.id,
            operator_name=user.real_name or user.username,
        )
    except ValueError as exc:
        error_key = str(exc)
        if error_key == "INVALID_CHANGE_TYPE":
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Unsupported inventory change type") from exc
        if error_key == "INSUFFICIENT_STOCK":
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Inventory cannot go below 0") from exc
        if error_key == "WAREHOUSE_DISABLED":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Warehouse region is disabled and inventory cannot be adjusted",
            ) from exc
        raise
    if item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Inventory stock not found")
    return item


@router.get("/stocks/{stock_id}/transactions", response_model=InventoryTransactionListResponse)
def get_inventory_transactions(
    stock_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(inventory_user),
):
    items = list_inventory_transactions(db, stock_id)
    return InventoryTransactionListResponse(
        items=[InventoryTransactionItem.model_validate(item) for item in items]
    )
