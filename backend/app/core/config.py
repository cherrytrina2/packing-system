from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "Smart Container Loading System"
    api_prefix: str = "/api"
    database_url: str = "sqlite:///./smart_packing.db"
    redis_url: str = "redis://localhost:6379/0"
    upload_dir: Path = Path("storage/uploads")
    export_dir: Path = Path("storage/exports")
    cors_origins: list[str] = ["http://localhost:3000", "http://127.0.0.1:3000"]
    cors_origin_regex: str | None = r"https://.*\.vercel\.app"

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    settings.upload_dir.mkdir(parents=True, exist_ok=True)
    settings.export_dir.mkdir(parents=True, exist_ok=True)
    return settings
