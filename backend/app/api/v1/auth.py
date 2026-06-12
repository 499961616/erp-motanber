from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.schemas.auth import LoginRequest, LoginResponse, TokenPayload, UserProfile
from app.services.auth_service import authenticate_user, create_access_token


router = APIRouter()


@router.post("/login", response_model=LoginResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    user = authenticate_user(db, payload.username, payload.password)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="用户名或密码错误"
        )

    token_payload = TokenPayload(user_id=user.id, username=user.username)
    access_token = create_access_token(token_payload)

    roles = [user_role.role.role_code for user_role in user.user_roles if user_role.role]
    profile = UserProfile(
        id=user.id,
        username=user.username,
        real_name=user.real_name,
        status=user.status,
        roles=roles
    )

    return LoginResponse(access_token=access_token, token_type="bearer", user=profile)
