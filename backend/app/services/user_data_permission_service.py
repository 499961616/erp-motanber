from dataclasses import dataclass

from sqlalchemy import and_, exists, func, or_
from sqlalchemy.orm import Query, Session, aliased

from app.models.inventory_stock import InventoryStock
from app.models.factory_preorder import FactoryPreorder, FactoryPreorderItem
from app.models.order import Order
from app.models.order_item import OrderItem
from app.models.product_catalog import ProductCatalog
from app.models.user import User
from app.models.user_data_permission import UserDataPermission


def _normalize_text(value) -> str:
    return str(value or "").strip()


def _normalize_lookup(value) -> str:
    return _normalize_text(value).replace(" ", "").lower()


def _normalized_sql_lookup(column):
    return func.lower(func.replace(func.coalesce(column, ""), " ", ""))


def _collated(column):
    return column.collate("utf8mb4_general_ci")


def user_has_full_data_access(user: User) -> bool:
    return any(
        user_role.role is not None and user_role.role.role_code in {"admin", "purchaser"}
        for user_role in user.user_roles
    )


@dataclass(frozen=True)
class DataPermissionScope:
    country: str | None = None
    erp_warehouse_region: str | None = None
    erp_warehouse_address: str | None = None
    product_code: str | None = None
    color: str | None = None


def _clean_scope_value(value: str | None) -> str | None:
    normalized = _normalize_text(value)
    return normalized or None


def _scope_from_permission(permission: UserDataPermission) -> DataPermissionScope:
    return DataPermissionScope(
        country=_clean_scope_value(permission.country),
        erp_warehouse_region=_clean_scope_value(permission.erp_warehouse_region),
        erp_warehouse_address=_clean_scope_value(permission.erp_warehouse_address),
        product_code=_clean_scope_value(permission.product_code),
        color=_clean_scope_value(permission.color),
    )


def list_user_data_permissions(db: Session, user_id: int) -> list[UserDataPermission]:
    return (
        db.query(UserDataPermission)
        .filter(UserDataPermission.user_id == user_id, UserDataPermission.status == 1)
        .order_by(
            UserDataPermission.country.asc(),
            UserDataPermission.erp_warehouse_region.asc(),
            UserDataPermission.erp_warehouse_address.asc(),
            UserDataPermission.product_code.asc(),
            UserDataPermission.color.asc(),
            UserDataPermission.id.asc(),
        )
        .all()
    )


def replace_user_data_permissions(
    db: Session,
    *,
    user_id: int,
    scopes: list[DataPermissionScope],
) -> list[UserDataPermission]:
    db.query(UserDataPermission).filter(UserDataPermission.user_id == user_id).delete(synchronize_session=False)

    seen: set[tuple[str | None, str | None, str | None, str | None, str | None]] = set()
    for scope in scopes:
        cleaned = DataPermissionScope(
            country=_clean_scope_value(scope.country),
            erp_warehouse_region=_clean_scope_value(scope.erp_warehouse_region),
            erp_warehouse_address=_clean_scope_value(scope.erp_warehouse_address),
            product_code=_clean_scope_value(scope.product_code),
            color=_clean_scope_value(scope.color),
        )
        key = (
            cleaned.country,
            cleaned.erp_warehouse_region,
            cleaned.erp_warehouse_address,
            cleaned.product_code,
            cleaned.color,
        )
        if key in seen:
            continue
        seen.add(key)
        db.add(
            UserDataPermission(
                user_id=user_id,
                country=cleaned.country,
                erp_warehouse_region=cleaned.erp_warehouse_region,
                erp_warehouse_address=cleaned.erp_warehouse_address,
                product_code=cleaned.product_code,
                color=cleaned.color,
                status=1,
            )
        )

    db.commit()
    return list_user_data_permissions(db, user_id)


def _scope_matches(
    scope: DataPermissionScope,
    *,
    country: str,
    erp_warehouse_region: str,
    erp_warehouse_address: str | None,
    product_code: str,
    color: str,
) -> bool:
    address = _normalize_text(erp_warehouse_address)
    return (
        (scope.country is None or scope.country == _normalize_text(country))
        and (scope.erp_warehouse_region is None or scope.erp_warehouse_region == _normalize_text(erp_warehouse_region))
        and (scope.erp_warehouse_address is None or scope.erp_warehouse_address == address)
        and (scope.product_code is None or _normalize_lookup(scope.product_code) == _normalize_lookup(product_code))
        and (scope.color is None or _normalize_lookup(scope.color) == _normalize_lookup(color))
    )


def user_can_access_sku(
    db: Session,
    user: User,
    *,
    country: str,
    erp_warehouse_region: str,
    erp_warehouse_address: str | None,
    product_code: str,
    color: str,
) -> bool:
    if user_has_full_data_access(user):
        return True
    return any(
        _scope_matches(
            _scope_from_permission(permission),
            country=country,
            erp_warehouse_region=erp_warehouse_region,
            erp_warehouse_address=erp_warehouse_address,
            product_code=product_code,
            color=color,
        )
        for permission in list_user_data_permissions(db, user.id)
    )


