from __future__ import annotations

import pytest


@pytest.fixture
def app_factory(both_backends_app_factory):
    return both_backends_app_factory


def _create_project(client, name: str = "Experiment") -> int:
    response = client.post("/api/projects", json={"name": name})
    assert response.status_code == 201
    return int(response.json()["id"])


def test_table_create_list_get_update_delete(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        created = client.post(
            f"/api/projects/{project_id}/tables", json={"name": "Raw data", "kind": "column"}
        )
        assert created.status_code == 201
        table = created.json()
        assert table["name"] == "Raw data"
        assert table["kind"] == "column"
        assert table["columns"] == [
            {"title": "Column 1", "role": "value", "group": None},
            {"title": "Column 2", "role": "value", "group": None},
        ]
        assert len(table["rows"]) == 10
        assert all(len(row) == 2 and all(cell is None for cell in row) for row in table["rows"])

        listed = client.get(f"/api/projects/{project_id}/tables")
        assert listed.status_code == 200
        assert listed.json() == [
            {
                "id": table["id"],
                "project_id": project_id,
                "name": "Raw data",
                "kind": "column",
                "entry_mode": "raw",
                "summary_sd_kind": None,
                "column_count": 2,
                "row_count": 10,
                "created_at": table["created_at"],
                "updated_at": table["updated_at"],
            }
        ]

        fetched = client.get(f"/api/tables/{table['id']}")
        assert fetched.status_code == 200
        assert fetched.json()["rows"] == table["rows"]

        renamed = client.patch(f"/api/tables/{table['id']}", json={"name": "Renamed"})
        assert renamed.status_code == 200
        assert renamed.json()["name"] == "Renamed"

        deleted = client.delete(f"/api/tables/{table['id']}")
        assert deleted.status_code == 204
        assert client.get(f"/api/tables/{table['id']}").status_code == 404
        assert client.get(f"/api/projects/{project_id}/tables").json() == []


def test_table_defaults_per_kind_and_custom_size(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        xy = client.post(
            f"/api/projects/{project_id}/tables",
            json={"name": "Curve", "kind": "xy", "row_count": 3},
        ).json()
        assert xy["columns"] == [
            {"title": "X", "role": "x", "group": None},
            {"title": "Y1", "role": "y", "group": None},
        ]
        assert len(xy["rows"]) == 3

        grouped = client.post(
            f"/api/projects/{project_id}/tables", json={"name": "Groups", "kind": "grouped"}
        ).json()
        assert grouped["columns"][0]["title"] == "Group 1"
        assert grouped["columns"][1]["title"] == "Group 2"

        custom = client.post(
            f"/api/projects/{project_id}/tables",
            json={
                "name": "Replicates",
                "kind": "column",
                "row_count": 2,
                "columns": [
                    {"title": "Control", "role": "value", "group": "Set A"},
                    {"title": "Control", "role": "value", "group": "Set A"},
                    {"title": "Treated", "role": "value", "group": "Set B"},
                ],
            },
        )
        assert custom.status_code == 201
        assert len(custom.json()["columns"]) == 3
        assert custom.json()["columns"][1]["group"] == "Set A"


def test_table_column_and_row_structure_updates(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = client.post(
            f"/api/projects/{project_id}/tables",
            json={"name": "Data", "kind": "column", "row_count": 2},
        ).json()
        table_id = table["id"]

        cells = client.patch(
            f"/api/tables/{table_id}/cells",
            json={
                "updates": [
                    {"row": 0, "col": 0, "value": "10"},
                    {"row": 0, "col": 1, "value": "20"},
                    {"row": 1, "col": 1, "value": "40"},
                ]
            },
        )
        assert cells.status_code == 200
        assert cells.json()["applied"] == 3
        assert client.get(f"/api/tables/{table_id}").json()["rows"] == [
            ["10", "20"],
            [None, "40"],
        ]

        cleared = client.patch(
            f"/api/tables/{table_id}/cells",
            json={"updates": [{"row": 1, "col": 1, "value": None}]},
        )
        assert cleared.status_code == 200
        assert client.get(f"/api/tables/{table_id}").json()["rows"][1] == [None, None]

        # Adding a column pads existing rows with None.
        resized = client.patch(
            f"/api/tables/{table_id}",
            json={
                "columns": [
                    {"title": "A", "role": "value", "group": None},
                    {"title": "B", "role": "value", "group": "Replicate 1"},
                    {"title": "C", "role": "value", "group": "Replicate 1"},
                ]
            },
        )
        assert resized.status_code == 200
        assert resized.json()["rows"] == [["10", "20", None], [None, None, None]]

        # Replacing rows requires the current column count.
        bad_rows = client.patch(f"/api/tables/{table_id}", json={"rows": [["1", "2"]]})
        assert bad_rows.status_code == 422
        assert "expected 3" in bad_rows.json()["detail"]

        good_rows = client.patch(
            f"/api/tables/{table_id}",
            json={"rows": [["1", "2", "3"], ["4", None, "6"], ["7", "8", "9"]]},
        )
        assert good_rows.status_code == 200
        assert len(good_rows.json()["rows"]) == 3


def test_table_validation_errors(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        base = f"/api/projects/{project_id}/tables"
        assert (
            client.post(
                base,
                json={
                    "name": "Bad",
                    "kind": "xy",
                    "columns": [
                        {"title": "A", "role": "value", "group": None},
                        {"title": "B", "role": "y", "group": None},
                    ],
                },
            ).status_code
            == 422
        )
        assert (
            client.post(
                base,
                json={
                    "name": "Bad",
                    "kind": "column",
                    "columns": [
                        {"title": "A", "role": "x", "group": None},
                    ],
                },
            ).status_code
            == 422
        )
        assert client.post(base, json={"name": "Bad", "kind": "bogus"}).status_code == 422
        assert client.get("/api/projects/999/tables").status_code == 404
        assert (
            client.post(
                "/api/projects/999/tables", json={"name": "X", "kind": "column"}
            ).status_code
            == 404
        )

        table = client.post(base, json={"name": "Data", "kind": "column"}).json()
        out_of_bounds = client.patch(
            f"/api/tables/{table['id']}/cells",
            json={"updates": [{"row": 99, "col": 0, "value": "1"}]},
        )
        assert out_of_bounds.status_code == 422
        assert "outside the table" in out_of_bounds.json()["detail"]
        assert client.get(f"/api/tables/{table['id']}").json()["rows"][0] == [None, None]

        xy = client.post(base, json={"name": "XY", "kind": "xy"}).json()
        missing_x = client.patch(
            f"/api/tables/{xy['id']}",
            json={"columns": [{"title": "A", "role": "value", "group": None}]},
        )
        assert missing_x.status_code == 422
        only_y = client.patch(
            f"/api/tables/{xy['id']}",
            json={"columns": [{"title": "Y", "role": "y", "group": None}]},
        )
        assert only_y.status_code == 422
        assert client.patch(f"/api/tables/{table['id']}", json={"name": ""}).status_code == 422


def test_csv_import(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        imported = client.post(
            f"/api/projects/{project_id}/tables/import",
            json={
                "name": "Imported",
                "kind": "xy",
                "csv_text": "Dose,Response,Rep2\n0,1,2\n1,3,\n2,5,6\n",
                "has_header": True,
                "delimiter": "auto",
            },
        )
        assert imported.status_code == 201
        table = imported.json()
        assert table["columns"] == [
            {"title": "Dose", "role": "x", "group": None},
            {"title": "Response", "role": "y", "group": None},
            {"title": "Rep2", "role": "y", "group": None},
        ]
        assert table["rows"] == [["0", "1", "2"], ["1", "3", None], ["2", "5", "6"]]

        no_header = client.post(
            f"/api/projects/{project_id}/tables/import",
            json={
                "name": "TSV",
                "kind": "column",
                "csv_text": "1\t2\n3\t4\n",
                "has_header": False,
            },
        )
        assert no_header.status_code == 201
        assert no_header.json()["columns"][0]["title"] == "Column 1"
        assert no_header.json()["rows"] == [["1", "2"], ["3", "4"]]

        bad = client.post(
            f"/api/projects/{project_id}/tables/import",
            json={"name": "Empty", "kind": "column", "csv_text": "   "},
        )
        assert bad.status_code == 422
        assert "empty" in bad.json()["detail"].lower()

        single_col_xy = client.post(
            f"/api/projects/{project_id}/tables/import",
            json={"name": "Bad XY", "kind": "xy", "csv_text": "X\n1\n2\n"},
        )
        assert single_col_xy.status_code == 422
        assert "at least one X" in single_col_xy.json()["detail"]


def test_deleting_project_deletes_tables(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = client.post(
            f"/api/projects/{project_id}/tables", json={"name": "Data", "kind": "column"}
        ).json()
        assert client.delete(f"/api/projects/{project_id}").status_code == 204
        assert client.get(f"/api/tables/{table['id']}").status_code == 404


def test_tables_are_isolated_between_users(app_factory) -> None:
    with app_factory("multi_user") as client:
        client.post("/api/auth/register", json={"username": "alice", "password": "password123"})
        client.post("/api/auth/login", json={"username": "alice", "password": "password123"})
        project_id = _create_project(client, "Alice project")
        table = client.post(
            f"/api/projects/{project_id}/tables", json={"name": "Alice data", "kind": "column"}
        ).json()
        table_id = table["id"]
        client.post("/api/auth/logout")

        client.post("/api/auth/register", json={"username": "bob", "password": "password456"})
        client.post("/api/auth/login", json={"username": "bob", "password": "password456"})
        assert client.get(f"/api/projects/{project_id}/tables").status_code == 404
        assert (
            client.post(
                f"/api/projects/{project_id}/tables", json={"name": "X", "kind": "column"}
            ).status_code
            == 404
        )
        assert (
            client.post(
                f"/api/projects/{project_id}/tables/import",
                json={"name": "X", "kind": "column", "csv_text": "a\n1\n"},
            ).status_code
            == 404
        )
        assert client.get(f"/api/tables/{table_id}").status_code == 404
        assert client.patch(f"/api/tables/{table_id}", json={"name": "Hijacked"}).status_code == 404
        assert (
            client.patch(
                f"/api/tables/{table_id}/cells",
                json={"updates": [{"row": 0, "col": 0, "value": "99"}]},
            ).status_code
            == 404
        )
        assert client.delete(f"/api/tables/{table_id}").status_code == 404
        client.post("/api/auth/logout")

        client.post("/api/auth/login", json={"username": "alice", "password": "password123"})
        fetched = client.get(f"/api/tables/{table_id}").json()
        assert fetched["name"] == "Alice data"
        assert fetched["rows"][0] == [None, None]
