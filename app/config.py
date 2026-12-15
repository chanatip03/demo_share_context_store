from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "context-store-mcp"
    app_env: str = "development"
    host: str = "0.0.0.0"
    port: int = 8000
    database_url: str = "postgresql+asyncpg://context_user:context_password@localhost:5432/context_store"
    github_webhook_secret: str = ""
    plane_webhook_secret: str = ""
    mcp_bearer_token: str = ""
    auto_create_schema: bool = True
    log_level: str = "INFO"


settings = Settings()
# Render may provide postgres:// or postgresql://; async SQLAlchemy needs the asyncpg driver.
if settings.database_url.startswith("postgres://"):
    settings.database_url = settings.database_url.replace("postgres://", "postgresql+asyncpg://", 1)
elif settings.database_url.startswith("postgresql://"):
    settings.database_url = settings.database_url.replace("postgresql://", "postgresql+asyncpg://", 1)
