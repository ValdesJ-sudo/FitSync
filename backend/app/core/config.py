from functools import lru_cache
from pathlib import Path

from pydantic import AnyHttpUrl, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    supabase_url: AnyHttpUrl
    supabase_anon_key: SecretStr
    app_allowed_origins: str = (
        "http://localhost:4200,http://127.0.0.1:4200"
    )
    cookie_secure: bool = True
    refresh_cookie_max_age_seconds: int = 2_592_000


@lru_cache
def get_settings() -> Settings:
    return Settings()