from __future__ import annotations

import pytest

ROWS: list[list[str]] = [
    ["1.2", "2.1", "5.0", "9.1"],
    ["2.4", "3.9", "4.1", "8.2"],
    ["3.1", "4.8", "3.9", "7.3"],
    ["4.5", "5.9", "2.8", "6.4"],
    ["2.8", "3.2", "4.6", "5.5"],
    ["5.2", "6.1", "2.1", "4.6"],
    ["3.9", "3.5", "4.0", "3.7"],
    ["4.8", "6.4", "2.6", "2.8"],
]


@pytest.fixture
def app_factory(both_backends_app_factory):
    return both_backends_app_factory


def _create_project(client, name: str = "PCA") -> int:
    response = client.post("/api/projects", json={"name": name})
    assert response.status_code == 201
    return int(response.json()["id"])


def _create_table(client, project_id: int, rows: list[list[str]] | None = None) -> dict:
    created = client.post(
        f"/api/projects/{project_id}/tables",
        json={
            "name": "Measurements",
            "kind": "multiple_variables",
            "columns": [
                {"title": "A", "role": "value", "group": None},
                {"title": "B", "role": "value", "group": None},
                {"title": "C", "role": "value", "group": None},
                {"title": "Unused", "role": "value", "group": None},
            ],
        },
    )
    assert created.status_code == 201, created.text
    updated = client.patch(
        f"/api/tables/{created.json()['id']}",
        json={"rows": ROWS if rows is None else rows},
    )
    assert updated.status_code == 200, updated.text
    return updated.json()


def _params() -> dict:
    return {
        "column_indices": [0, 1, 2],
        "components": 2,
        "parallel_analysis": True,
        "parallel_replicates": 20,
        "parallel_percentile": 95,
        "seed": 7,
    }


def test_pca_endpoint_saved_analysis_and_recompute(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(client, project_id)
        response = client.post(
            f"/api/tables/{table['id']}/analyses/pca",
            json=_params(),
        )
        assert response.status_code == 200, response.text
        data = response.json()
        assert data["params"] == _params()
        assert data["available"] is True
        assert data["n_rows_used"] == 8
        assert data["n_rows_excluded"] == 0
        assert data["column_indices"] == [0, 1, 2]
        assert data["column_titles"] == ["A", "B", "C"]
        assert data["available_components"] == 3
        assert data["reported_components"] == 2
        assert len(data["eigenvalues"]) == 3
        assert [entry["component"] for entry in data["eigenvalues"]] == [1, 2, 3]
        assert data["kaiser"]["threshold"] == 1.0
        assert data["parallel_analysis"]["available"] is True
        assert data["parallel_analysis"]["replicates"] == 20
        assert data["parallel_analysis"]["percentile"] == 95.0
        assert data["parallel_analysis"]["seed"] == 7
        assert len(data["loadings"]) == 2
        assert len(data["scores"]) == 8
        assert data["scree_plot"] is not None
        assert data["loadings_plot"] is not None
        assert data["biplot"] is not None
        assert data["checks"]
        assert "Principal component analysis" in data["summary"]
        assert "Kaiser" in data["summary"]

        saved = client.post(
            f"/api/tables/{table['id']}/saved-analyses",
            json={"analysis_key": "pca", "params": _params()},
        )
        assert saved.status_code == 201, saved.text
        detail = client.get(f"/api/saved-analyses/{saved.json()['id']}")
        assert detail.status_code == 200
        saved_result = detail.json()["result"]
        assert saved_result["eigenvalues"][0]["eigenvalue"] == data["eigenvalues"][0]["eigenvalue"]
        assert saved_result["biplot"] is not None

        missing_body = client.post(f"/api/tables/{table['id']}/analyses/pca")
        assert missing_body.status_code == 422
        bad_components = client.post(
            f"/api/tables/{table['id']}/analyses/pca",
            json={**_params(), "components": 4},
        )
        assert bad_components.status_code == 422
        assert "cannot be more than" in bad_components.json()["detail"]
        bad_percentile = client.post(
            f"/api/tables/{table['id']}/analyses/pca",
            json={**_params(), "parallel_percentile": 100},
        )
        assert bad_percentile.status_code == 422

        wrong_kind = client.post(
            f"/api/projects/{project_id}/tables",
            json={"name": "Column data", "kind": "column"},
        ).json()
        wrong_response = client.post(
            f"/api/tables/{wrong_kind['id']}/analyses/pca",
            json=_params(),
        )
        assert wrong_response.status_code == 422

        unchanged = client.patch(
            f"/api/tables/{table['id']}/cells",
            json={"updates": [{"row": 0, "col": 3, "value": "500"}]},
        )
        assert unchanged.status_code == 200
        after_unused = client.post(
            f"/api/tables/{table['id']}/analyses/pca",
            json=_params(),
        )
        assert after_unused.status_code == 200
        assert after_unused.json()["eigenvalues"] == data["eigenvalues"]

        changed = client.patch(
            f"/api/tables/{table['id']}/cells",
            json={"updates": [{"row": 0, "col": 0, "value": "20"}]},
        )
        assert changed.status_code == 200
        after_change = client.post(
            f"/api/tables/{table['id']}/analyses/pca",
            json=_params(),
        )
        assert after_change.status_code == 200
        assert after_change.json()["eigenvalues"] != data["eigenvalues"]

        constant_rows = [[str(index), "5", str(index + 1), "0"] for index in range(6)]
        constant = _create_table(client, project_id, rows=constant_rows)
        constant_response = client.post(
            f"/api/tables/{constant['id']}/analyses/pca",
            json={**_params(), "parallel_analysis": False},
        )
        assert constant_response.status_code == 200
        constant_data = constant_response.json()
        assert constant_data["available"] is False
        assert "zero variance" in constant_data["note"]
        assert constant_data["eigenvalues"] == []
        assert constant_data["scree_plot"] is None
        assert constant_data["loadings_plot"] is None
        assert constant_data["biplot"] is None


def test_pca_endpoint_is_owner_scoped_in_multi_user_mode(app_factory) -> None:
    with app_factory("multi_user") as client:
        client.post("/api/auth/register", json={"username": "alice", "password": "password123"})
        client.post("/api/auth/login", json={"username": "alice", "password": "password123"})
        project_id = _create_project(client, "Alice project")
        table = _create_table(client, project_id)
        table_id = table["id"]
        assert (
            client.post(f"/api/tables/{table_id}/analyses/pca", json=_params()).status_code == 200
        )
        client.post("/api/auth/logout")

        client.post("/api/auth/register", json={"username": "bob", "password": "password456"})
        client.post("/api/auth/login", json={"username": "bob", "password": "password456"})
        assert (
            client.post(f"/api/tables/{table_id}/analyses/pca", json=_params()).status_code == 404
        )
