from __future__ import annotations

import pytest


@pytest.fixture
def app_factory(both_backends_app_factory):
    return both_backends_app_factory


def _create_project(client, name: str = "Reshape values") -> int:
    response = client.post("/api/projects", json={"name": name})
    assert response.status_code == 201
    return int(response.json()["id"])


def _create_table(
    client,
    project_id: int,
    *,
    name: str = "Raw",
    kind: str = "multiple_variables",
    columns: list[dict] | None = None,
    rows: list[list[str | None]] | None = None,
) -> dict:
    body: dict = {
        "name": name,
        "kind": kind,
        "row_count": len(rows) if rows is not None else 0,
        "columns": columns
        or [
            {"title": "Subject", "role": "value", "group": None},
            {"title": "Name", "role": "value", "group": None},
            {"title": "Value", "role": "value", "group": None},
        ],
    }
    created = client.post(f"/api/projects/{project_id}/tables", json=body)
    assert created.status_code == 201, created.text
    table = created.json()
    if rows is not None:
        updates = [
            {"row": row_index, "col": col_index, "value": value}
            for row_index, row in enumerate(rows)
            for col_index, value in enumerate(row)
            if value is not None
        ]
        if updates:
            patched = client.patch(f"/api/tables/{table['id']}/cells", json={"updates": updates})
            assert patched.status_code == 200, patched.text
        return client.get(f"/api/tables/{table['id']}").json()
    return table


