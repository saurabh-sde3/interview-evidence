from functools import lru_cache
from typing import Literal

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings, read from IE_* environment variables or a local .env file."""

    model_config = SettingsConfigDict(env_prefix="IE_", env_file=".env", extra="ignore")

    environment: Literal["local", "test", "production"] = "local"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    # Secret because the URL holds a password, which must not show up in logs or tracebacks.
    database_url: SecretStr = SecretStr(
        "postgresql+psycopg://interview:interview@localhost:5432/interview_evidence"
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()
