from pydantic import BaseModel, Field


class LoginRequest(BaseModel):
    username: str = Field(..., min_length=1, max_length=50)
    password: str = Field(..., min_length=1, max_length=128)


class TokenPayload(BaseModel):
    user_id: int
    username: str


class UserProfile(BaseModel):
    id: int
    username: str
    real_name: str
    status: int
    roles: list[str]


class LoginResponse(BaseModel):
    access_token: str
    token_type: str
    user: UserProfile
