from __future__ import annotations

import os
from collections.abc import Callable, Iterator
from contextlib import AbstractContextManager, contextmanager
from pathlib import Path
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

from app.core.config import Settings
from app.db.base import Base
from app.db.session import create_engine_from_url
from app.main import create_app

BACKEND_DIR = Path(__file__).resolve().parents[1]
POSTGRES_TEST_URL = os.environ.get("REFRACT_TEST_DATABASE_URL")
REQUIRE_POSTGRES_TESTS = os.environ.get("REFRACT_REQUIRE_POSTGRES_TESTS") == "1"

if POSTGRES_TEST_URL:
    parsed_url = make_url(POSTGRES_TEST_URL)
    if parsed_url.get_backend_name() != "postgresql":
        raise RuntimeError("REFRACT_TEST_DATABASE_URL must use PostgreSQL")
    if not (parsed_url.database or "").endswith("_test"):
        raise RuntimeError("REFRACT_TEST_DATABASE_URL database name must end in _test")
elif REQUIRE_POSTGRES_TESTS:
    raise RuntimeError(
        "REFRACT_TEST_DATABASE_URL must be set when REFRACT_REQUIRE_POSTGRES_TESTS=1"
    )

_BACKENDS = [
    "sqlite",
    pytest.param(
        "postgres",
        marks=[
            pytest.mark.postgres,
            pytest.mark.skipif(
                not POSTGRES_TEST_URL,
                reason="Set REFRACT_TEST_DATABASE_URL to run Postgres tests",
            ),
        ],
    ),
]


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item: pytest.Item) -> Iterator[None]:
    outcome = yield
    report = outcome.get_result()
    if (
        REQUIRE_POSTGRES_TESTS
        and report.skipped
        and item.get_closest_marker("postgres") is not None
    ):
        report.outcome = "failed"
        report.longrepr = f"Postgres test was skipped: {report.nodeid}"


@contextmanager
def _postgres_schema_url() -> Iterator[str]:
    assert POSTGRES_TEST_URL is not None
    schema = f"test_{uuid4().hex}"
    admin_engine = create_engine(POSTGRES_TEST_URL, isolation_level="AUTOCOMMIT")
    with admin_engine.connect() as connection:
        connection.execute(text(f'CREATE SCHEMA "{schema}"'))
    separator = "&" if "?" in POSTGRES_TEST_URL else "?"
    url = f"{POSTGRES_TEST_URL}{separator}options=-csearch_path%3D{schema}"
    try:
        yield url
    finally:
        with admin_engine.connect() as connection:
            connection.execute(text(f'DROP SCHEMA IF EXISTS "{schema}" CASCADE'))
        admin_engine.dispose()


def _run_migrations(url: str) -> None:
    previous = os.environ.get("DATABASE_URL")
    os.environ["DATABASE_URL"] = url
    try:
        config = Config(str(BACKEND_DIR / "alembic.ini"))
        config.set_main_option("script_location", str(BACKEND_DIR / "migrations"))
        command.upgrade(config, "head")
    finally:
        if previous is None:
            os.environ.pop("DATABASE_URL", None)
        else:
            os.environ["DATABASE_URL"] = previous


@pytest.fixture
def sqlite_app_factory(tmp_path: Path) -> Callable[..., TestClient]:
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
def app_factory(sqlite_app_factory: Callable[..., TestClient]) -> Callable[..., TestClient]:
    return sqlite_app_factory


@pytest.fixture(params=_BACKENDS)
def database_backend(request: pytest.FixtureRequest) -> str:
    return str(request.param)


@pytest.fixture
def both_backends_app_factory(
    database_backend: str,
    sqlite_app_factory: Callable[..., TestClient],
    postgres_app_factory: Callable[..., AbstractContextManager[TestClient]],
) -> Callable[..., AbstractContextManager[TestClient]]:
    return sqlite_app_factory if database_backend == "sqlite" else postgres_app_factory


@pytest.fixture
def postgres_app_factory(
    tmp_path: Path,
) -> Callable[..., AbstractContextManager[TestClient]]:
    static_dir = str(tmp_path / "static")

    @contextmanager
    def build(mode: str = "single_user", **overrides: object) -> Iterator[TestClient]:
        with _postgres_schema_url() as url:
            _run_migrations(url)
            settings = Settings(
                auth_mode=mode,  # type: ignore[arg-type]
                database_url=url,
                static_dir=static_dir,
                **overrides,
            )
            with TestClient(create_app(settings)) as client:
                yield client

    return build


@pytest.fixture
def postgres_database_url() -> Iterator[str]:
    with _postgres_schema_url() as url:
        yield url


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