def test_wide_to_long_creates_new_table_and_keeps_source(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(
            client,
            project_id,
            kind="column",
            columns=[
                {"title": "ID", "role": "value", "group": None},
                {"title": "A", "role": "value", "group": None},
                {"title": "B", "role": "value", "group": "Rep"},
            ],
            rows=[["r1", "1", None], ["r2", "2", "4"]],
        )
        source = client.get(f"/api/tables/{table['id']}").json()

        response = client.post(
            f"/api/tables/{table['id']}/wide-to-long",
            json={
                "name": "  Long  ",
                "key_column_indices": [0],
                "value_columns": [
                    {"source_column_index": 1, "label": "A"},
                    {"source_column_index": 2, "label": "  B  "},
                ],
                "name_column_title": " Measure ",
                "value_column_title": "Value",
            },
        )
        assert response.status_code == 201, response.text
        long_table = response.json()
        assert long_table["name"] == "Long"
        assert long_table["project_id"] == project_id
        assert long_table["kind"] == "multiple_variables"
        assert long_table["columns"] == [
            {"title": "ID", "role": "value", "group": None},
            {"title": "Measure", "role": "value", "group": None},
            {"title": "Value", "role": "value", "group": None},
        ]
        assert long_table["rows"] == [
            ["r1", "A", "1"],
            ["r1", "B", None],
            ["r2", "A", "2"],
            ["r2", "B", "4"],
        ]
        assert client.get(f"/api/tables/{table['id']}").json() == source

        listed = client.get(f"/api/projects/{project_id}/tables").json()
        assert {item["name"] for item in listed} == {"Raw", "Long"}


def test_wide_to_long_copies_calculated_values_without_formula(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(
            client,
            project_id,
            name="Calc",
            columns=[
                {"title": "A", "role": "value", "group": None},
                {
                    "title": "Double",
                    "role": "value",
                    "group": None,
                    "formula": "[A] * 2",
                },
            ],
            rows=[["3"]],
        )

        response = client.post(
            f"/api/tables/{table['id']}/wide-to-long",
            json={
                "name": "Long",
                "key_column_indices": [],
                "value_columns": [
                    {"source_column_index": 0, "label": "A"},
                    {"source_column_index": 1, "label": "Double"},
                ],
                "name_column_title": "Measure",
                "value_column_title": "Value",
            },
        )
        assert response.status_code == 201, response.text
        long_table = response.json()
        assert all("formula" not in column for column in long_table["columns"])
        assert long_table["rows"] == [["A", "3"], ["Double", "6"]]


def test_long_to_wide_creates_grouped_table_and_keeps_source(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(
            client,
            project_id,
            rows=[
                ["S1", "A", "1"],
                ["S1", "B", "2"],
                ["S2", "A", "3"],
                ["S2", "B", None],
            ],
        )
        source = client.get(f"/api/tables/{table['id']}").json()

        response = client.post(
            f"/api/tables/{table['id']}/long-to-wide",
            json={
                "name": "  Wide  ",
                "key_column_indices": [0],
                "name_column_index": 1,
                "value_column_index": 2,
            },
        )
        assert response.status_code == 201, response.text
        wide = response.json()
        assert wide["name"] == "Wide"
        assert wide["project_id"] == project_id
        assert wide["kind"] == "grouped"
        assert wide["columns"] == [
            {"title": "Subject", "role": "value", "group": None},
            {"title": "A", "role": "value", "group": "A"},
            {"title": "B", "role": "value", "group": "B"},
        ]
        assert wide["rows"] == [["S1", "1", "2"], ["S2", "3", None]]
        assert client.get(f"/api/tables/{table['id']}").json() == source

        listed = client.get(f"/api/projects/{project_id}/tables").json()
        assert {item["name"] for item in listed} == {"Raw", "Wide"}


def test_value_reshape_validation_and_owner_scoping(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(client, project_id, rows=[["S1", "A", "1"]])
        wide_endpoint = f"/api/tables/{table['id']}/wide-to-long"
        long_endpoint = f"/api/tables/{table['id']}/long-to-wide"
        valid_wide = {
            "name": "Long",
            "key_column_indices": [0],
            "value_columns": [{"source_column_index": 1, "label": "A"}],
            "name_column_title": "Measure",
            "value_column_title": "Value",
        }
        valid_long = {
            "name": "Wide",
            "key_column_indices": [0],
            "name_column_index": 1,
            "value_column_index": 2,
        }

        invalid_wide = [
            {**valid_wide, "name": "   "},
            {**valid_wide, "value_columns": []},
            {**valid_wide, "value_columns": [{"source_column_index": 1, "label": "  "}]},
            {**valid_wide, "value_columns": [{"source_column_index": 9, "label": "X"}]},
            {**valid_wide, "key_column_indices": [0, 9]},
            {
                **valid_wide,
                "value_columns": [
                    {"source_column_index": 1, "label": "A"},
                    {"source_column_index": 1, "label": "B"},
                ],
            },
            {
                **valid_wide,
                "value_columns": [
                    {"source_column_index": 0, "label": "S"},
                    {"source_column_index": 1, "label": "A"},
                ],
            },
            {
                **valid_wide,
                "value_columns": [
                    {"source_column_index": 1, "label": "A"},
                    {"source_column_index": 2, "label": " A "},
                ],
            },
            {**valid_wide, "name_column_title": "   "},
            {**valid_wide, "value_column_title": "   "},
            {
                **valid_wide,
                "value_columns": [{"source_column_index": 0, "label": "S"}],
                "key_column_indices": [],
            },
            {**valid_wide, "value_columns": [{"source_column_index": 1, "label": "A"}]},
        ]
        for body in invalid_wide:
            response = client.post(wide_endpoint, json=body)
            assert response.status_code == 422, body

        invalid_long = [
            {**valid_long, "name": "   "},
            {**valid_long, "key_column_indices": [0, 0]},
            {**valid_long, "key_column_indices": [1]},
            {**valid_long, "key_column_indices": [2]},
            {**valid_long, "name_column_index": 7},
            {**valid_long, "value_column_index": 7},
            {**valid_long, "name_column_index": 1, "value_column_index": 1},
            {**valid_long, "key_column_indices": []},
        ]
        for body in invalid_long:
            response = client.post(long_endpoint, json=body)
            assert response.status_code == 422, body
        assert len(client.get(f"/api/projects/{project_id}/tables").json()) == 1

        blank_name_table = _create_table(
            client,
            project_id,
            name="Blank name",
            rows=[["S1", "", "1"]],
        )
        response = client.post(
            f"/api/tables/{blank_name_table['id']}/long-to-wide", json=valid_long
        )
        assert response.status_code == 422
        assert "name cell is blank" in response.json()["detail"]

    with app_factory("multi_user") as client:
        client.post("/api/auth/register", json={"username": "alice", "password": "password123"})
        client.post("/api/auth/login", json={"username": "alice", "password": "password123"})
        project_id = _create_project(client, "Alice project")
        table = _create_table(client, project_id, rows=[["S1", "A", "1"]])
        table_id = table["id"]
        client.post("/api/auth/logout")

        client.post("/api/auth/register", json={"username": "bob", "password": "password456"})
        client.post("/api/auth/login", json={"username": "bob", "password": "password456"})
        wide_body = {
            "name": "Hijack",
            "key_column_indices": [0],
            "value_columns": [{"source_column_index": 1, "label": "A"}],
            "name_column_title": "Measure",
            "value_column_title": "Value",
        }
        long_body = {
            "name": "Hijack",
            "key_column_indices": [0],
            "name_column_index": 1,
            "value_column_index": 2,
        }
        assert (
            client.post(f"/api/tables/{table_id}/wide-to-long", json=wide_body).status_code == 404
        )
        assert (
            client.post(f"/api/tables/{table_id}/long-to-wide", json=long_body).status_code == 404
        )
        client.post("/api/auth/logout")
        client.post("/api/auth/login", json={"username": "alice", "password": "password123"})
        assert len(client.get(f"/api/projects/{project_id}/tables").json()) == 1
