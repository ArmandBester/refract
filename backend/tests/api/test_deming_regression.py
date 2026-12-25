from __future__ import annotations

import pytest

from app.services.analysis_registry import ANALYSIS_SPECS, AnalysisSpec

XY_ROWS = [["1", "2.1"], ["2", "3.9"], ["3", "6.2"], ["4", "7.8"], ["5", "10.1"]]


def _create_project(client, name: str = "Deming") -> int:
    response = client.post("/api/projects", json={"name": name})
    assert response.status_code == 201
    return int(response.json()["id"])


def _create_table(
    client,
    project_id: int,
    *,
    kind: str = "xy",
    columns: list[dict[str, object]] | None = None,
    rows: list[list[str | None]] | None = None,
) -> dict:
    created = client.post(
        f"/api/projects/{project_id}/tables",
        json={
            "name": "Deming data",
            "kind": kind,
            "columns": columns
            or [
                {"title": "X", "role": "x", "group": None},
                {"title": "Y", "role": "y", "group": None},
            ],
        },
    )
    assert created.status_code == 201
    table_id = created.json()["id"]
    updated = client.patch(
        f"/api/tables/{table_id}",
        json={"rows": rows or XY_ROWS},
    )
    assert updated.status_code == 200
    return updated.json()


def test_deming_regression_endpoint(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(client, project_id)
        response = client.post(
            f"/api/tables/{table['id']}/analyses/deming-regression",
            json={
                "confidence_level": 0.9,
                "alpha": 0.05,
                "error_variance_ratio": 4.0,
            },
        )
        assert response.status_code == 200, response.text
        data = response.json()
        assert data["params"] == {
            "confidence_level": 0.9,
            "alpha": 0.05,
            "error_variance_ratio": 4.0,
        }
        assert data["n_pairs"] == 5
        assert data["available"] is True
        assert data["x_column_title"] == "X"
        assert data["y_column_title"] == "Y"
        assert data["confidence_interval_method"] == "jackknife"
        assert data["slope"] == pytest.approx(1.99267677, rel=1e-6)
        assert data["intercept"] == pytest.approx(0.04196968, rel=1e-6)
        assert data["slope_ci_lower"] < data["slope"] < data["slope_ci_upper"]
        assert data["intercept_ci_lower"] < data["intercept"] < data["intercept_ci_upper"]
        assert data["residual_degrees_of_freedom"] == 3
        assert len(data["checks"]) == 2
        assert data["summary"]

        default_response = client.post(f"/api/tables/{table['id']}/analyses/deming-regression")
        assert default_response.status_code == 200
        assert default_response.json()["params"]["error_variance_ratio"] == 1.0

        bad_lambda = client.post(
            f"/api/tables/{table['id']}/analyses/deming-regression",
            json={"error_variance_ratio": 0},
        )
        assert bad_lambda.status_code == 422

        bad_confidence = client.post(
            f"/api/tables/{table['id']}/analyses/deming-regression",
            json={"confidence_level": 1.0},
        )
        assert bad_confidence.status_code == 422


def test_deming_regression_rejects_wrong_table_shapes(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        column = _create_table(
            client,
            project_id,
            kind="column",
            columns=[{"title": "A", "role": "value", "group": None}],
            rows=[["1"], ["2"], ["3"]],
        )
        wrong_kind = client.post(f"/api/tables/{column['id']}/analyses/deming-regression")
        assert wrong_kind.status_code == 422

        two_y = _create_table(
            client,
            project_id,
            columns=[
                {"title": "X", "role": "x", "group": None},
                {"title": "Y1", "role": "y", "group": None},
                {"title": "Y2", "role": "y", "group": None},
            ],
            rows=[["1", "2", "3"], ["2", "4", "5"], ["3", "6", "7"]],
        )
        wrong_y_count = client.post(f"/api/tables/{two_y['id']}/analyses/deming-regression")
        assert wrong_y_count.status_code == 422


def test_deming_regression_runs_in_worker(app_factory, monkeypatch) -> None:
    original = ANALYSIS_SPECS["deming-regression"]
    parent_calls: list[str] = []

    def fail_in_parent(table, params):
        parent_calls.append("called")
        raise AssertionError("analysis ran in the parent process")

    monkeypatch.setitem(
        ANALYSIS_SPECS,
        "deming-regression",
        AnalysisSpec(original.key, original.label, original.params_model, fail_in_parent),
    )
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(client, project_id)
        response = client.post(f"/api/tables/{table['id']}/analyses/deming-regression")
        assert response.status_code == 200, response.text
        assert response.json()["available"] is True
        assert parent_calls == []


def test_deming_regression_saved_analysis(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(client, project_id)
        created = client.post(
            f"/api/tables/{table['id']}/saved-analyses",
            json={
                "analysis_key": "deming-regression",
                "params": {
                    "confidence_level": 0.95,
                    "alpha": 0.05,
                    "error_variance_ratio": 2.0,
                },
            },
        )
        assert created.status_code == 201, created.text
        saved = created.json()
        assert saved["analysis_label"] == "Deming regression"
        assert saved["stale"] is False

        detail = client.get(f"/api/saved-analyses/{saved['id']}")
        assert detail.status_code == 200
        body = detail.json()
        assert body["params"]["error_variance_ratio"] == 2.0
        assert body["result"]["available"] is True
        assert body["result"]["slope"] is not None
        assert body["result"]["confidence_interval_method"] == "jackknife"
