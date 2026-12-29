from __future__ import annotations

import pytest

ROWS: list[list[str]] = []
for _a in ("a1", "a2"):
    for _b in ("b1", "b2"):
        for _c in ("c1", "c2"):
            for _rep in range(2):
                _value = (
                    10.0
                    + (4.5 if _a == "a2" else 0.0)
                    + (3.0 if _b == "b2" else 0.0)
                    + (2.0 if _c == "c2" else 0.0)
                    + (1.1 if _a == "a2" and _b == "b2" and _c == "c2" else 0.0)
                    + 0.2 * _rep
                )
                ROWS.append([f"{_value:.12g}", _a, _b, _c, "unused"])


@pytest.fixture
def app_factory(both_backends_app_factory):
    return both_backends_app_factory


def _create_project(client, name: str = "N-way ANOVA means") -> int:
    response = client.post("/api/projects", json={"name": name})
    assert response.status_code == 201
    return int(response.json()["id"])


def _create_table(client, project_id: int, rows: list[list[str]] | None = None) -> dict:
    created = client.post(
        f"/api/projects/{project_id}/tables",
        json={
            "name": "Factor experiment",
            "kind": "multiple_variables",
            "columns": [
                {"title": "Y", "role": "value", "group": None},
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
        "response_column": 0,
        "factor_columns": [1, 2, 3],
        "margins": [[0], [0, 1]],
        "confidence_level": 0.95,
        "weights": "proportional",
    }


def test_n_way_anova_means_endpoint_saved_analysis_and_recompute(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(client, project_id)
        response = client.post(
            f"/api/tables/{table['id']}/analyses/n-way-anova-means",
            json=_params(),
        )
        assert response.status_code == 200, response.text
        data = response.json()
        assert data["params"] == _params()
        assert data["response_column"] == 0
        assert data["response_title"] == "Y"
        assert data["n_rows_used"] == 16
        assert data["n_rows_excluded"] == 0
        assert data["residual_df"] == 8
        assert data["residual_ms"] is not None
        assert [factor["column"] for factor in data["factors"]] == ["A", "B", "C"]
        assert [mean["source"] for mean in data["means"]] == [
            "A",
            "A",
            "A x B",
            "A x B",
            "A x B",
            "A x B",
        ]
        assert all(mean["available"] for mean in data["means"])
        assert all(mean["ci_lower"] < mean["estimate"] < mean["ci_upper"] for mean in data["means"])
        assert data["checks"]
        assert "proportional weights" in data["summary"]

        saved = client.post(
            f"/api/tables/{table['id']}/saved-analyses",
            json={"analysis_key": "n-way-anova-means", "params": _params()},
        )
        assert saved.status_code == 201, saved.text
        detail = client.get(f"/api/saved-analyses/{saved.json()['id']}")
        assert detail.status_code == 200
        assert detail.json()["result"]["means"] == data["means"]

        missing_body = client.post(f"/api/tables/{table['id']}/analyses/n-way-anova-means")
        assert missing_body.status_code == 422
        duplicate_factor = client.post(
            f"/api/tables/{table['id']}/analyses/n-way-anova-means",
            json={**_params(), "factor_columns": [1, 1, 2]},
        )
        assert duplicate_factor.status_code == 422
        assert "cannot repeat" in duplicate_factor.json()["detail"]
        response_as_factor = client.post(
            f"/api/tables/{table['id']}/analyses/n-way-anova-means",
            json={**_params(), "factor_columns": [0, 1, 2]},
        )
        assert response_as_factor.status_code == 422
        assert "cannot also be a factor" in response_as_factor.json()["detail"]
        bad_margin = client.post(
            f"/api/tables/{table['id']}/analyses/n-way-anova-means",
            json={**_params(), "margins": [[1, 0]]},
        )
        assert bad_margin.status_code == 422
        assert "increasing order" in bad_margin.json()["detail"]
        duplicate_margin = client.post(
            f"/api/tables/{table['id']}/analyses/n-way-anova-means",
            json={**_params(), "margins": [[0], [0]]},
        )
        assert duplicate_margin.status_code == 422
        assert "Margins cannot repeat" in duplicate_margin.json()["detail"]
        too_few_factors = client.post(
            f"/api/tables/{table['id']}/analyses/n-way-anova-means",
            json={**_params(), "factor_columns": [1]},
        )
        assert too_few_factors.status_code == 422

        wrong_kind = client.post(
            f"/api/projects/{project_id}/tables",
            json={"name": "Column data", "kind": "column"},
        ).json()
        wrong_response = client.post(
            f"/api/tables/{wrong_kind['id']}/analyses/n-way-anova-means",
            json=_params(),
        )
        assert wrong_response.status_code == 422

        unchanged = client.patch(
            f"/api/tables/{table['id']}/cells",
            json={"updates": [{"row": 0, "col": 4, "value": "500"}]},
        )
        assert unchanged.status_code == 200
        after_unused = client.post(
            f"/api/tables/{table['id']}/analyses/n-way-anova-means",
            json=_params(),
        )
        assert after_unused.status_code == 200
        assert after_unused.json()["means"] == data["means"]

        changed = client.patch(
            f"/api/tables/{table['id']}/cells",
            json={"updates": [{"row": 0, "col": 0, "value": "20"}]},
        )
        assert changed.status_code == 200
        after_change = client.post(
            f"/api/tables/{table['id']}/analyses/n-way-anova-means",
            json=_params(),
        )
        assert after_change.status_code == 200
        assert after_change.json()["means"] != data["means"]


def test_n_way_anova_means_endpoint_is_owner_scoped_in_multi_user_mode(app_factory) -> None:
    with app_factory("multi_user") as client:
        client.post("/api/auth/register", json={"username": "alice", "password": "password123"})
        client.post("/api/auth/login", json={"username": "alice", "password": "password123"})
        project_id = _create_project(client, "Alice project")
        table = _create_table(client, project_id)
        table_id = table["id"]
        assert (
            client.post(
                f"/api/tables/{table_id}/analyses/n-way-anova-means",
                json=_params(),
            ).status_code
            == 200
        )
        client.post("/api/auth/logout")

        client.post("/api/auth/register", json={"username": "bob", "password": "password456"})
        client.post("/api/auth/login", json={"username": "bob", "password": "password456"})
        assert (
            client.post(
                f"/api/tables/{table_id}/analyses/n-way-anova-means",
                json=_params(),
            ).status_code
            == 404
        )
