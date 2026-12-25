from __future__ import annotations

from pathlib import Path
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.core.config import Settings
from app.db.base import Base
from app.db.session import create_engine_from_url
from app.main import create_app


@pytest.fixture
def app_factory(tmp_path: Path) -> object:
    def build(mode: str = "multi_user", **overrides: object) -> TestClient:
        url = f"sqlite:///{tmp_path / (uuid4().hex + '.db')}"
        settings = Settings(
            auth_mode=mode,  # type: ignore[arg-type]
            database_url=url,
            static_dir=str(tmp_path / "static"),
            **overrides,
        )
        engine = create_engine_from_url(url)
        Base.metadata.create_all(engine)
        engine.dispose()
        return TestClient(create_app(settings))

    return build


def test_default_settings() -> None:
    settings = Settings(_env_file=None)
    assert settings.auth_mode == "single_user"
    assert settings.session_cookie_name == "refract_session"
    assert settings.cookie_secure is False
    assert settings.session_ttl_hours == 168
    assert settings.analysis_pool_workers == 2
    assert settings.analysis_timeout_seconds == 60.0
    assert settings.analysis_memory_limit_mb == 1024
    assert settings.analysis_cache_max_entries == 500
    assert settings.analysis_job_ttl_seconds == 600.0
    assert settings.analysis_job_max_jobs == 500


def test_invalid_auth_mode_rejected() -> None:
    with pytest.raises(ValidationError):
        Settings(auth_mode="invalid")  # type: ignore[arg-type]


def test_invalid_session_ttl_rejected() -> None:
    with pytest.raises(ValidationError):
        Settings(session_ttl_hours=0)


def test_invalid_analysis_limits_rejected() -> None:
    with pytest.raises(ValidationError):
        Settings(analysis_pool_workers=0)
    with pytest.raises(ValidationError):
        Settings(analysis_timeout_seconds=0)
    with pytest.raises(ValidationError):
        Settings(analysis_memory_limit_mb=0)
    with pytest.raises(ValidationError):
        Settings(analysis_cache_max_entries=-1)
    with pytest.raises(ValidationError):
        Settings(analysis_job_ttl_seconds=0)
    with pytest.raises(ValidationError):
        Settings(analysis_job_max_jobs=0)
