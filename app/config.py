from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables or .env."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    database_url: str = "postgresql+asyncpg://tracker:tracker@localhost:15432/tracker"
    api_key: str = "dev-secret-key"
    github_token: str = ""


settings = Settings()
