from __future__ import annotations

import json
import time
from typing import Any

import pytest

from tests.api.analysis_test_support import memory_limit_rows


@pytest.fixture
def app_factory(both_backends_app_factory):
    return both_backends_app_factory


def _create_table(
    client, *, kind: str = "column", rows: list[list[str | None]] | None = None
) -> dict:
    project = client.post("/api/projects", json={"name": "Async jobs"})
    assert project.status_code == 201
    columns = (
        [{"title": "A", "role": "value", "group": None}]
        if kind == "column"
        else [
            {"title": "X", "role": "x", "group": None},
            {"title": "Y", "role": "y", "group": None},
        ]
    )
    created = client.post(
        f"/api/projects/{project.json()['id']}/tables",
        json={"name": "Data", "kind": kind, "columns": columns},
    )
    assert created.status_code == 201
    table_id = created.json()["id"]
    updated = client.patch(
        f"/api/tables/{table_id}",
        json={"rows": rows if rows is not None else [["1"], ["2"], ["4"]]},
    )
    assert updated.status_code == 200
    return updated.json()


def _create_job(
    client, table_id: int, analysis_key: str = "descriptive", params: dict | None = None
) -> dict:
    response = client.post(
        f"/api/tables/{table_id}/analysis-jobs",
        json={"analysis_key": analysis_key, "params": params or {}},
    )
    assert response.status_code == 202, response.text
    return response.json()


def _wait_job(client, job_id: str, timeout: float = 10.0) -> dict:
    deadline = time.monotonic() + timeout
    while True:
        response = client.get(f"/api/analysis-jobs/{job_id}")
        assert response.status_code == 200
        body = response.json()
        if body["status"] in {"completed", "failed"}:
            return body
        assert time.monotonic() < deadline, "timed out waiting for analysis job"
        time.sleep(0.02)


def _stream_events(client, job_id: str) -> list[tuple[str, Any]]:
    with client.stream("GET", f"/api/analysis-jobs/{job_id}/events") as response:
        assert response.status_code == 200
        assert response.headers["content-type"].startswith("text/event-stream")
        text = "".join(response.iter_text())
    events: list[tuple[str, Any]] = []
    for block in text.strip().split("\n\n"):
        event = ""
        data = ""
        for line in block.splitlines():
            if line.startswith("event: "):
                event = line[len("event: ") :]
            elif line.startswith("data: "):
                data = line[len("data: ") :]
        if event:
            events.append((event, json.loads(data)))
    return events


def test_async_job_streams_result_and_reuses_cache(app_factory) -> None:
    with app_factory("single_user") as client:
        table = _create_table(client)
        created = _create_job(client, table["id"])
        assert created["status"] == "queued"
        assert created["table_id"] == table["id"]
        assert created["analysis_key"] == "descriptive"
        assert created["params"] == {
            "confidence_level": 0.95,
            "frequency_bins": 10,
            "alpha": 0.05,
        }
        assert created["error_status"] is None
        assert created["error_detail"] is None

        events = _stream_events(client, created["id"])
        names = [name for name, _ in events]
        assert names[0] == "status"
        assert names[-1] == "result"
        assert set(names) <= {"status", "result"}
        result = events[-1][1]
        assert result["columns"][0]["mean"] == pytest.approx(7.0 / 3.0)

        sync = client.post(f"/api/tables/{table['id']}/analyses/descriptive")
        assert sync.status_code == 200
        assert result == sync.json()

        fetched = client.get(f"/api/analysis-jobs/{created['id']}/result")
        assert fetched.status_code == 200
        assert fetched.json() == result

        done = _wait_job(client, created["id"])
        assert done["status"] == "completed"
        assert done["cached"] is False

        second = _create_job(client, table["id"])
        second_done = _wait_job(client, second["id"])
        assert second_done["status"] == "completed"
        assert second_done["cached"] is True
        assert client.get(f"/api/analysis-jobs/{second['id']}/result").json() == result