def user_can_access_factory_preorder(
    db: Session,
    user: User,
    preorder_id: int,
    *,
    country: str | None = None,
    requested_items=None,
) -> bool:
    if user_has_full_data_access(user):
        return True
    preorder = db.query(FactoryPreorder).filter(FactoryPreorder.id == preorder_id).first()
    if preorder is None:
        return False
    items = db.query(FactoryPreorderItem).filter(FactoryPreorderItem.preorder_id == preorder_id).all()
    visible_items = filter_factory_preorder_items_for_user(
        db,
        user,
        country=preorder.country or country,
        items=items,
    )
    if requested_items is None:
        return bool(visible_items)
    visible_keys = {
        (_normalize_lookup(item.product_code), _normalize_lookup(item.color))
        for item in visible_items
    }
    return all(
        (_normalize_lookup(item.product_code), _normalize_lookup(item.color)) in visible_keys
        for item in requested_items
    )


def filter_factory_preorder_items_for_user(
    db: Session,
    user: User,
    *,
    country: str | None,
    items,
):
    if user_has_full_data_access(user):
        return list(items)
    target_country = _normalize_text(country)
    permissions = [_scope_from_permission(row) for row in list_user_data_permissions(db, user.id)]
    return [
        item
        for item in items
        if any(
            (not target_country or scope.country is None or scope.country == target_country)
            and (scope.product_code is None or _normalize_lookup(scope.product_code) == _normalize_lookup(item.product_code))
            and (scope.color is None or _normalize_lookup(scope.color) == _normalize_lookup(item.color))
            for scope in permissions
        )
    ]


def apply_factory_preorder_visibility_filter(query: Query, user: User) -> Query:
    if user_has_full_data_access(user):
        return query
    item = aliased(FactoryPreorderItem)
    permission = aliased(UserDataPermission)
    return query.filter(
        exists().where(
            and_(
                item.preorder_id == FactoryPreorder.id,
                exists().where(
                    and_(
                        permission.user_id == user.id,
                        permission.status == 1,
                        or_(
                            FactoryPreorder.country.is_(None),
                            FactoryPreorder.country == "",
                            _permission_column_match(permission.country, FactoryPreorder.country),
                        ),
                        _permission_lookup_match(permission.product_code, item.product_code),
                        _permission_lookup_match(permission.color, item.color),
                    )
                ).correlate(FactoryPreorder, item),
            )
        ).correlate(FactoryPreorder)
    )


def filter_product_items_for_user(
    db: Session,
    user: User,
    items: list[ProductCatalog],
    *,
    country: str,
    warehouse_region: str,
    warehouse_address: str | None,
) -> list[ProductCatalog]:
    if user_has_full_data_access(user):
        return items
    permissions = [_scope_from_permission(permission) for permission in list_user_data_permissions(db, user.id)]
    if not permissions:
        return []
    return [
        item
        for item in items
        if any(
            _scope_matches(
                scope,
                country=country,
                erp_warehouse_region=warehouse_region,
                erp_warehouse_address=warehouse_address,
                product_code=item.product_code,
                color=item.color,
            )
            for scope in permissions
        )
    ]


def _permission_column_match(permission_column, target_column):
    permission_expr = _collated(permission_column)
    target_expr = _collated(target_column)
    return or_(permission_column.is_(None), permission_expr == "", permission_expr == target_expr)


def _permission_lookup_match(permission_column, target_column):
    permission_expr = _collated(permission_column)
    target_expr = _collated(target_column)
    return or_(
        permission_column.is_(None),
        permission_expr == "",
        _normalized_sql_lookup(permission_expr) == _normalized_sql_lookup(target_expr),
    )


def _permission_exists_for_order_item(user_id: int, order_item):
    permission = aliased(UserDataPermission)
    return exists().where(
        and_(
            permission.user_id == user_id,
            permission.status == 1,
            _permission_column_match(permission.country, Order.country),
            _permission_column_match(permission.erp_warehouse_region, Order.erp_warehouse_region),
            _permission_column_match(permission.erp_warehouse_address, func.coalesce(Order.erp_warehouse_address, "")),
            _permission_lookup_match(permission.product_code, order_item.product_code),
            _permission_lookup_match(permission.color, order_item.color),
        )
    ).correlate(Order, order_item)


def apply_order_visibility_filter(query: Query, user: User) -> Query:
    if user_has_full_data_access(user):
        return query
    order_item = aliased(OrderItem)
    return query.filter(
        or_(
            Order.submit_user_id == user.id,
            exists().where(
            and_(
                order_item.order_id == Order.id,
                _permission_exists_for_order_item(user.id, order_item),
            )
            ).correlate(Order),
        )
    )


