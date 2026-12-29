from sqlalchemy import case
from sqlalchemy.orm import Session

from app.models.config_option import ConfigOption


def list_options_by_type(db: Session, config_type: str) -> list[ConfigOption]:
    return (
        db.query(ConfigOption)
        .filter(ConfigOption.config_type == config_type, ConfigOption.status == 1)
        .order_by(ConfigOption.sort_no.asc(), ConfigOption.id.asc())
        .all()
    )


def list_order_form_options(db: Session) -> dict[str, list[ConfigOption]]:
    groups = {key: [] for key in ("country_type", "warehouse_region", "product_line", "supplier")}
    # Match the database collation, including case-insensitive config types.
    group_key = case({key: key for key in groups}, value=ConfigOption.config_type)
    rows = (
        db.query(group_key, ConfigOption)
        .filter(ConfigOption.config_type.in_(list(groups)), ConfigOption.status == 1)
        .order_by(ConfigOption.sort_no.asc(), ConfigOption.id.asc())
    )
    for key, option in rows:
        groups[key].append(option)
    return groups
