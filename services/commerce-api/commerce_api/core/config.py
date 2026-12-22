from functools import lru_cache
from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


def _find_env_file() -> Path | None:
    """Return the nearest .env above this file, whatever folder we are started from."""
    for folder in Path(__file__).resolve().parents:
        candidate = folder / ".env"
        if candidate.is_file():
            return candidate
    return None


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file_encoding="utf-8-sig", extra="ignore")

    app_env: str = "development"
    database_url: SecretStr


@lru_cache
def get_settings() -> Settings:
    return Settings(_env_file=_find_env_file())