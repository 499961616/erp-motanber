from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.core.security import get_password_hash, verify_password
from app.models.order import Order
from app.models.role import Role
from app.models.user import User
from app.models.user_role import UserRole
from app.schemas.user_management import (
    UserChangePasswordPayload,
    UserCreatePayload,
    UserResetPasswordPayload,
    UserUpdatePayload,
)


MANAGEABLE_ROLE_CODES = {"user", "purchaser", "admin"}


def _get_role_or_error(db: Session, role_code: str) -> Role:
    role = db.query(Role).filter(Role.role_code == role_code, Role.status == 1).first()
    if role is None or role.role_code not in MANAGEABLE_ROLE_CODES:
        raise ValueError("INVALID_ROLE")
    return role


def _query_users(db: Session):
    return (
        db.query(User)
        .options(joinedload(User.user_roles).joinedload(UserRole.role))
        .order_by(User.created_at.desc(), User.id.desc())
    )


def list_manage_users(db: Session) -> list[User]:
    return _query_users(db).all()


def get_manage_user(db: Session, user_id: int) -> User | None:
    return _query_users(db).filter(User.id == user_id).first()


def get_user_role_codes(user: User) -> list[str]:
    return [
        user_role.role.role_code
        for user_role in user.user_roles
        if user_role.role is not None
    ]


def _get_user_role_codes_by_id(db: Session, user_id: int) -> list[str]:
    return [
        role_code
        for (role_code,) in (
            db.query(Role.role_code)
            .join(UserRole, UserRole.role_id == Role.id)
            .filter(UserRole.user_id == user_id)
            .all()
        )
    ]


def _replace_user_roles(db: Session, user: User, role: Role) -> None:
    db.query(UserRole).filter(UserRole.user_id == user.id).delete()
    db.flush()
    db.add(UserRole(user_id=user.id, role_id=role.id))


def _count_active_admin_users(db: Session) -> int:
    return (
        db.query(User)
        .join(UserRole, UserRole.user_id == User.id)
        .join(Role, Role.id == UserRole.role_id)
        .filter(User.status == 1, Role.role_code == "admin", Role.status == 1)
        .count()
    )


def create_manage_user(db: Session, payload: UserCreatePayload) -> User:
    existing = db.query(User).filter(User.username == payload.username.strip()).first()
    if existing is not None:
        raise ValueError("USERNAME_EXISTS")

    role = _get_role_or_error(db, payload.role_code)
    user = User(
        username=payload.username.strip(),
        password_hash=get_password_hash(payload.password),
        real_name=payload.real_name.strip(),
        email=payload.email.strip() if payload.email else None,
        phone=payload.phone.strip() if payload.phone else None,
        status=payload.status,
    )
    db.add(user)
    db.flush()
    db.add(UserRole(user_id=user.id, role_id=role.id))
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ValueError("USERNAME_EXISTS") from exc
    return get_manage_user(db, user.id)


def update_manage_user(
    db: Session,
    user_id: int,
    payload: UserUpdatePayload,
    *,
    current_user_id: int | None = None,
) -> User | None:
    user = db.query(User).filter(User.id == user_id).first()
    if user is None:
        return None

    if current_user_id is not None and user.id == current_user_id:
        if payload.role_code != "admin":
            raise ValueError("SELF_ROLE_CHANGE")
        if payload.status != 1:
            raise ValueError("SELF_DISABLE")

    current_roles = _get_user_role_codes_by_id(db, user_id)
    is_current_admin = "admin" in current_roles
    active_admin_count = _count_active_admin_users(db)
    if is_current_admin and active_admin_count <= 1:
        if payload.role_code != "admin":
            raise ValueError("LAST_ADMIN_ROLE")
        if payload.status != 1:
            raise ValueError("LAST_ADMIN_STATUS")

    role = _get_role_or_error(db, payload.role_code)
    user.real_name = payload.real_name.strip()
    user.email = payload.email.strip() if payload.email else None
    user.phone = payload.phone.strip() if payload.phone else None
    user.status = payload.status
    user.updated_at = func.now()

    _replace_user_roles(db, user, role)
    db.commit()
    return get_manage_user(db, user_id)


def reset_manage_user_password(db: Session, user_id: int, payload: UserResetPasswordPayload) -> User | None:
    user = db.query(User).filter(User.id == user_id).first()
    if user is None:
        return None
    user.password_hash = get_password_hash(payload.password)
    db.commit()
    return get_manage_user(db, user_id)


def delete_manage_user(
    db: Session,
    user_id: int,
    *,
    current_user_id: int | None = None,
) -> bool:
    user = db.query(User).filter(User.id == user_id).first()
    if user is None:
        return False

    if current_user_id is not None and user.id == current_user_id:
        raise ValueError("SELF_DELETE")

    current_roles = get_user_role_codes(get_manage_user(db, user_id))
    if user.status == 1 and "admin" in current_roles and _count_active_admin_users(db) <= 1:
        raise ValueError("LAST_ADMIN_DELETE")

    order_count = db.query(Order).filter(Order.submit_user_id == user.id).count()
    if order_count > 0:
        raise ValueError("USER_HAS_ORDERS")

    db.query(UserRole).filter(UserRole.user_id == user.id).delete(synchronize_session=False)
    db.query(User).filter(User.id == user.id).delete(synchronize_session=False)
    db.commit()
    return True


def change_current_user_password(
    db: Session,
    current_user_id: int,
    payload: UserChangePasswordPayload,
) -> User | None:
    user = db.query(User).filter(User.id == current_user_id).first()
    if user is None:
        return None
    if not verify_password(payload.old_password, user.password_hash):
        raise ValueError("INVALID_OLD_PASSWORD")
    user.password_hash = get_password_hash(payload.new_password)
    db.commit()
    return get_manage_user(db, current_user_id)
