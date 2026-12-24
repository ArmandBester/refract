from __future__ import annotations

import os
import threading
import time
from collections.abc import Iterator
from pathlib import Path
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

import app.api.saved_analyses as saved_api
import app.services.saved_analyses as saved_service
from app.core.config import Settings
from app.main import create_app
from app.models import DataTable

BACKEND_DIR = Path(__file__).resolve().parents[2]
POSTGRES_TEST_URL = os.environ.get("REFRACT_TEST_DATABASE_URL")
if POSTGRES_TEST_URL:
    url = make_url(POSTGRES_TEST_URL)
    if url.get_backend_name() != "postgresql":
        raise RuntimeError("REFRACT_TEST_DATABASE_URL must use PostgreSQL")
    if not (url.database or "").endswith("_test"):
        raise RuntimeError("REFRACT_TEST_DATABASE_URL database name must end in _test")
elif os.environ.get("REFRACT_REQUIRE_POSTGRES_TESTS") == "1":
    raise RuntimeError(
        "REFRACT_TEST_DATABASE_URL must be set when REFRACT_REQUIRE_POSTGRES_TESTS=1"
    )

pytestmark = [
    pytest.mark.postgres,
    pytest.mark.skipif(
        not POSTGRES_TEST_URL, reason="Set REFRACT_TEST_DATABASE_URL to run Postgres tests"
    ),
]


@pytest.fixture
def postgres_client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    assert POSTGRES_TEST_URL is not None
    schema = f"test_{uuid4().hex}"
    admin_engine = create_engine(POSTGRES_TEST_URL, isolation_level="AUTOCOMMIT")
    with admin_engine.connect() as connection:
        connection.execute(text(f'CREATE SCHEMA "{schema}"'))
    separator = "&" if "?" in POSTGRES_TEST_URL else "?"
    url = f"{POSTGRES_TEST_URL}{separator}options=-csearch_path%3D{schema}"
    try:
        monkeypatch.setenv("DATABASE_URL", url)
        config = Config(str(BACKEND_DIR / "alembic.ini"))
        config.set_main_option("script_location", str(BACKEND_DIR / "migrations"))
        command.upgrade(config, "head")
        settings = Settings(
            auth_mode="single_user", database_url=url, static_dir=str(tmp_path / "static")
        )
        with TestClient(create_app(settings)) as client:
            yield client
    finally:
        with admin_engine.connect() as connection:
            connection.execute(text(f'DROP SCHEMA IF EXISTS "{schema}" CASCADE'))
        admin_engine.dispose()


def _create_project(client: TestClient) -> int:
    response = client.post("/api/projects", json={"name": "Postgres saved analyses"})
    assert response.status_code == 201
    return int(response.json()["id"])


def _column_table(client: TestClient, project_id: int, name: str = "Example") -> int:
    created = client.post(
        f"/api/projects/{project_id}/tables",
        json={
            "name": name,
            "kind": "column",
            "columns": [
                {"title": "Control", "role": "value", "group": None},
                {"title": "Treated", "role": "value", "group": None},
            ],
        },
    )
    assert created.status_code == 201
    table_id = int(created.json()["id"])
    updated = client.patch(
        f"/api/tables/{table_id}", json={"rows": [["1", "3"], ["2", "4"], ["3", "5"]]}
    )
    assert updated.status_code == 200
    return table_id


def _save(client: TestClient, table_id: int, title: str) -> None:
    response = client.post(
        f"/api/tables/{table_id}/saved-analyses",
        json={
            "analysis_key": "descriptive",
            "title": title,
            "params": {"confidence_level": 0.95, "frequency_bins": 10, "alpha": 0.05},
        },
    )
    assert response.status_code == 201, response.text


def _make_stale(client: TestClient, table_id: int) -> None:
    edited = client.patch(
        f"/api/tables/{table_id}/cells",
        json={"updates": [{"row": 0, "col": 0, "value": "10"}]},
    )
    assert edited.status_code == 200


def _wait_recompute_job(client: TestClient, table_id: int, timeout: float = 10.0) -> dict:
    deadline = time.monotonic() + timeout
    while True:
        response = client.get(f"/api/tables/{table_id}/saved-analyses/recompute-stale")
        assert response.status_code == 200
        body = response.json()
        if body["status"] != "running":
            return body
        assert time.monotonic() < deadline, "timed out waiting for recompute job"
        time.sleep(0.02)


def _gate_first_analysis(
    monkeypatch: pytest.MonkeyPatch,
) -> tuple[threading.Event, threading.Event]:
    started = threading.Event()
    release = threading.Event()
    lock = threading.Lock()
    blocked = False
    original_run = saved_service._run_analysis

    def slow_run(table, analysis_key, params):
        nonlocal blocked
        with lock:
            should_block = not blocked
            blocked = True
        if should_block:
            started.set()
            if not release.wait(timeout=5):
                raise RuntimeError("test gate timed out")
        return original_run(table, analysis_key, params)

    monkeypatch.setattr(saved_service, "_run_analysis", slow_run)
    return started, release


