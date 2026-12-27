from __future__ import annotations

import pytest

from app.models import DataTable


@pytest.fixture
def app_factory(both_backends_app_factory):
    return both_backends_app_factory


def _create_project(client, name: str = "Subsets") -> int:
    response = client.post("/api/projects", json={"name": name})
    assert response.status_code == 201
    return int(response.json()["id"])


def _create_table(client, project_id: int) -> dict:
    created = client.post(
        f"/api/projects/{project_id}/tables",
        json={
            "name": "Patients",
            "kind": "multiple_variables",
            "row_count": 4,
            "columns": [
                {"title": "Age", "role": "value", "group": None},
                {"title": "Score", "role": "value", "group": None},
                {"title": "Total", "role": "value", "group": None, "formula": "[Age] + [Score]"},
            ],
        },
    )
    assert created.status_code == 201, created.text
    table = created.json()
    updated = client.patch(
        f"/api/tables/{table['id']}/cells",
        json={
            "updates": [
                {"row": 0, "col": 0, "value": "10"},
                {"row": 0, "col": 1, "value": "5"},
                {"row": 1, "col": 0, "value": "20"},
                {"row": 1, "col": 1, "value": "10"},
                {"row": 2, "col": 0, "value": "30"},
                {"row": 2, "col": 1, "value": "15"},
                {"row": 3, "col": 0, "value": "40"},
                {"row": 3, "col": 1, "value": "20"},
            ]
        },
    )
    assert updated.status_code == 200, updated.text
    return client.get(f"/api/tables/{table['id']}").json()


def _subset_params() -> dict:
    return {
        "name": "Filtered",
        "column_indices": [0, 1, 2],
        "row_selection": {"mode": "range", "row_start": 0, "row_end": 3},
        "conditions": [{"column_index": 0, "operator": "greater_than", "value": "10"}],
    }


