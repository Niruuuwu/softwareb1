from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables or .env."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    database_url: str = "postgresql+asyncpg://tracker:tracker@localhost:15432/tracker"
    api_key: str = "dev-secret-key"
    github_token: str = ""
    embedding_api_key: str = ""
    embedding_base_url: str = "https://api.openai.com/v1"
    embedding_model: str = "text-embedding-3-small"

    @field_validator("database_url", mode="after")
    @classmethod
    def normalize_asyncpg_url(cls, value: str) -> str:
        """Convert standard postgresql:// URLs (e.g. Neon) into asyncpg-compatible URLs."""
        if value.startswith("postgres://"):
            value = "postgresql+asyncpg://" + value[len("postgres://") :]
        elif value.startswith("postgresql://"):
            value = "postgresql+asyncpg://" + value[len("postgresql://") :]

        parts = urlsplit(value)
        if not parts.query:
            return value

        params: list[tuple[str, str]] = []
        for k, v in parse_qsl(parts.query, keep_blank_values=True):
            if k == "channel_binding":
                continue
            params.append(("ssl" if k == "sslmode" else k, v))
        return urlunsplit((parts.scheme, parts.netloc, parts.path, urlencode(params), parts.fragment))


settings = Settings()
