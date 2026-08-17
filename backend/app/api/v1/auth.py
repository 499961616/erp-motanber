import threading
import time

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.schemas.auth import LoginRequest, LoginResponse, TokenPayload, UserProfile
from app.services.auth_service import authenticate_user, create_access_token


router = APIRouter()


# 进程内登录失败限流：{username: (fail_count, first_fail_time)}
_MAX_FAIL_COUNT = 5
_LOCK_SECONDS = 5 * 60
_login_attempts: dict[str, tuple[int, float]] = {}
_login_attempts_lock = threading.Lock()


def _check_login_locked(username: str) -> None:
    now = time.time()
    with _login_attempts_lock:
        record = _login_attempts.get(username)
        if record is None:
            return
        fail_count, first_fail_time = record
        if fail_count >= _MAX_FAIL_COUNT:
            if now - first_fail_time < _LOCK_SECONDS:
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail="登录失败次数过多，请稍后再试"
                )
            # 锁定时间已过，重置记录
            _login_attempts.pop(username, None)


def _register_login_failure(username: str) -> None:
    now = time.time()
    with _login_attempts_lock:
        record = _login_attempts.get(username)
        if record is None or now - record[1] >= _LOCK_SECONDS:
            _login_attempts[username] = (1, now)
        else:
            _login_attempts[username] = (record[0] + 1, record[1])


def _clear_login_failure(username: str) -> None:
    with _login_attempts_lock:
        _login_attempts.pop(username, None)


@router.post("/login", response_model=LoginResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    _check_login_locked(payload.username)

    user = authenticate_user(db, payload.username, payload.password)
    if user is None:
        _register_login_failure(payload.username)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="用户名或密码错误"
        )

    _clear_login_failure(payload.username)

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