def test_subset_creates_new_table_and_keeps_source(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(client, project_id)
        source_rows = table["rows"]
        assert source_rows[0] == ["10", "5", "15"]

        response = client.post(
            f"/api/tables/{table['id']}/subset",
            json=_subset_params(),
        )
        assert response.status_code == 201, response.text
        subset = response.json()
        assert subset["name"] == "Filtered"
        assert subset["project_id"] == project_id
        assert subset["kind"] == "multiple_variables"
        assert subset["columns"] == table["columns"]
        assert subset["rows"] == [
            ["20", "10", "30"],
            ["30", "15", "45"],
        ]
        assert client.get(f"/api/tables/{table['id']}").json()["rows"] == source_rows

        listed = client.get(f"/api/projects/{project_id}/tables").json()
        assert {item["name"] for item in listed} == {"Patients", "Filtered"}

        condition_on_unselected = client.post(
            f"/api/tables/{table['id']}/subset",
            json={
                "name": "Ages only",
                "column_indices": [0],
                "row_selection": {"mode": "indices", "row_indices": [2, 0]},
                "conditions": [
                    {"column_index": 1, "operator": "greater_than_or_equal", "value": "5"}
                ],
            },
        )
        assert condition_on_unselected.status_code == 201, condition_on_unselected.text
        assert condition_on_unselected.json()["columns"] == [
            {"title": "Age", "role": "value", "group": None}
        ]
        assert condition_on_unselected.json()["rows"] == [["30"], ["10"]]


def test_subset_keeps_formula_only_with_all_references_and_recomputes(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(client, project_id)
        response = client.post(
            f"/api/tables/{table['id']}/subset",
            json={
                "name": "All columns",
                "column_indices": [0, 1, 2],
                "row_selection": {"mode": "all"},
                "conditions": [],
            },
        )
        assert response.status_code == 201, response.text
        subset = response.json()
        assert subset["columns"][2]["formula"] == "[Age] + [Score]"
        assert subset["rows"] == table["rows"]

        with client.app.state.session_factory() as db:
            source = db.get(DataTable, table["id"])
            assert source is not None
            stale_rows = [list(row) for row in source.rows]
            stale_rows[0][2] = "999"
            source.rows = stale_rows
            db.commit()

        recomputed = client.post(
            f"/api/tables/{table['id']}/subset",
            json={
                "name": "Recomputed",
                "column_indices": [0, 1, 2],
                "row_selection": {"mode": "range", "row_start": 0, "row_end": 1},
                "conditions": [],
            },
        )
        assert recomputed.status_code == 201, recomputed.text
        assert recomputed.json()["rows"] == [["10", "5", "15"]]
        assert client.get(f"/api/tables/{table['id']}").json()["rows"][0][2] == "999"

        dropped_reference = client.post(
            f"/api/tables/{table['id']}/subset",
            json={
                "name": "Broken",
                "column_indices": [0, 2],
                "row_selection": {"mode": "all"},
                "conditions": [],
            },
        )
        assert dropped_reference.status_code == 422
        assert "refers to column 'Score'" in dropped_reference.json()["detail"]


def test_subset_validation_and_owner_scoping(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(client, project_id)
        endpoint = f"/api/tables/{table['id']}/subset"

        invalid_bodies = [
            {
                "name": "Bad",
                "column_indices": [],
                "row_selection": {"mode": "all"},
                "conditions": [],
            },
            {
                "name": "Bad",
                "column_indices": [0, 0],
                "row_selection": {"mode": "all"},
                "conditions": [],
            },
            {
                "name": "Bad",
                "column_indices": [9],
                "row_selection": {"mode": "all"},
                "conditions": [],
            },
            {
                "name": " ",
                "column_indices": [0],
                "row_selection": {"mode": "all"},
                "conditions": [],
            },
            {
                "name": "Bad",
                "column_indices": [0],
                "row_selection": {"mode": "range", "row_start": 3, "row_end": 2},
                "conditions": [],
            },
            {
                "name": "Bad",
                "column_indices": [0],
                "row_selection": {"mode": "range", "row_start": 0, "row_end": 5},
                "conditions": [],
            },
            {
                "name": "Bad",
                "column_indices": [0],
                "row_selection": {"mode": "indices", "row_indices": [0, 0]},
                "conditions": [],
            },
            {
                "name": "Bad",
                "column_indices": [0],
                "row_selection": {"mode": "all"},
                "conditions": [{"column_index": 0, "operator": "less_than", "value": "text"}],
            },
            {
                "name": "Bad",
                "column_indices": [0],
                "row_selection": {"mode": "all"},
                "conditions": [{"column_index": 0, "operator": "equals", "value": "  "}],
            },
            {
                "name": "Bad",
                "column_indices": [0],
                "row_selection": {"mode": "all"},
            },
        ]
        for body in invalid_bodies:
            response = client.post(endpoint, json=body)
            assert response.status_code == 422, body
        assert len(client.get(f"/api/projects/{project_id}/tables").json()) == 1

        wrong_kind = client.post(
            f"/api/projects/{project_id}/tables",
            json={"name": "XY", "kind": "xy"},
        ).json()
        bad_columns = client.post(
            f"/api/tables/{wrong_kind['id']}/subset",
            json={
                "name": "Only X",
                "column_indices": [0],
                "row_selection": {"mode": "all"},
                "conditions": [],
            },
        )
        assert bad_columns.status_code == 422
        assert "at least one X column and one Y column" in bad_columns.json()["detail"]

    with app_factory("multi_user") as client:
        client.post("/api/auth/register", json={"username": "alice", "password": "password123"})
        client.post("/api/auth/login", json={"username": "alice", "password": "password123"})
        project_id = _create_project(client, "Alice project")
        table = _create_table(client, project_id)
        table_id = table["id"]
        client.post("/api/auth/logout")

        client.post("/api/auth/register", json={"username": "bob", "password": "password456"})
        client.post("/api/auth/login", json={"username": "bob", "password": "password456"})
        assert (
            client.post(f"/api/tables/{table_id}/subset", json=_subset_params()).status_code == 404
        )
        client.post("/api/auth/logout")
        client.post("/api/auth/login", json={"username": "alice", "password": "password123"})
        assert len(client.get(f"/api/projects/{project_id}/tables").json()) == 1
