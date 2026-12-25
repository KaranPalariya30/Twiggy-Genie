from functools import lru_cache
from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


def _find_env_file() -> Path | None:
    for folder in Path(__file__).resolve().parents:
        candidate = folder / ".env"
        if candidate.is_file():
            return candidate
    return None


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file_encoding="utf-8-sig", extra="ignore")

    llm_base_url: str
    llm_api_key: SecretStr
    llm_model: str
    mcp_url: str = "http://127.0.0.1:8001/mcp"
    commerce_api_url: str = "http://127.0.0.1:8000"
    agent_port: int = 8002
    cors_origins: str = "http://localhost:5173"


@lru_cache
def get_settings() -> Settings:
    return Settings(_env_file=_find_env_file())
