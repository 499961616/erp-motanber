from datetime import date, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.auth import get_current_user, user_has_any_role
from app.core.database import get_db
from app.models.user import User
from app.schemas.dashboard import DashboardOverviewResponse
from app.services.dashboard_service import get_dashboard_overview


router = APIRouter()


@router.get("/overview", response_model=DashboardOverviewResponse)
def get_dashboard_overview_api(
    order_start_date: date | None = Query(default=None),
    order_end_date: date | None = Query(default=None),
    low_stock_threshold: int = Query(default=10, ge=1),
    low_stock_page: int = Query(default=1, ge=1),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    if order_start_date and order_end_date and order_start_date > order_end_date:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="开始日期不能大于结束日期")

    order_start_at = datetime.combine(order_start_date, datetime.min.time()) if order_start_date else None
    order_end_at = (
        datetime.combine(order_end_date, datetime.min.time()) + timedelta(days=1)
        if order_end_date
        else None
    )
    return get_dashboard_overview(
        db,
        order_start_at=order_start_at,
        order_end_at=order_end_at,
        submit_user_id=None if user_has_any_role(user, "admin", "purchaser") else user.id,
        inventory_operator_id=(
            user.id
            if user_has_any_role(user, "user") and not user_has_any_role(user, "admin", "purchaser")
            else None
        ),
        low_stock_threshold=low_stock_threshold,
        low_stock_page=low_stock_page,
        low_stock_page_size=10,
    )
