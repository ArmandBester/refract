from __future__ import annotations

import pytest

ROWS: list[list[str]] = [
    ["1", "B", "3.4"],
    ["1", "C", "5.7"],
    ["1", "A", "6.8"],
    ["0", "C", "3.9"],
    ["0", "C", "3.6"],
    ["0", "B", "7.2"],
    ["1", "A", "5.1"],
    ["1", "A", "3.9"],
    ["1", "B", "5.5"],
    ["0", "C", "4.1"],
    ["0", "B", "7.4"],
    ["0", "C", "2.2"],
    ["1", "A", "7.9"],
    ["0", "C", "5.5"],
    ["1", "A", "7.9"],
    ["0", "B", "4.8"],
    ["0", "C", "7.5"],
    ["1", "B", "4.1"],
    ["0", "C", "7.3"],
    ["0", "B", "6.7"],
    ["0", "C", "4.1"],
    ["0", "A", "5.9"],
    ["1", "A", "2.2"],
    ["1", "C", "5.3"],
    ["0", "C", "2.4"],
    ["1", "B", "6.5"],
    ["0", "A", "4.5"],
    ["0", "B", "6.7"],
    ["1", "B", "7.9"],
    ["0", "A", "2.6"],
    ["0", "B", "2.7"],
    ["0", "C", "5.9"],
    ["0", "A", "2.3"],
    ["0", "C", "5"],
    ["0", "C", "4.6"],
    ["1", "A", "4.2"],
]


@pytest.fixture
def app_factory(both_backends_app_factory):
    return both_backends_app_factory


def _create_project(client, name: str = "Logistic") -> int:
    response = client.post("/api/projects", json={"name": name})
    assert response.status_code == 201
    return int(response.json()["id"])


def _create_table(client, project_id: int) -> dict:
    created = client.post(
        f"/api/projects/{project_id}/tables",
        json={
            "name": "Patients",
            "kind": "multiple_variables",
            "columns": [
                {"title": "Outcome", "role": "value", "group": None},
                {"title": "Group", "role": "value", "group": None},
                {"title": "Dose", "role": "value", "group": None},
            ],
        },
    )
    assert created.status_code == 201, created.text
    updated = client.patch(f"/api/tables/{created.json()['id']}", json={"rows": ROWS})
    assert updated.status_code == 200, updated.text
    return updated.json()


def _params() -> dict:
    return {
        "outcome_column": 0,
        "predictor_columns": [1, 2],
        "reference_levels": [
            {"column_index": 0, "level": "0"},
            {"column_index": 1, "level": "B"},
        ],
        "confidence_level": 0.9,
        "alpha": 0.01,
    }


def test_logistic_regression_endpoint_and_saved_analysis(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(client, project_id)
        response = client.post(
            f"/api/tables/{table['id']}/analyses/logistic-regression",
            json=_params(),
        )
        assert response.status_code == 200, response.text
        data = response.json()
        assert data["params"] == _params()
        assert data["available"] is True
        assert data["n_rows_used"] == 36
        assert data["n_rows_excluded"] == 0
        assert data["outcome"] == {
            "column_index": 0,
            "column": "Outcome",
            "levels": ["0", "1"],
            "reference_level": "0",
            "event_level": "1",
        }
        assert [predictor["coding"] for predictor in data["predictors"]] == [
            "categorical",
            "numeric",
        ]
        assert data["predictors"][0]["levels"] == ["A", "B", "C"]
        assert data["predictors"][0]["reference_level"] == "B"
        assert [coefficient["term"] for coefficient in data["coefficients"]] == [
            "Intercept",
            "Group: A vs B",
            "Group: C vs B",
            "Dose",
        ]
        assert all(
            coefficient["ci_lower"] < coefficient["estimate"] < coefficient["ci_upper"]
            for coefficient in data["coefficients"]
        )
        assert all(coefficient["odds_ratio"] > 0 for coefficient in data["coefficients"])
        assert data["residual_degrees_of_freedom"] == 32
        assert data["overall"]["df"] == 3
        assert data["checks"]
        assert "alpha = 0.01" in data["summary"]
        assert "Logistic regression" in data["summary"]

        saved = client.post(
            f"/api/tables/{table['id']}/saved-analyses",
            json={"analysis_key": "logistic-regression", "params": _params()},
        )
        assert saved.status_code == 201, saved.text
        detail = client.get(f"/api/saved-analyses/{saved.json()['id']}")
        assert detail.status_code == 200
        assert detail.json()["result"]["coefficients"][3]["term"] == "Dose"

        missing_body = client.post(f"/api/tables/{table['id']}/analyses/logistic-regression")
        assert missing_body.status_code == 422
        bad_confidence = client.post(
            f"/api/tables/{table['id']}/analyses/logistic-regression",
            json={**_params(), "confidence_level": 1.0},
        )
        assert bad_confidence.status_code == 422
        missing_reference = client.post(
            f"/api/tables/{table['id']}/analyses/logistic-regression",
            json={
                **_params(),
                "reference_levels": [{"column_index": 0, "level": "0"}],
            },
        )
        assert missing_reference.status_code == 422
        assert "needs an explicit reference level" in missing_reference.json()["detail"]

        wrong_kind = client.post(
            f"/api/projects/{project_id}/tables",
            json={"name": "Column data", "kind": "column"},
        ).json()
        wrong_response = client.post(
            f"/api/tables/{wrong_kind['id']}/analyses/logistic-regression",
            json=_params(),
        )
        assert wrong_response.status_code == 422

        bad_outcome = client.patch(
            f"/api/tables/{table['id']}/cells",
            json={"updates": [{"row": 0, "col": 0, "value": "other"}]},
        )
        assert bad_outcome.status_code == 200
        three_levels = client.post(
            f"/api/tables/{table['id']}/analyses/logistic-regression",
            json=_params(),
        )
        assert three_levels.status_code == 422
        assert "exactly two levels" in three_levels.json()["detail"]
