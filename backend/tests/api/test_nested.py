from __future__ import annotations

import pytest


@pytest.fixture
def app_factory(both_backends_app_factory):
    return both_backends_app_factory


def _create_project(client, name: str = "Nested") -> int:
    response = client.post("/api/projects", json={"name": name})
    assert response.status_code == 201
    return int(response.json()["id"])


def _create_table(client, project_id: int) -> dict:
    created = client.post(
        f"/api/projects/{project_id}/tables",
        json={
            "name": "Groups",
            "kind": "grouped",
            "columns": [
                {"title": "A1", "role": "value", "group": "A"},
                {"title": "A2", "role": "value", "group": "A"},
                {"title": "B1", "role": "value", "group": "B"},
                {"title": "B2", "role": "value", "group": "B"},
            ],
        },
    )
    assert created.status_code == 201, created.text
    updated = client.patch(
        f"/api/tables/{created.json()['id']}",
        json={"rows": [["1", "2", "5", "6"], ["3", "4", "7", "8"], ["2", "3", "6", "7"]]},
    )
    assert updated.status_code == 200, updated.text
    return updated.json()


def _params() -> dict:
    return {"alpha": 0.05, "confidence_level": 0.95, "adjustment": "holm", "reml": False}


def test_nested_endpoint_smoke(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(client, project_id)
        response = client.post(
            f"/api/tables/{table['id']}/analyses/nested",
            json=_params(),
        )
        assert response.status_code == 200, response.text
        data = response.json()
        assert data["table_id"] == table["id"]
        assert data["params"] == _params()
        assert data["rows"]["groups"] == 2
        assert data["rows"]["subcolumns"] == 4
        assert data["rows"]["observations"] == 12
        assert isinstance(data["fixed_effects"], list) and len(data["fixed_effects"]) == 2
        assert isinstance(data["variance_components"], list) and len(data["variance_components"]) == 2
        assert "available" in data["omnibus"]
        assert "available" in data["likelihood_ratio"]
        assert isinstance(data["residual_normality"], dict)
        assert isinstance(data["residual_homogeneity"], dict)
        assert isinstance(data["checks"], list) and data["checks"]
        assert "Nested mixed model" in data["summary"]
        assert data["rows"]["missing_cells"] == 0
        assert data["aic"] is not None
        assert data["bic"] is not None
