from datetime import datetime, timedelta, timezone

from jose import jwt
from passlib.context import CryptContext

from app.core.config import settings
from app.schemas.auth import TokenPayload


password_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    if not hashed_password.startswith("$2"):
        return False
    return password_context.verify(plain_password, hashed_password)


def get_password_hash(password: str) -> str:
    return password_context.hash(password)


def create_jwt_token(payload: TokenPayload) -> str:
    expire_at = datetime.now(timezone.utc) + timedelta(minutes=settings.jwt_expire_minutes)
    token_data = {
        "sub": str(payload.user_id),
        "username": payload.username,
        "exp": expire_at
    }
    return jwt.encode(token_data, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)
