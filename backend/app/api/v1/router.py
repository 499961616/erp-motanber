from fastapi import APIRouter

from app.api.v1 import auth, configs, dashboard, factory_preorders, health, inventory, notifications, orders, settings, system_settings, users


api_router = APIRouter()
api_router.include_router(health.router, tags=["health"])
api_router.include_router(auth.router, prefix="/auth", tags=["auth"])
api_router.include_router(dashboard.router, prefix="/dashboard", tags=["dashboard"])
api_router.include_router(configs.router, prefix="/configs", tags=["configs"])
api_router.include_router(settings.router, prefix="/settings", tags=["settings"])
api_router.include_router(system_settings.router, prefix="/system-settings", tags=["system-settings"])
api_router.include_router(inventory.router, prefix="/inventory", tags=["inventory"])
api_router.include_router(factory_preorders.router, prefix="/factory-preorders", tags=["factory-preorders"])
api_router.include_router(orders.router, prefix="/orders", tags=["orders"])
api_router.include_router(notifications.router, prefix="/notifications", tags=["notifications"])
api_router.include_router(users.router, prefix="/users", tags=["users"])
