from __future__ import annotations

import pytest


@pytest.fixture
def app_factory(both_backends_app_factory):
    return both_backends_app_factory


def _create_project(client, name: str = "Multiple variables") -> int:
    response = client.post("/api/projects", json={"name": name})
    assert response.status_code == 201
    return int(response.json()["id"])


def test_multiple_variables_table_defaults_validation_and_import(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        created = client.post(
            f"/api/projects/{project_id}/tables",
            json={"name": "Patient data", "kind": "multiple_variables"},
        )
        assert created.status_code == 201, created.text
        table = created.json()
        assert table["kind"] == "multiple_variables"
        assert table["columns"] == [
            {"title": "Column 1", "role": "value", "group": None},
            {"title": "Column 2", "role": "value", "group": None},
            {"title": "Column 3", "role": "value", "group": None},
        ]
        assert len(table["rows"]) == 10
        assert all(len(row) == 3 and all(cell is None for cell in row) for row in table["rows"])
        table_id = table["id"]

        listed = client.get(f"/api/projects/{project_id}/tables")
        assert listed.status_code == 200
        assert listed.json()[0]["kind"] == "multiple_variables"
        assert listed.json()[0]["column_count"] == 3
        assert listed.json()[0]["row_count"] == 10

        bad_role = client.post(
            f"/api/projects/{project_id}/tables",
            json={
                "name": "Bad",
                "kind": "multiple_variables",
                "columns": [
                    {"title": "X", "role": "x", "group": None},
                    {"title": "Y", "role": "value", "group": None},
                ],
            },
        )
        assert bad_role.status_code == 422
        assert "value columns" in bad_role.json()["detail"]

        patched_columns = client.patch(
            f"/api/tables/{table_id}",
            json={
                "columns": [
                    {"title": "Age", "role": "value", "group": None},
                    {"title": "Sex", "role": "value", "group": None},
                ]
            },
        )
        assert patched_columns.status_code == 200, patched_columns.text
        assert patched_columns.json()["columns"] == [
            {"title": "Age", "role": "value", "group": None},
            {"title": "Sex", "role": "value", "group": None},
        ]
        assert all(row == [None, None] for row in patched_columns.json()["rows"])

        bad_patch = client.patch(
            f"/api/tables/{table_id}",
            json={"columns": [{"title": "Age", "role": "label", "group": None}]},
        )
        assert bad_patch.status_code == 422

        rows = client.patch(
            f"/api/tables/{table_id}",
            json={"rows": [["34", "Male"], ["29", "Female"]]},
        )
        assert rows.status_code == 200, rows.text
        assert rows.json()["rows"] == [["34", "Male"], ["29", "Female"]]

        cells = client.patch(
            f"/api/tables/{table_id}/cells",
            json={
                "updates": [
                    {"row": 0, "col": 0, "value": "35.5"},
                    {"row": 0, "col": 1, "value": "Other"},
                    {"row": 1, "col": 1, "value": None},
                ]
            },
        )
        assert cells.status_code == 200, cells.text
        fetched = client.get(f"/api/tables/{table_id}").json()
        assert fetched["rows"] == [["35.5", "Other"], ["29", None]]

        imported = client.post(
            f"/api/projects/{project_id}/tables/import",
            json={
                "name": "Imported patients",
                "kind": "multiple_variables",
                "csv_text": "Age,Sex,Score\n34,Male,8.1\n29,Female,9.2\n",
                "has_header": True,
            },
        )
        assert imported.status_code == 201, imported.text
        imported_table = imported.json()
        assert imported_table["kind"] == "multiple_variables"
        assert imported_table["columns"] == [
            {"title": "Age", "role": "value", "group": None},
            {"title": "Sex", "role": "value", "group": None},
            {"title": "Score", "role": "value", "group": None},
        ]
        assert imported_table["rows"] == [["34", "Male", "8.1"], ["29", "Female", "9.2"]]

        renamed = client.patch(f"/api/tables/{table_id}", json={"name": "Renamed"})
        assert renamed.status_code == 200
        deleted = client.delete(f"/api/tables/{table_id}")
        assert deleted.status_code == 204
        assert client.get(f"/api/tables/{table_id}").status_code == 404


def test_multiple_variables_table_is_owner_scoped(app_factory) -> None:
    with app_factory("multi_user") as client:
        client.post("/api/auth/register", json={"username": "alice", "password": "password123"})
        client.post("/api/auth/login", json={"username": "alice", "password": "password123"})
        project_id = _create_project(client, "Alice project")
        table = client.post(
            f"/api/projects/{project_id}/tables",
            json={"name": "Alice data", "kind": "multiple_variables"},
        ).json()
        table_id = table["id"]
        client.post("/api/auth/logout")

        client.post("/api/auth/register", json={"username": "bob", "password": "password456"})
        client.post("/api/auth/login", json={"username": "bob", "password": "password456"})
        assert client.get(f"/api/tables/{table_id}").status_code == 404
        assert client.patch(f"/api/tables/{table_id}", json={"name": "Hijacked"}).status_code == 404
        assert (
            client.patch(
                f"/api/tables/{table_id}/cells",
                json={"updates": [{"row": 0, "col": 0, "value": "1"}]},
            ).status_code
            == 404
        )
        assert client.delete(f"/api/tables/{table_id}").status_code == 404
        assert (
            client.post(
                f"/api/projects/{project_id}/tables",
                json={"name": "X", "kind": "multiple_variables"},
            ).status_code
            == 404
        )
        client.post("/api/auth/logout")

        client.post("/api/auth/login", json={"username": "alice", "password": "password123"})
        fetched = client.get(f"/api/tables/{table_id}").json()
        assert fetched["kind"] == "multiple_variables"
        assert fetched["columns"][0]["title"] == "Column 1"