def user_can_view_order(db: Session, user: User, order: Order, items: list[OrderItem] | None = None) -> bool:
    if user_has_full_data_access(user) or order.submit_user_id == user.id:
        return True
    order_items = items
    if order_items is None:
        order_items = db.query(OrderItem).filter(OrderItem.order_id == order.id).all()
    return any(
        user_can_access_sku(
            db,
            user,
            country=order.country,
            erp_warehouse_region=order.erp_warehouse_region,
            erp_warehouse_address=order.erp_warehouse_address,
            product_code=item.product_code,
            color=item.color,
        )
        for item in order_items
    )


def filter_order_items_for_user(db: Session, user: User, order: Order, items: list[OrderItem]) -> list[OrderItem]:
    if user_has_full_data_access(user) or order.submit_user_id == user.id:
        return items
    return [
        item
        for item in items
        if user_can_access_sku(
            db,
            user,
            country=order.country,
            erp_warehouse_region=order.erp_warehouse_region,
            erp_warehouse_address=order.erp_warehouse_address,
            product_code=item.product_code,
            color=item.color,
        )
    ]


def apply_inventory_visibility_filter(query: Query, user: User) -> Query:
    if user_has_full_data_access(user):
        return query
    permission = aliased(UserDataPermission)
    return query.filter(
        exists().where(
            and_(
                permission.user_id == user.id,
                permission.status == 1,
                _permission_column_match(permission.country, InventoryStock.country),
                _permission_column_match(permission.erp_warehouse_region, InventoryStock.warehouse_region),
                _permission_column_match(permission.erp_warehouse_address, InventoryStock.external_warehouse_name),
                _permission_lookup_match(permission.product_code, InventoryStock.product_code),
                _permission_lookup_match(permission.color, InventoryStock.color),
            )
        )
    )


def build_user_data_permission_tree(db: Session) -> list[dict]:
    rows = (
        db.query(
            InventoryStock.country,
            InventoryStock.warehouse_region,
            InventoryStock.external_warehouse_name,
            ProductCatalog.product_name,
            InventoryStock.product_code,
            InventoryStock.color,
        )
        .outerjoin(
            ProductCatalog,
            (_normalized_sql_lookup(ProductCatalog.product_code) == _normalized_sql_lookup(InventoryStock.product_code))
            & (_normalized_sql_lookup(ProductCatalog.color) == _normalized_sql_lookup(InventoryStock.color))
            & (ProductCatalog.status == 1),
        )
        .order_by(
            InventoryStock.country.asc(),
            InventoryStock.warehouse_region.asc(),
            InventoryStock.external_warehouse_name.asc(),
            ProductCatalog.product_name.asc(),
            InventoryStock.product_code.asc(),
            InventoryStock.color.asc(),
        )
        .all()
    )

    countries: dict[str, dict] = {}
    for country, region, address, product_name, product_code, color in rows:
        country_value = _normalize_text(country)
        region_value = _normalize_text(region)
        address_value = _normalize_text(address)
        product_code_value = _normalize_text(product_code)
        color_value = _normalize_text(color)
        if not country_value or not region_value or not address_value or not product_code_value or not color_value:
            continue

        country_node = countries.setdefault(
            country_value,
            {
                "id": f"country::{country_value}",
                "label": country_value,
                "permission": {"country": country_value},
                "children": {},
            },
        )
        region_node = country_node["children"].setdefault(
            region_value,
            {
                "id": f"region::{country_value}::{region_value}",
                "label": region_value,
                "permission": {"country": country_value, "erp_warehouse_region": region_value},
                "children": {},
            },
        )
        address_node = region_node["children"].setdefault(
            address_value,
            {
                "id": f"address::{country_value}::{region_value}::{address_value}",
                "label": address_value,
                "permission": {
                    "country": country_value,
                    "erp_warehouse_region": region_value,
                    "erp_warehouse_address": address_value,
                },
                "children": {},
            },
        )
        sku_id = f"sku::{country_value}::{region_value}::{address_value}::{product_code_value}::{color_value}"
        address_node["children"].setdefault(
            sku_id,
            {
                "id": sku_id,
                "label": f"{product_name or product_code_value} / {product_code_value} / {color_value}",
                "permission": {
                    "country": country_value,
                    "erp_warehouse_region": region_value,
                    "erp_warehouse_address": address_value,
                    "product_code": product_code_value,
                    "color": color_value,
                },
                "children": {},
            },
        )

    def materialize(node: dict) -> dict:
        children = [materialize(child) for child in node.get("children", {}).values()]
        return {
            "id": node["id"],
            "label": node["label"],
            "permission": node["permission"],
            "children": children,
        }

    return [materialize(node) for node in countries.values()]
