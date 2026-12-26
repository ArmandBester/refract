from __future__ import annotations

import time

import pytest


@pytest.fixture
def app_factory(both_backends_app_factory):
    return both_backends_app_factory


def _create_project(client, name: str = "Cox") -> int:
    response = client.post("/api/projects", json={"name": name})
    assert response.status_code == 201
    return int(response.json()["id"])


def _columns() -> list[dict[str, object]]:
    return [
        {"title": "Time", "role": "time", "group": None},
        {"title": "Event", "role": "event", "group": None},
        {"title": "Group", "role": "group", "group": None},
        {"title": "Age", "role": "covariate", "group": None},
    ]


def _create_table(
    client,
    project_id: int,
    rows: list[list[str | None]],
    columns: list[dict[str, object]] | None = None,
) -> dict:
    created = client.post(
        f"/api/projects/{project_id}/tables",
        json={"name": "Cox times", "kind": "survival", "columns": columns or _columns()},
    )
    assert created.status_code == 201, created.text
    table = created.json()
    updated = client.patch(f"/api/tables/{table['id']}", json={"rows": rows})
    assert updated.status_code == 200, updated.text
    return updated.json()


ROWS = [
    ["1", "1", "A", "50"],
    ["2", "1", "B", "55"],
    ["3", "0", "A", "60"],
    ["4", "1", "B", "65"],
    ["5", "1", "A", "70"],
    ["6", "1", "B", "45"],
    ["7", "0", "A", "52"],
    ["8", "1", "B", "58"],
    ["9", "1", "A", "63"],
    ["10", "0", "B", "68"],
    ["11", "1", "A", "72"],
    ["12", "1", "B", "48"],
    ["13", "1", "A", "54"],
    ["14", "0", "B", "61"],
    ["15", "1", "A", "67"],
    ["16", "1", "B", "75"],
]