def _race_two_start_requests(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, table_id: int
) -> list[int]:
    starts: list[int] = []
    starts_lock = threading.Lock()

    def fake_worker(session_factory, worker_table_id: int) -> None:
        with starts_lock:
            starts.append(worker_table_id)

    with monkeypatch.context() as patch:
        patch.setattr(saved_api, "run_bulk_recompute_job", fake_worker)
        barrier = threading.Barrier(2)
        original_start = saved_service.start_recompute_job

        def synchronized_start(db, table_row):
            barrier.wait(timeout=10)
            return original_start(db, table_row)

        patch.setattr(saved_service, "start_recompute_job", synchronized_start)
        responses = []

        def send_request() -> None:
            responses.append(client.post(f"/api/tables/{table_id}/saved-analyses/recompute-stale"))

        threads = [threading.Thread(target=send_request) for _ in range(2)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=10)

    assert len(responses) == 2
    assert all(response.status_code == 202 for response in responses)
    assert all(response.json()["status"] == "running" for response in responses)
    return starts


def test_postgres_simultaneous_recompute_requests_start_one_worker(
    postgres_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    project_id = _create_project(postgres_client)
    table_id = _column_table(postgres_client, project_id)
    _save(postgres_client, table_id, "Summary A")
    completed = postgres_client.post(f"/api/tables/{table_id}/saved-analyses/recompute-stale")
    assert completed.status_code == 202
    assert completed.json()["status"] == "completed"
    _make_stale(postgres_client, table_id)
    assert _race_two_start_requests(postgres_client, monkeypatch, table_id) == [table_id]

    fresh_table_id = _column_table(postgres_client, project_id, name="Fresh table")
    _save(postgres_client, fresh_table_id, "Summary B")
    _make_stale(postgres_client, fresh_table_id)
    assert _race_two_start_requests(postgres_client, monkeypatch, fresh_table_id) == [
        fresh_table_id
    ]


def test_postgres_only_one_worker_claims_job(
    postgres_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    project_id = _create_project(postgres_client)
    table_id = _column_table(postgres_client, project_id)
    _save(postgres_client, table_id, "Summary A")
    _save(postgres_client, table_id, "Summary B")
    _make_stale(postgres_client, table_id)
    session_factory = postgres_client.app.state.session_factory
    with session_factory() as db:
        table_row = db.get(DataTable, table_id)
        assert table_row is not None
        job, should_start = saved_service.start_recompute_job(db, table_row)
        assert job.status == "running"
        assert should_start

    calls: list[int] = []
    calls_lock = threading.Lock()
    real_run = saved_service._run_analysis

    def counting_run(table, analysis_key, params):
        with calls_lock:
            calls.append(1)
        return real_run(table, analysis_key, params)

    monkeypatch.setattr(saved_service, "_run_analysis", counting_run)
    started, release = _gate_first_analysis(monkeypatch)

    def worker() -> None:
        with session_factory() as db:
            saved_service.run_recompute_job(db, table_id)

    threads = [threading.Thread(target=worker) for _ in range(2)]
    try:
        for thread in threads:
            thread.start()
        assert started.wait(timeout=5)
    finally:
        release.set()
        for thread in threads:
            thread.join(timeout=5)

    assert len(calls) == 2
    finished = _wait_recompute_job(postgres_client, table_id)
    assert finished["status"] == "completed"
    assert finished["processed"] == 2
    assert finished["recomputed"] == 2


def test_postgres_cancel_bulk_recompute_keeps_partial_undo(
    postgres_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    project_id = _create_project(postgres_client)
    table_id = _column_table(postgres_client, project_id)
    _save(postgres_client, table_id, "Summary A")
    _save(postgres_client, table_id, "Summary B")
    _make_stale(postgres_client, table_id)
    started, release = _gate_first_analysis(monkeypatch)
    started_response = postgres_client.post(
        f"/api/tables/{table_id}/saved-analyses/recompute-stale"
    )
    assert started_response.status_code == 202
    try:
        assert started.wait(timeout=5)
        cancelled = postgres_client.post(
            f"/api/tables/{table_id}/saved-analyses/recompute-stale/cancel"
        )
        assert cancelled.status_code == 202
        assert cancelled.json()["cancel_requested"] is True
    finally:
        release.set()

    finished = _wait_recompute_job(postgres_client, table_id)
    assert finished["status"] == "cancelled"
    assert finished["total_stale"] == 2
    assert finished["processed"] == 1
    assert finished["undo_available"] is True
    undone = postgres_client.post(f"/api/tables/{table_id}/saved-analyses/recompute-stale/undo")
    assert undone.status_code == 200
    assert undone.json()["restored"] == 1
    assert undone.json()["skipped"] == 0
