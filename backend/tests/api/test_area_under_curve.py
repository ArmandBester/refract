from __future__ import annotations

import time

import pytest

ROWS = [["1", "2"], ["2", "4"], ["3", "5"], ["4", "7"]]


@pytest.fixture
def app_factory(both_backends_app_factory):
    return both_backends_app_factory


def _create_project(client, name="AUC"):
    response = client.post("/api/projects", json={"name": name})
    assert response.status_code == 201
    return int(response.json()["id"])


def _create_table(client, project_id, *, rows=None, kind="xy", columns=None, name="Methods"):
    created = client.post(
        f"/api/projects/{project_id}/tables",
        json={
            "name": name,
            "kind": kind,
            "columns": columns
            or [
                {"title": "X", "role": "x", "group": None},
                {"title": "Y", "role": "y", "group": None},
            ],
        },
    )
    assert created.status_code == 201, created.text
    table = created.json()
    updated = client.patch(f"/api/tables/{table['id']}", json={"rows": rows or ROWS})
    assert updated.status_code == 200, updated.text
    return updated.json()


def _wait_job(client, job_id, timeout=10.0):
    deadline = time.monotonic() + timeout
    while True:
        response = client.get(f"/api/analysis-jobs/{job_id}")
        assert response.status_code == 200
        body = response.json()
        if body["status"] in {"completed", "failed"}:
            return body
        assert time.monotonic() < deadline
        time.sleep(0.02)


def test_area_under_curve_analysis_saved_job_and_validation(app_factory):
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(client, project_id)
        table_id = table["id"]

        response = client.post(f"/api/tables/{table_id}/analyses/area-under-curve")
        assert response.status_code == 200, response.text
        result = response.json()
        assert result["table_id"] == table_id
        assert result["kind"] == "xy"
        assert result["params"] == {
            "baseline": 0.0,
            "x_from": None,
            "x_to": None,
            "interpolate_boundaries": False,
            "normalize": False,
            "bootstrap_replicates": 0,
            "bootstrap_seed": 0,
            "confidence_level": 0.95,
        }
        assert result["x_column_title"] == "X"
        assert len(result["y_results"]) == 1
        assert result["y_results"][0]["auc"] == pytest.approx(13.5)
        assert result["checks"]
        assert result["summary"]

        custom = client.post(
            f"/api/tables/{table_id}/analyses/area-under-curve",
            json={"baseline": 1.0},
        )
        assert custom.status_code == 200, custom.text
        assert custom.json()["params"]["baseline"] == 1.0
        assert custom.json()["y_results"][0]["auc"] == pytest.approx(10.5)

        saved = client.post(
            f"/api/tables/{table_id}/saved-analyses",
            json={"analysis_key": "area-under-curve", "params": {"baseline": 0.0}},
        )
        assert saved.status_code == 201, saved.text
        detail = client.get(f"/api/saved-analyses/{saved.json()['id']}")
        assert detail.status_code == 200
        assert detail.json()["result"]["y_results"][0]["auc"] == pytest.approx(13.5)

        job = client.post(
            f"/api/tables/{table_id}/analysis-jobs",
            json={"analysis_key": "area-under-curve", "params": {}},
        )
        assert job.status_code == 202, job.text
        done = _wait_job(client, job.json()["id"])
        assert done["status"] == "completed"

        column = _create_table(
            client,
            project_id,
            kind="column",
            name="Column data",
            columns=[{"title": "A", "role": "value", "group": None}],
            rows=[["1"], ["2"]],
        )
        wrong_kind = client.post(f"/api/tables/{column['id']}/analyses/area-under-curve")
        assert wrong_kind.status_code == 422
        assert "XY tables" in wrong_kind.json()["detail"]

    with app_factory("multi_user") as client:
        client.post("/api/auth/register", json={"username": "alice", "password": "password123"})
        client.post("/api/auth/login", json={"username": "alice", "password": "password123"})
        project_id = _create_project(client)
        table = _create_table(client, project_id)
        assert client.post(f"/api/tables/{table['id']}/analyses/area-under-curve").status_code == 200
        client.post("/api/auth/logout")

        client.post("/api/auth/register", json={"username": "bob", "password": "password456"})
        client.post("/api/auth/login", json={"username": "bob", "password": "password456"})
        assert client.post(f"/api/tables/{table['id']}/analyses/area-under-curve").status_code == 404
        assert client.post("/api/tables/9999/analyses/area-under-curve").status_code == 404