def test_async_job_validation_and_data_errors(app_factory) -> None:
    with app_factory("single_user") as client:
        table = _create_table(client)

        unknown = client.post(
            f"/api/tables/{table['id']}/analysis-jobs",
            json={"analysis_key": "no-such-analysis", "params": {}},
        )
        assert unknown.status_code == 422
        assert "Unknown analysis key" in unknown.json()["detail"]

        invalid = client.post(
            f"/api/tables/{table['id']}/analysis-jobs",
            json={"analysis_key": "descriptive", "params": {"confidence_level": 1.5}},
        )
        assert invalid.status_code == 422
        assert "Invalid analysis parameters" in invalid.json()["detail"]

        missing = client.post(
            "/api/tables/999999/analysis-jobs",
            json={"analysis_key": "descriptive", "params": {}},
        )
        assert missing.status_code == 404

        xy = _create_table(client, kind="xy", rows=[["1", "2"], ["2", "4"], ["3", "6"]])
        created = _create_job(client, xy["id"])
        failed = _wait_job(client, created["id"])
        assert failed["status"] == "failed"
        assert failed["error_status"] == 422
        assert "Column tables" in failed["error_detail"]

        result = client.get(f"/api/analysis-jobs/{created['id']}/result")
        assert result.status_code == 422
        assert "Column tables" in result.json()["detail"]

        events = _stream_events(client, created["id"])
        assert events[-1][0] == "error"
        assert events[-1][1]["status"] == 422
        assert "Column tables" in events[-1][1]["detail"]


def test_async_job_timeout_and_memory_failures(app_factory) -> None:
    with app_factory("single_user", analysis_timeout_seconds=0.001) as client:
        table = _create_table(client)
        created = _create_job(client, table["id"])
        events = _stream_events(client, created["id"])
        assert events[-1][0] == "error"
        assert events[-1][1]["status"] == 504
        assert "timed out" in events[-1][1]["detail"]
        failed = _wait_job(client, created["id"])
        assert failed["status"] == "failed"
        assert failed["error_status"] == 504
        assert client.get(f"/api/analysis-jobs/{created['id']}/result").status_code == 504

    with app_factory("single_user", analysis_memory_limit_mb=1) as client:
        table = _create_table(client, rows=memory_limit_rows())
        created = _create_job(client, table["id"])
        events = _stream_events(client, created["id"])
        assert events[-1][0] == "error"
        assert events[-1][1]["status"] == 503
        assert "memory limit" in events[-1][1]["detail"]


def test_async_job_is_owner_scoped_in_multi_user_mode(app_factory) -> None:
    with app_factory("multi_user") as client:
        assert (
            client.post(
                "/api/auth/register",
                json={"username": "alice", "password": "password123"},
            ).status_code
            == 201
        )
        assert (
            client.post(
                "/api/auth/login", json={"username": "alice", "password": "password123"}
            ).status_code
            == 200
        )
        table = _create_table(client)
        created = _create_job(client, table["id"])
        _wait_job(client, created["id"])
        assert client.get("/api/analysis-jobs/not-a-job").status_code == 404
        client.post("/api/auth/logout")

        assert (
            client.post(
                "/api/auth/register",
                json={"username": "bob", "password": "password456"},
            ).status_code
            == 201
        )
        assert (
            client.post(
                "/api/auth/login", json={"username": "bob", "password": "password456"}
            ).status_code
            == 200
        )
        assert client.get(f"/api/analysis-jobs/{created['id']}").status_code == 404
        assert client.get(f"/api/analysis-jobs/{created['id']}/result").status_code == 404
        assert client.get(f"/api/analysis-jobs/{created['id']}/events").status_code == 404
        assert (
            client.post(
                f"/api/tables/{table['id']}/analysis-jobs",
                json={"analysis_key": "descriptive", "params": {}},
            ).status_code
            == 404
        )
