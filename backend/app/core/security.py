from datetime import datetime, timedelta, timezone

from jose import jwt
from passlib.context import CryptContext

from app.core.config import settings
from app.schemas.auth import TokenPayload


password_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def _truncate_password(password: str) -> bytes:
    # bcrypt 只处理前 72 字节，先按 UTF-8 编码再显式截断，避免超长导致的静默截断/异常。
    return password.encode("utf-8")[:72]


def verify_password(plain_password: str, hashed_password: str) -> bool:
    try:
        return password_context.verify(_truncate_password(plain_password), hashed_password)
    except Exception:
        return False


def get_password_hash(password: str) -> str:
    return password_context.hash(_truncate_password(password))


def create_jwt_token(payload: TokenPayload) -> str:
    expire_at = datetime.now(timezone.utc) + timedelta(minutes=settings.jwt_expire_minutes)
    token_data = {
        "sub": str(payload.user_id),
        "username": payload.username,
        "exp": expire_at
    }
    return jwt.encode(token_data, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)
