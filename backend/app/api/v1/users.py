from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.auth import get_current_user, require_roles
from app.core.database import get_db
from app.models.user import User
from app.schemas.user_management import (
    UserChangePasswordPayload,
    UserCreatePayload,
    UserDataPermissionItem,
    UserDataPermissionListResponse,
    UserDataPermissionTreeNode,
    UserDataPermissionUpdatePayload,
    UserManageItem,
    UserManageListResponse,
    UserResetPasswordPayload,
    UserUpdatePayload,
)
from app.services.user_service import (
    change_current_user_password,
    create_manage_user,
    delete_manage_user,
    get_manage_user,
    get_user_role_codes,
    list_manage_users,
    reset_manage_user_password,
    update_manage_user,
)
from app.services.user_data_permission_service import (
    DataPermissionScope,
    build_user_data_permission_tree,
    list_user_data_permissions,
    replace_user_data_permissions,
)


router = APIRouter()
admin_user = require_roles("admin")


def _build_user_item(user: User) -> UserManageItem:
    return UserManageItem(
        id=user.id,
        username=user.username,
        real_name=user.real_name,
        email=user.email,
        phone=user.phone,
        status=user.status,
        roles=get_user_role_codes(user),
        created_at=user.created_at,
        updated_at=user.updated_at,
    )


def _build_data_permission_item(item) -> UserDataPermissionItem:
    return UserDataPermissionItem(
        id=item.id,
        country=item.country,
        erp_warehouse_region=item.erp_warehouse_region,
        erp_warehouse_address=item.erp_warehouse_address,
        product_code=item.product_code,
        color=item.color,
    )


@router.get("", response_model=UserManageListResponse)
def get_users(
    db: Session = Depends(get_db),
    _: User = Depends(admin_user),
):
    items = list_manage_users(db)
    return UserManageListResponse(items=[_build_user_item(item) for item in items])


@router.post("", response_model=UserManageItem, status_code=status.HTTP_201_CREATED)
def create_user(
    payload: UserCreatePayload,
    db: Session = Depends(get_db),
    _: User = Depends(admin_user),
):
    try:
        user = create_manage_user(db, payload)
    except ValueError as exc:
        detail = "创建账号失败"
        if str(exc) == "USERNAME_EXISTS":
            detail = "登录账号已存在"
        elif str(exc) == "INVALID_ROLE":
            detail = "角色无效"
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=detail) from exc
    return _build_user_item(user)


@router.get("/data-permission-tree", response_model=list[UserDataPermissionTreeNode])
def get_data_permission_tree(
    db: Session = Depends(get_db),
    _: User = Depends(admin_user),
):
    return build_user_data_permission_tree(db)


@router.get("/{user_id}/data-permissions", response_model=UserDataPermissionListResponse)
def get_user_data_permissions(
    user_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(admin_user),
):
    if get_manage_user(db, user_id) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    return UserDataPermissionListResponse(
        items=[_build_data_permission_item(item) for item in list_user_data_permissions(db, user_id)]
    )


@router.put("/{user_id}/data-permissions", response_model=UserDataPermissionListResponse)
def update_user_data_permissions(
    user_id: int,
    payload: UserDataPermissionUpdatePayload,
    db: Session = Depends(get_db),
    _: User = Depends(admin_user),
):
    if get_manage_user(db, user_id) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    items = replace_user_data_permissions(
        db,
        user_id=user_id,
        scopes=[
            DataPermissionScope(
                country=item.country,
                erp_warehouse_region=item.erp_warehouse_region,
                erp_warehouse_address=item.erp_warehouse_address,
                product_code=item.product_code,
                color=item.color,
            )
            for item in payload.items
        ],
    )
    return UserDataPermissionListResponse(items=[_build_data_permission_item(item) for item in items])


@router.put("/{user_id}", response_model=UserManageItem)
def update_user(
    user_id: int,
    payload: UserUpdatePayload,
    db: Session = Depends(get_db),
    current_user: User = Depends(admin_user),
):
    try:
        user = update_manage_user(db, user_id, payload, current_user_id=current_user.id)
    except ValueError as exc:
        detail = "更新账号失败"
        if str(exc) == "INVALID_ROLE":
            detail = "角色无效"
        elif str(exc) == "LAST_ADMIN_ROLE":
            detail = "系统至少要保留一个启用中的管理员账号"
        elif str(exc) == "LAST_ADMIN_STATUS":
            detail = "最后一个管理员账号不能被停用"
        elif str(exc) == "SELF_ROLE_CHANGE":
            detail = "管理员不能修改自己的角色"
        elif str(exc) == "SELF_DISABLE":
            detail = "管理员不能停用自己的账号"
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=detail) from exc
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="账号不存在")
    return _build_user_item(user)


@router.put("/{user_id}/reset-password", response_model=UserManageItem)
def reset_user_password(
    user_id: int,
    payload: UserResetPasswordPayload,
    db: Session = Depends(get_db),
    _: User = Depends(admin_user),
):
    user = reset_manage_user_password(db, user_id, payload)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="账号不存在")
    return _build_user_item(user)


@router.delete("/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_user(
    user_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(admin_user),
):
    try:
        deleted = delete_manage_user(db, user_id, current_user_id=current_user.id)
    except ValueError as exc:
        detail = "删除账号失败"
        if str(exc) == "SELF_DELETE":
            detail = "管理员不能删除自己的账号"
        elif str(exc) == "LAST_ADMIN_DELETE":
            detail = "最后一个启用中的管理员账号不能被删除"
        elif str(exc) == "USER_HAS_ORDERS":
            detail = "该账号已有订单记录，不能删除，请改为停用账号"
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=detail) from exc
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="账号不存在")


@router.put("/me/change-password", response_model=UserManageItem)
def change_password(
    payload: UserChangePasswordPayload,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        user = change_current_user_password(db, current_user.id, payload)
    except ValueError as exc:
        detail = "修改密码失败"
        if str(exc) == "INVALID_OLD_PASSWORD":
            detail = "旧密码不正确"
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=detail) from exc
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="账号不存在")
    return _build_user_item(user)
