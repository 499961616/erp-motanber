import warnings

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "logistics-system"
    app_env: str = "dev"
    db_host: str = "mysql"
    db_port: int = 3306
    db_name: str = "logistics_system"
    db_user: str = "root"
    db_password: str = "root123456"
    jwt_secret_key: str = "replace-this-in-production"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 720
    upload_dir: str = "uploads"
    logistics_query_mode: str = "mock"
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )

    @model_validator(mode="after")
    def _check_production_secrets(self) -> "Settings":
        if self.app_env not in {"dev", "development", "test"}:
            if self.jwt_secret_key == "replace-this-in-production":
                raise ValueError(
                    "jwt_secret_key 仍为默认值，生产/预发布环境必须设置安全的密钥"
                )
            if self.db_password == "root123456":
                warnings.warn(
                    "db_password 仍为默认值，生产/预发布环境建议修改数据库密码",
                    stacklevel=2,
                )
        return self

    @property
    def sqlalchemy_database_uri(self) -> str:
        return (
            f"mysql+pymysql://{self.db_user}:{self.db_password}"
            f"@{self.db_host}:{self.db_port}/{self.db_name}?charset=utf8mb4"
        )

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


settings = Settings()
