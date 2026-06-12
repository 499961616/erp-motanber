from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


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
    password: str = Field(..., min_length=6, max_length=128)
    real_name: str = Field(..., min_length=1, max_length=50)
    email: str | None = Field(None, max_length=100)
    phone: str | None = Field(None, max_length=30)
    role_code: str = Field(..., min_length=1, max_length=50)
    status: int = 1


class UserUpdatePayload(BaseModel):
    real_name: str = Field(..., min_length=1, max_length=50)
    email: str | None = Field(None, max_length=100)
    phone: str | None = Field(None, max_length=30)
    role_code: str = Field(..., min_length=1, max_length=50)
    status: int = 1


class UserResetPasswordPayload(BaseModel):
    password: str = Field(..., min_length=6, max_length=128)


class UserChangePasswordPayload(BaseModel):
    old_password: str = Field(..., min_length=1, max_length=128)
    new_password: str = Field(..., min_length=6, max_length=128)
