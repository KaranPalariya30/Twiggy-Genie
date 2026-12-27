from decimal import Decimal
from functools import lru_cache
from pathlib import Path

from pydantic import Field, SecretStr, field_validator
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

    app_env: str = "production"  # fail closed if APP_ENV is not set
    database_url: SecretStr
    jwt_secret: SecretStr
    access_token_expire_minutes: int = Field(default=60, gt=0)

    simulator_step_seconds: int = Field(default=60, gt=0)
    confirmation_ttl_seconds: int = Field(default=300, gt=0)
    delivery_fee: Decimal = Field(default=Decimal("0"), ge=0)
    extra_confirmation_above: Decimal = Field(default=Decimal("2000"), gt=0)
    delivery_speed_kmph: float = Field(default=25, gt=0)
    road_distance_factor: float = Field(default=1.3, ge=1)
    enforce_opening_hours: bool = False  # is_open is always enforced

    @field_validator("database_url", mode="before")
    @classmethod
    def use_psycopg(cls, value: str) -> str:
        for prefix in ("postgres://", "postgresql://"):
            if str(value).startswith(prefix):
                return "postgresql+psycopg://" + str(value)[len(prefix):]
        return value

    @field_validator("jwt_secret")
    @classmethod
    def strong_secret(cls, value: SecretStr) -> SecretStr:
        secret = value.get_secret_value()
        if len(secret) < 32 or secret.lower().startswith(("change", "replace")):
            raise ValueError("JWT_SECRET must be a random string of at least 32 characters")
        return value

    @property
    def eval_endpoint_enabled(self) -> bool:
        return self.app_env in {"development", "evaluation"}


@lru_cache
def get_settings() -> Settings:
    return Settings(_env_file=_find_env_file())

def cors_origins() -> list[str]:
    """Browser origins allowed to call the API (CORS_ORIGINS, comma separated)."""

    class _Cors(BaseSettings):
        model_config = SettingsConfigDict(env_file_encoding="utf-8-sig", extra="ignore")
        cors_origins: str = "http://localhost:5173"

    value = _Cors(_env_file=_find_env_file()).cors_origins
    return [origin.strip() for origin in value.split(",") if origin.strip()]
