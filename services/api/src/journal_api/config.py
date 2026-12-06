from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="JOURNAL_API_", env_file=".env")

    model_service_url: str = "http://127.0.0.1:8001"
    model_client: Literal["http", "fake"] = "http"
    model_timeout_seconds: float = Field(default=10.0, gt=0)
    embedding_cache_ttl_seconds: int = Field(default=604_800, ge=1)
    top_k: int = Field(default=5, ge=1)

    redis_url: str = "redis://127.0.0.1:6379/0"
    redis_timeout_seconds: float = Field(default=2.0, gt=0)
    analysis_ttl_seconds: int = Field(default=86_400, ge=1)


@lru_cache
def get_settings() -> Settings:
    return Settings()
