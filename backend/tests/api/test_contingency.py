from __future__ import annotations

import time

import pytest


@pytest.fixture
def app_factory(both_backends_app_factory):
    return both_backends_app_factory


def _create_project(client, name: str = "Contingency") -> int:
    response = client.post("/api/projects", json={"name": name})
    assert response.status_code == 201
    return int(response.json()["id"])


def _columns() -> list[dict[str, object]]:
    return [
        {"title": "Row", "role": "label", "group": None},
        {"title": "Disease", "role": "value", "group": None},
        {"title": "No disease", "role": "value", "group": None},
    ]


def _create_table(
    client,
    project_id: int,
    rows: list[list[str | None]] | None = None,
    columns: list[dict[str, object]] | None = None,
) -> dict:
    created = client.post(
        f"/api/projects/{project_id}/tables",
        json={"name": "Counts", "kind": "contingency", "columns": columns or _columns()},
    )
    assert created.status_code == 201, created.text
    table = created.json()
    if rows is not None:
        updated = client.patch(f"/api/tables/{table['id']}", json={"rows": rows})
        assert updated.status_code == 200, updated.text
        table = updated.json()
    return table


def test_contingency_table_defaults_validation_and_cells(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        default = client.post(
            f"/api/projects/{project_id}/tables",
            json={"name": "Counts", "kind": "contingency"},
        )
        assert default.status_code == 201
        table = default.json()
        assert table["kind"] == "contingency"
        assert table["columns"] == [
            {"title": "Row", "role": "label", "group": None},
            {"title": "Column 1", "role": "value", "group": None},
            {"title": "Column 2", "role": "value", "group": None},
        ]
        assert len(table["rows"]) == 2

        table_id = table["id"]
        for columns in (
            [
                {"title": "A", "role": "value", "group": None},
                {"title": "B", "role": "value", "group": None},
            ],
            [
                {"title": "A", "role": "value", "group": None},
                {"title": "Row", "role": "label", "group": None},
                {"title": "B", "role": "value", "group": None},
            ],
            [
                {"title": "Row", "role": "label", "group": None},
                {"title": "A", "role": "value", "group": None},
            ],
        ):
            bad = client.patch(f"/api/tables/{table_id}", json={"columns": columns})
            assert bad.status_code == 422, columns

        bad_rows = client.patch(
            f"/api/tables/{table_id}",
            json={"rows": [["Exposed", "-1", "10"], ["Unexposed", "8", "22"]]},
        )
        assert bad_rows.status_code == 422
        assert "non-negative whole number" in bad_rows.json()["detail"]
        bad_text = client.patch(
            f"/api/tables/{table_id}",
            json={"rows": [["Exposed", "1.5", "10"], ["Unexposed", "8", "22"]]},
        )
        assert bad_text.status_code == 422

        good_rows = client.patch(
            f"/api/tables/{table_id}",
            json={"rows": [["Exposed", "20", "10"], ["Unexposed", None, "22"]]},
        )
        assert good_rows.status_code == 200
        assert good_rows.json()["rows"] == [
            ["Exposed", "20", "10"],
            ["Unexposed", None, "22"],
        ]

        bad_cell = client.patch(
            f"/api/tables/{table_id}/cells",
            json={"updates": [{"row": 0, "col": 1, "value": "abc"}]},
        )
        assert bad_cell.status_code == 422
        label_cell = client.patch(
            f"/api/tables/{table_id}/cells",
            json={"updates": [{"row": 0, "col": 0, "value": "Treated"}]},
        )
        assert label_cell.status_code == 200
        good_cell = client.patch(
            f"/api/tables/{table_id}/cells",
            json={"updates": [{"row": 1, "col": 1, "value": "8"}]},
        )
        assert good_cell.status_code == 200

        imported = client.post(
            f"/api/projects/{project_id}/tables/import",
            json={
                "name": "Imported counts",
                "kind": "contingency",
                "csv_text": "Row,Disease,No disease\nExposed,20,10\nUnexposed,8,22\n",
                "has_header": True,
                "delimiter": "auto",
            },
        )
        assert imported.status_code == 201
        assert imported.json()["columns"] == _columns()
        bad_import = client.post(
            f"/api/projects/{project_id}/tables/import",
            json={
                "name": "Bad counts",
                "kind": "contingency",
                "csv_text": "Row,A,B\nExposed,20,nope\nUnexposed,8,22\n",
                "has_header": True,
            },
        )
        assert bad_import.status_code == 422


def test_contingency_endpoint_defaults_and_explicit_params(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(
            client,
            project_id,
            rows=[["Exposed", "20", "10"], ["Unexposed", "8", "22"]],
        )
        response = client.post(f"/api/tables/{table['id']}/analyses/contingency")
        assert response.status_code == 200, response.text
        result = response.json()
        assert result["table_id"] == table["id"]
        assert result["table_name"] == "Counts"
        assert result["kind"] == "contingency"
        assert result["params"] == {
            "alpha": 0.05,
            "yates_correction": False,
            "confidence_level": 0.95,
        }
        assert result["row_labels"] == ["Exposed", "Unexposed"]
        assert result["column_labels"] == ["Disease", "No disease"]
        assert result["counts"] == [[20, 10], [8, 22]]
        assert result["row_totals"] == [30, 30]
        assert result["column_totals"] == [28, 32]
        assert result["grand_total"] == 60
        assert result["expected"] == [[14.0, 16.0], [14.0, 16.0]]
        assert result["chi_square"]["available"] is True
        assert result["chi_square"]["statistic"] == pytest.approx(9.642857142857142)
        assert result["chi_square"]["df"] == 1
        assert result["chi_square"]["p_value"] == pytest.approx(0.00190089325044667)
        assert result["fisher_exact"]["available"] is True
        assert result["fisher_exact"]["p_value"] == pytest.approx(0.004025455501528382)
        assert result["odds_ratio"]["estimate"] == pytest.approx(5.5)
        assert result["relative_risk"]["estimate"] == pytest.approx(2.5)
        assert result["checks"]
        assert "Chi-square" in result["summary"]

        explicit = client.post(
            f"/api/tables/{table['id']}/analyses/contingency",
            json={"alpha": 0.01, "yates_correction": True, "confidence_level": 0.9},
        )
        assert explicit.status_code == 200
        explicit_result = explicit.json()
        assert explicit_result["params"] == {
            "alpha": 0.01,
            "yates_correction": True,
            "confidence_level": 0.9,
        }
        assert explicit_result["chi_square"]["yates_correction"] is True
        assert explicit_result["chi_square"]["statistic"] != pytest.approx(
            result["chi_square"]["statistic"]
        )
        assert explicit_result["odds_ratio"]["ci_upper"] != pytest.approx(
            result["odds_ratio"]["ci_upper"]
        )

        for payload in (
            {"alpha": 0.0},
            {"alpha": 1.0},
            {"confidence_level": 0.0},
            {"confidence_level": 1.0},
        ):
            invalid = client.post(
                f"/api/tables/{table['id']}/analyses/contingency",
                json=payload,
            )
            assert invalid.status_code == 422, payload

        edited = client.patch(
            f"/api/tables/{table['id']}/cells",
            json={"updates": [{"row": 0, "col": 1, "value": "2"}]},
        )
        assert edited.status_code == 200
        recomputed = client.post(f"/api/tables/{table['id']}/analyses/contingency")
        assert recomputed.status_code == 200
        assert recomputed.json()["counts"] == [[2, 10], [8, 22]]

        large_rows = [
            ["Low", "10", "20"],
            ["Mid", "15", "25"],
            ["High", "8", "12"],
        ]
        large = _create_table(client, project_id, rows=large_rows)
        large_uncorrected = client.post(f"/api/tables/{large['id']}/analyses/contingency")
        assert large_uncorrected.status_code == 200, large_uncorrected.text
        large_yates = client.post(
            f"/api/tables/{large['id']}/analyses/contingency",
            json={"yates_correction": True},
        )
        assert large_yates.status_code == 200, large_yates.text
        large_yates_result = large_yates.json()
        assert large_yates_result["params"]["yates_correction"] is True
        assert large_yates_result["chi_square"]["yates_correction"] is True
        assert large_yates_result["chi_square"]["statistic"] == pytest.approx(
            large_uncorrected.json()["chi_square"]["statistic"]
        )
        assert "Yates" not in large_yates_result["summary"]
        assert "uncorrected" in large_yates_result["summary"]

        saved_large = client.post(
            f"/api/tables/{large['id']}/saved-analyses",
            json={
                "analysis_key": "contingency",
                "params": {
                    "alpha": 0.05,
                    "yates_correction": True,
                    "confidence_level": 0.95,
                },
            },
        )
        assert saved_large.status_code == 201, saved_large.text
        saved_detail = client.get(f"/api/saved-analyses/{saved_large.json()['id']}")
        assert saved_detail.status_code == 200
        saved_result = saved_detail.json()["result"]
        assert saved_result["params"]["yates_correction"] is True
        assert saved_result["chi_square"]["yates_correction"] is True
        assert "Yates" not in saved_result["summary"]
        assert "uncorrected" in saved_result["summary"]

        column = client.post(
            f"/api/projects/{project_id}/tables",
            json={"name": "Columns", "kind": "column"},
        ).json()
        wrong_kind = client.post(f"/api/tables/{column['id']}/analyses/contingency")
        assert wrong_kind.status_code == 422
        assert "Contingency tables" in wrong_kind.json()["detail"]

    with app_factory("multi_user") as client:
        client.post("/api/auth/register", json={"username": "alice", "password": "password123"})
        client.post("/api/auth/login", json={"username": "alice", "password": "password123"})
        project_id = _create_project(client)
        table = _create_table(
            client,
            project_id,
            rows=[["Exposed", "20", "10"], ["Unexposed", "8", "22"]],
        )
        assert client.post(f"/api/tables/{table['id']}/analyses/contingency").status_code == 200
        client.post("/api/auth/logout")

        client.post("/api/auth/register", json={"username": "bob", "password": "password456"})
        client.post("/api/auth/login", json={"username": "bob", "password": "password456"})
        assert client.post(f"/api/tables/{table['id']}/analyses/contingency").status_code == 404
        assert client.post("/api/tables/9999/analyses/contingency").status_code == 404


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


def test_contingency_saved_analysis_and_async_job(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(
            client,
            project_id,
            rows=[["Exposed", "20", "10"], ["Unexposed", "8", "22"]],
        )
        saved = client.post(
            f"/api/tables/{table['id']}/saved-analyses",
            json={
                "analysis_key": "contingency",
                "params": {
                    "alpha": 0.05,
                    "yates_correction": False,
                    "confidence_level": 0.95,
                },
            },
        )
        assert saved.status_code == 201, saved.text
        saved_id = saved.json()["id"]
        detail = client.get(f"/api/saved-analyses/{saved_id}")
        assert detail.status_code == 200
        assert detail.json()["params"] == {
            "alpha": 0.05,
            "yates_correction": False,
            "confidence_level": 0.95,
        }
        assert detail.json()["result"]["chi_square"]["statistic"] == pytest.approx(
            9.642857142857142
        )
        assert detail.json()["stale"] is False

        job = client.post(
            f"/api/tables/{table['id']}/analysis-jobs",
            json={"analysis_key": "contingency", "params": {}},
        )
        assert job.status_code == 202, job.text
        done = _wait_job(client, job.json()["id"])
        assert done["status"] == "completed"
        result = client.get(f"/api/analysis-jobs/{job.json()['id']}/result").json()
        assert result["counts"] == [[20, 10], [8, 22]]
        assert result["odds_ratio"]["estimate"] == pytest.approx(5.5)
