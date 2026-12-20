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
