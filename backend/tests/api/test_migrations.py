from __future__ import annotations

from pathlib import Path

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import inspect

from app.core.config import Settings
from app.db.session import create_engine_from_url
from app.main import create_app

BACKEND_DIR = Path(__file__).resolve().parents[2]


def test_migrations_upgrade_fresh_database(
    tmp_path: Path, monkeypatch, database_backend: str, request
) -> None:
    if database_backend == "postgres":
        url = request.getfixturevalue("postgres_database_url")
    else:
        url = f"sqlite:///{tmp_path / 'migrated.db'}"
    monkeypatch.setenv("DATABASE_URL", url)

    config = Config(str(BACKEND_DIR / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND_DIR / "migrations"))
    command.upgrade(config, "head")

    engine = create_engine_from_url(url)
    inspector = inspect(engine)
    tables = set(inspector.get_table_names())
    table_columns = {column["name"] for column in inspector.get_columns("tables")}
    saved_columns = {column["name"] for column in inspector.get_columns("saved_analyses")}
    job_columns = {
        column["name"] for column in inspector.get_columns("saved_analysis_recompute_jobs")
    }
    custom_equation_columns = {
        column["name"] for column in inspector.get_columns("saved_custom_equations")
    }
    engine.dispose()
    assert {
        "alembic_version",
        "users",
        "sessions",
        "projects",
        "tables",
        "saved_analysis_recompute_jobs",
        "saved_custom_equations",
        "analysis_cache",
    } <= tables
    assert "graph_export_defaults" in table_columns
    assert "graph_settings" in table_columns
    assert "volcano_graph_settings" in table_columns
    assert "roc_graph_settings" in table_columns
    assert "bland_altman_graph_settings" in table_columns
    kind_column = next(
        column for column in inspector.get_columns("tables") if column["name"] == "kind"
    )
    assert kind_column["type"].length == 32
    assert "version" in saved_columns
    assert {"claimed", "skipped", "cancel_requested"} <= job_columns
    assert {"project_id", "name", "expression", "parameters"} <= custom_equation_columns

    settings = Settings(
        auth_mode="single_user", database_url=url, static_dir=str(tmp_path / "static")
    )
    with TestClient(create_app(settings)) as client:
        assert client.get("/api/health").status_code == 200
        assert client.get("/api/auth/me").json()["user"]["username"] == "local"

    command.downgrade(config, "base")
    engine = create_engine_from_url(url)
    tables = set(inspect(engine).get_table_names())
    engine.dispose()
    assert "projects" not in tables
