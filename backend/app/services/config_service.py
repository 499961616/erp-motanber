from sqlalchemy.orm import Session

from app.models.config_option import ConfigOption


def list_options_by_type(db: Session, config_type: str) -> list[ConfigOption]:
    return (
        db.query(ConfigOption)
        .filter(ConfigOption.config_type == config_type, ConfigOption.status == 1)
        .order_by(ConfigOption.sort_no.asc(), ConfigOption.id.asc())
        .all()
    )
