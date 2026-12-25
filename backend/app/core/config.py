from __future__ import annotations

from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime configuration. Every value comes from the environment (or .env)."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    auth_mode: Literal["single_user", "multi_user"] = "single_user"
    database_url: str = "sqlite:///./refract.db"
    session_ttl_hours: int = Field(default=168, gt=0, le=24 * 365)
    session_cookie_name: str = "refract_session"
    cookie_secure: bool = False
    single_user_username: str = "local"
    static_dir: str = "static"
    analysis_pool_workers: int = Field(default=2, ge=1)
    analysis_timeout_seconds: float = Field(default=60.0, gt=0)
    analysis_memory_limit_mb: int = Field(default=1024, ge=1)
    analysis_cache_max_entries: int = Field(default=500, ge=0)
    analysis_job_ttl_seconds: float = Field(default=600.0, gt=0)
    analysis_job_max_jobs: int = Field(default=500, ge=1)
