from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.db.base import Base
from app.db.session import create_engine_from_url
from app.main import create_app


@pytest.fixture
def app_factory(tmp_path: Path) -> Callable[..., TestClient]:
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


@pytest.fixture
def raw_app_factory(tmp_path: Path) -> Callable[..., FastAPI]:
    def build(mode: str = "multi_user", **overrides: object) -> FastAPI:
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
        return create_app(settings)

    return build
