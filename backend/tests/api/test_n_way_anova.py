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


def _create_project(client, name: str = "N-way ANOVA") -> int:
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
    return {"response_column": 0, "factor_columns": [1, 2, 3], "alpha": 0.05}


def test_n_way_anova_endpoint_saved_analysis_and_recompute(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(client, project_id)
        response = client.post(
            f"/api/tables/{table['id']}/analyses/n-way-anova",
            json=_params(),
        )
        assert response.status_code == 200, response.text
        data = response.json()
        assert data["params"] == _params()
        assert data["response_column"] == 0
        assert data["response_title"] == "Y"
        assert data["n_rows_used"] == 16
        assert data["n_rows_excluded"] == 0
        assert [factor["column"] for factor in data["factors"]] == ["A", "B", "C"]
        assert data["effects"][0]["source"] == "A"
        assert data["effects"][-2]["source"] == "Residual"
        assert data["effects"][-1]["source"] == "Total"
        assert data["checks"]
        assert "3-way ANOVA" in data["summary"]

        saved = client.post(
            f"/api/tables/{table['id']}/saved-analyses",
            json={"analysis_key": "n-way-anova", "params": _params()},
        )
        assert saved.status_code == 201, saved.text
        detail = client.get(f"/api/saved-analyses/{saved.json()['id']}")
        assert detail.status_code == 200
        assert detail.json()["result"]["effects"][0]["source"] == "A"

        missing_body = client.post(f"/api/tables/{table['id']}/analyses/n-way-anova")
        assert missing_body.status_code == 422
        duplicate_factor = client.post(
            f"/api/tables/{table['id']}/analyses/n-way-anova",
            json={**_params(), "factor_columns": [1, 1, 2]},
        )
        assert duplicate_factor.status_code == 422
        assert "cannot repeat" in duplicate_factor.json()["detail"]
        response_as_factor = client.post(
            f"/api/tables/{table['id']}/analyses/n-way-anova",
            json={**_params(), "factor_columns": [0, 1, 2]},
        )
        assert response_as_factor.status_code == 422
        assert "cannot also be a factor" in response_as_factor.json()["detail"]
        too_few_factors = client.post(
            f"/api/tables/{table['id']}/analyses/n-way-anova",
            json={**_params(), "factor_columns": [1]},
        )
        assert too_few_factors.status_code == 422

        wrong_kind = client.post(
            f"/api/projects/{project_id}/tables",
            json={"name": "Column data", "kind": "column"},
        ).json()
        wrong_response = client.post(
            f"/api/tables/{wrong_kind['id']}/analyses/n-way-anova",
            json=_params(),
        )
        assert wrong_response.status_code == 422

        unchanged = client.patch(
            f"/api/tables/{table['id']}/cells",
            json={"updates": [{"row": 0, "col": 4, "value": "500"}]},
        )
        assert unchanged.status_code == 200
        after_unused = client.post(
            f"/api/tables/{table['id']}/analyses/n-way-anova",
            json=_params(),
        )
        assert after_unused.status_code == 200
        assert after_unused.json()["effects"] == data["effects"]

        changed = client.patch(
            f"/api/tables/{table['id']}/cells",
            json={"updates": [{"row": 0, "col": 0, "value": "20"}]},
        )
        assert changed.status_code == 200
        after_change = client.post(
            f"/api/tables/{table['id']}/analyses/n-way-anova",
            json=_params(),
        )
        assert after_change.status_code == 200
        assert after_change.json()["effects"] != data["effects"]

        constant_rows = [[row[0], "same", row[2], row[3], row[4]] for row in ROWS]
        constant = _create_table(client, project_id, rows=constant_rows)
        constant_response = client.post(
            f"/api/tables/{constant['id']}/analyses/n-way-anova",
            json=_params(),
        )
        assert constant_response.status_code == 422
        assert "at least two levels" in constant_response.json()["detail"]


def test_n_way_anova_endpoint_is_owner_scoped_in_multi_user_mode(app_factory) -> None:
    with app_factory("multi_user") as client:
        client.post("/api/auth/register", json={"username": "alice", "password": "password123"})
        client.post("/api/auth/login", json={"username": "alice", "password": "password123"})
        project_id = _create_project(client, "Alice project")
        table = _create_table(client, project_id)
        table_id = table["id"]
        assert (
            client.post(
                f"/api/tables/{table_id}/analyses/n-way-anova",
                json=_params(),
            ).status_code
            == 200
        )
        client.post("/api/auth/logout")

        client.post("/api/auth/register", json={"username": "bob", "password": "password456"})
        client.post("/api/auth/login", json={"username": "bob", "password": "password456"})
        assert (
            client.post(
                f"/api/tables/{table_id}/analyses/n-way-anova",
                json=_params(),
            ).status_code
            == 404
        )
