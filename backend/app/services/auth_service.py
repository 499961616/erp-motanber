from sqlalchemy.orm import Session, joinedload

from app.core.security import create_jwt_token, verify_password
from app.models.user_role import UserRole
from app.models.user import User
from app.schemas.auth import TokenPayload


def authenticate_user(db: Session, username: str, password: str) -> User | None:
    user = (
        db.query(User)
        .options(joinedload(User.user_roles).joinedload(UserRole.role))
        .filter(User.username == username, User.status == 1)
        .first()
    )
    if user is None:
        return None
    if not verify_password(password, user.password_hash):
        return None
    return user


def create_access_token(payload: TokenPayload) -> str:
    return create_jwt_token(payload)
