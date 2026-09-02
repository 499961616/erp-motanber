from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.api.v1.router import api_router
from app.core.config import settings
from app.core.database import SessionLocal
from app.services.factory_preorder_service import reconcile_factory_preorder_child_orders
from app.services.erp_stock_sync_scheduler import (
    start_erp_stock_sync_scheduler,
    stop_erp_stock_sync_scheduler,
)
from app.services.runtime_schema_service import ensure_runtime_schema
from app.services.transit_warehouse_sync_scheduler import (
    start_transit_warehouse_sync_scheduler,
    stop_transit_warehouse_sync_scheduler,
)
import app.models  # noqa: F401


Path(settings.upload_dir).mkdir(parents=True, exist_ok=True)

app = FastAPI(title=settings.app_name, version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def add_content_type_options_header(request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


@app.on_event("startup")
def on_startup():
    ensure_runtime_schema()
    db = SessionLocal()
    try:
        reconcile_factory_preorder_child_orders(db)
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
    start_erp_stock_sync_scheduler()
    start_transit_warehouse_sync_scheduler()


@app.on_event("shutdown")
def on_shutdown():
    stop_erp_stock_sync_scheduler()
    stop_transit_warehouse_sync_scheduler()


@app.get("/")
def root():
    return {"message": "logistics backend is running"}


@app.get("/health")
def health():
    return {"status": "ok", "service": settings.app_name}


app.include_router(api_router, prefix="/api/v1")
app.mount("/uploads", StaticFiles(directory=settings.upload_dir), name="uploads")
