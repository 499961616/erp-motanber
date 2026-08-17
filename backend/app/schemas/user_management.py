from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class UserManageItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    real_name: str
    email: str | None = None
    phone: str | None = None
    status: int
    roles: list[str]
    created_at: datetime
    updated_at: datetime


class UserManageListResponse(BaseModel):
    items: list[UserManageItem]


class UserCreatePayload(BaseModel):
    username: str = Field(..., min_length=1, max_length=50)
    password: str = Field(..., min_length=6, max_length=72)
    real_name: str = Field(..., min_length=1, max_length=50)
    email: EmailStr | None = Field(None, max_length=100)
    phone: str | None = Field(None, max_length=30)
    role_code: str = Field(..., min_length=1, max_length=50)
    status: int = 1


class UserUpdatePayload(BaseModel):
    real_name: str = Field(..., min_length=1, max_length=50)
    email: EmailStr | None = Field(None, max_length=100)
    phone: str | None = Field(None, max_length=30)
    role_code: str = Field(..., min_length=1, max_length=50)
    status: int = 1


class UserResetPasswordPayload(BaseModel):
    password: str = Field(..., min_length=6, max_length=72)


class UserChangePasswordPayload(BaseModel):
    old_password: str = Field(..., min_length=1, max_length=72)
    new_password: str = Field(..., min_length=6, max_length=72)


class UserDataPermissionScope(BaseModel):
    country: str | None = Field(None, max_length=50)
    erp_warehouse_region: str | None = Field(None, max_length=100)
    erp_warehouse_address: str | None = Field(None, max_length=120)
    product_code: str | None = Field(None, max_length=100)
    color: str | None = Field(None, max_length=50)


class UserDataPermissionItem(UserDataPermissionScope):
    id: int


class UserDataPermissionListResponse(BaseModel):
    items: list[UserDataPermissionItem]


class UserDataPermissionUpdatePayload(BaseModel):
    items: list[UserDataPermissionScope] = Field(default_factory=list)


class UserDataPermissionTreeNode(BaseModel):
    id: str
    label: str
    permission: UserDataPermissionScope
    children: list["UserDataPermissionTreeNode"] = Field(default_factory=list)


UserDataPermissionTreeNode.model_rebuild()