def test_cox_table_roles_import_and_survival_ignores_covariates(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        created = client.post(
            f"/api/projects/{project_id}/tables",
            json={"name": "Times", "kind": "survival"},
        )
        assert created.status_code == 201
        table = created.json()
        table_id = table["id"]
        assert [c["role"] for c in table["columns"]] == ["time", "event", "group"]

        good_columns = [
            {"title": "Time", "role": "time", "group": None},
            {"title": "Event", "role": "event", "group": None},
            {"title": "Age", "role": "covariate", "group": None},
            {"title": "Group", "role": "group", "group": None},
        ]
        ok = client.patch(f"/api/tables/{table_id}", json={"columns": good_columns})
        assert ok.status_code == 200, ok.text
        ok_rows = client.patch(
            f"/api/tables/{table_id}",
            json={"rows": [["1", "1", "50", "A"], ["2", "1", "60", "B"]]},
        )
        assert ok_rows.status_code == 200, ok_rows.text

        for bad_columns in (
            [
                {"title": "Time", "role": "time", "group": None},
                {"title": "Event", "role": "event", "group": None},
                {"title": "Extra", "role": "value", "group": None},
            ],
            [
                {"title": "Time", "role": "time", "group": None},
                {"title": "Event", "role": "event", "group": None},
                {"title": "Group", "role": "group", "group": None},
                {"title": "Group 2", "role": "group", "group": None},
            ],
        ):
            bad = client.patch(f"/api/tables/{table_id}", json={"columns": bad_columns})
            assert bad.status_code == 422, bad_columns

        imported = client.post(
            f"/api/projects/{project_id}/tables/import",
            json={
                "name": "Imported Cox",
                "kind": "survival",
                "csv_text": "Time,Event,Group,Age,Sex\n1,1,A,50,F\n2,1,B,60,M\n3,0,A,55,F\n",
                "has_header": True,
                "delimiter": "auto",
            },
        )
        assert imported.status_code == 201, imported.text
        imported_table = imported.json()
        assert [c["role"] for c in imported_table["columns"]] == [
            "time",
            "event",
            "group",
            "covariate",
            "covariate",
        ]

        restored = client.patch(
            f"/api/tables/{table_id}",
            json={"columns": _columns()},
        )
        assert restored.status_code == 200, restored.text
        client.patch(f"/api/tables/{table_id}", json={"rows": ROWS})
        survival = client.post(f"/api/tables/{table_id}/analyses/survival")
        assert survival.status_code == 200, survival.text

    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(client, project_id, ROWS)
        survival = client.post(f"/api/tables/{table['id']}/analyses/survival")
        assert survival.status_code == 200, survival.text
        assert [curve["group"] for curve in survival.json()["curves"]] == ["A", "B"]
        assert survival.json()["rows"]["subjects"] == 16


def test_cox_endpoint_defaults_explicit_params_and_validation(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(client, project_id, ROWS)
        response = client.post(f"/api/tables/{table['id']}/analyses/cox")
        assert response.status_code == 200, response.text
        result = response.json()
        assert result["table_id"] == table["id"]
        assert result["table_name"] == "Cox times"
        assert result["kind"] == "survival"
        assert result["params"] == {
            "alpha": 0.05,
            "confidence_level": 0.95,
            "ties": "efron",
        }
        assert result["available"] is True
        assert result["n_subjects"] == 16
        assert result["n_events"] == 12
        assert [p["column"] for p in result["predictors"]] == ["Group", "Age"]
        assert result["predictors"][0]["levels"] == ["A", "B"]
        assert result["predictors"][1]["coding"] == "numeric"
        assert len(result["coefficients"]) == 2
        assert result["coefficients"][0]["term"] == "Group: B vs A"
        assert result["coefficients"][1]["term"] == "Age"
        assert result["overall"]["df"] == 2
        assert result["ph_test"]["available"] is True
        assert result["ph_test"]["global_df"] == 2
        assert [t["term"] for t in result["ph_test"]["terms"]] == ["Group", "Age"]
        assert result["checks"]
        assert "Cox" in result["summary"]

        explicit = client.post(
            f"/api/tables/{table['id']}/analyses/cox",
            json={"alpha": 0.01, "confidence_level": 0.9, "ties": "breslow"},
        )
        assert explicit.status_code == 200, explicit.text
        explicit_result = explicit.json()
        assert explicit_result["params"] == {
            "alpha": 0.01,
            "confidence_level": 0.9,
            "ties": "breslow",
        }
        assert (
            explicit_result["coefficients"][0]["ci_lower"] > result["coefficients"][0]["ci_lower"]
        )

        for payload in (
            {"alpha": 0.0},
            {"alpha": 1.0},
            {"confidence_level": 0.0},
            {"confidence_level": 1.0},
            {"ties": "exact"},
        ):
            invalid = client.post(f"/api/tables/{table['id']}/analyses/cox", json=payload)
            assert invalid.status_code == 422, payload

        column = client.post(
            f"/api/projects/{project_id}/tables",
            json={"name": "Columns", "kind": "column"},
        ).json()
        wrong_kind = client.post(f"/api/tables/{column['id']}/analyses/cox")
        assert wrong_kind.status_code == 422
        assert "Survival tables" in wrong_kind.json()["detail"]

        no_predictors = _create_table(
            client,
            project_id,
            [["1", "1"], ["2", "0"], ["3", "1"], ["4", "1"]],
            columns=[
                {"title": "Time", "role": "time", "group": None},
                {"title": "Event", "role": "event", "group": None},
            ],
        )
        unavailable = client.post(f"/api/tables/{no_predictors['id']}/analyses/cox")
        assert unavailable.status_code == 200
        assert unavailable.json()["available"] is False
        assert "at least one group or covariate" in unavailable.json()["note"]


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


def test_cox_saved_analysis_async_job_and_owner_scope(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(client, project_id, ROWS)
        params = {"alpha": 0.05, "confidence_level": 0.95, "ties": "breslow"}
        saved = client.post(
            f"/api/tables/{table['id']}/saved-analyses",
            json={"analysis_key": "cox", "params": params},
        )
        assert saved.status_code == 201, saved.text
        detail = client.get(f"/api/saved-analyses/{saved.json()['id']}")
        assert detail.status_code == 200
        assert detail.json()["params"] == params
        assert detail.json()["result"]["ph_test"]["available"] is True
        assert detail.json()["stale"] is False

        job = client.post(
            f"/api/tables/{table['id']}/analysis-jobs",
            json={"analysis_key": "cox", "params": params},
        )
        assert job.status_code == 202, job.text
        done = _wait_job(client, job.json()["id"])
        assert done["status"] == "completed"
        job_result = client.get(f"/api/analysis-jobs/{job.json()['id']}/result").json()
        assert job_result["params"]["ties"] == "breslow"
        assert job_result["available"] is True
        assert job_result["ph_test"]["terms"][0]["term"] == "Group"

    with app_factory("multi_user") as client:
        client.post("/api/auth/register", json={"username": "alice", "password": "password123"})
        client.post("/api/auth/login", json={"username": "alice", "password": "password123"})
        project_id = _create_project(client)
        table = _create_table(client, project_id, ROWS)
        assert client.post(f"/api/tables/{table['id']}/analyses/cox").status_code == 200
        client.post("/api/auth/logout")

        client.post("/api/auth/register", json={"username": "bob", "password": "password456"})
        client.post("/api/auth/login", json={"username": "bob", "password": "password456"})
        assert client.post(f"/api/tables/{table['id']}/analyses/cox").status_code == 404
        assert client.post("/api/tables/9999/analyses/cox").status_code == 404
