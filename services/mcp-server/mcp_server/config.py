from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


def _find_env_file() -> Path | None:
    for folder in Path(__file__).resolve().parents:
        candidate = folder / ".env"
        if candidate.is_file():
            return candidate
    return None


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file_encoding="utf-8-sig", extra="ignore")

    commerce_api_url: str = "http://127.0.0.1:8000"
    mcp_host: str = "127.0.0.1"
    mcp_port: int = 8001
    mcp_approval: Literal["auto", "required", "off"] = "auto"
    mcp_allowed_hosts: str = ""


@lru_cache
def get_settings() -> Settings:
    return Settings(_env_file=_find_env_file())
