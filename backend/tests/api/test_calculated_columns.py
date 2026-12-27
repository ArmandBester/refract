from __future__ import annotations

import pytest


@pytest.fixture
def app_factory(both_backends_app_factory):
    return both_backends_app_factory


def _create_project(client, name: str = "Calculated columns") -> int:
    response = client.post("/api/projects", json={"name": name})
    assert response.status_code == 201
    return int(response.json()["id"])


def _create_table(client, project_id: int, columns: list[dict], row_count: int = 3) -> dict:
    response = client.post(
        f"/api/projects/{project_id}/tables",
        json={
            "name": "Patients",
            "kind": "multiple_variables",
            "row_count": row_count,
            "columns": columns,
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def test_calculated_column_create_edit_recompute_and_read_only(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(
            client,
            project_id,
            [
                {"title": "A", "role": "value", "group": None},
                {"title": "B", "role": "value", "group": None},
                {"title": "Sum", "role": "value", "group": None, "formula": "= [A] + [B]"},
            ],
        )
        table_id = table["id"]
        assert table["columns"][2] == {
            "title": "Sum",
            "role": "value",
            "group": None,
            "formula": "[A] + [B]",
        }
        assert "formula" not in table["columns"][0]
        assert table["rows"] == [[None, None, None]] * 3

        cells = client.patch(
            f"/api/tables/{table_id}/cells",
            json={
                "updates": [
                    {"row": 0, "col": 0, "value": "2"},
                    {"row": 0, "col": 1, "value": "3"},
                    {"row": 1, "col": 0, "value": "4"},
                    {"row": 1, "col": 1, "value": "text"},
                ]
            },
        )
        assert cells.status_code == 200, cells.text
        fetched = client.get(f"/api/tables/{table_id}").json()
        assert fetched["rows"][:2] == [["2", "3", "5"], ["4", "text", None]]

        blocked = client.patch(
            f"/api/tables/{table_id}/cells",
            json={"updates": [{"row": 0, "col": 2, "value": "99"}]},
        )
        assert blocked.status_code == 422
        assert "read-only" in blocked.json()["detail"]
        assert client.get(f"/api/tables/{table_id}").json()["rows"][0][2] == "5"

        rows = client.patch(
            f"/api/tables/{table_id}",
            json={
                "rows": [
                    ["1", "2", "999"],
                    ["3", "4", None],
                    ["5", "6", "7"],
                ]
            },
        )
        assert rows.status_code == 200, rows.text
        assert rows.json()["rows"] == [["1", "2", "3"], ["3", "4", "7"], ["5", "6", "11"]]

        changed_formula = client.patch(
            f"/api/tables/{table_id}",
            json={
                "columns": [
                    {"title": "A", "role": "value", "group": None},
                    {"title": "B", "role": "value", "group": None},
                    {"title": "Sum", "role": "value", "group": None, "formula": "[A] * [B]"},
                ]
            },
        )
        assert changed_formula.status_code == 200, changed_formula.text
        assert changed_formula.json()["columns"][2]["formula"] == "[A] * [B]"
        assert changed_formula.json()["rows"] == [
            ["1", "2", "2"],
            ["3", "4", "12"],
            ["5", "6", "30"],
        ]


def test_calculated_column_validation_rejects_cycles_renames_and_bad_formulas(
    app_factory,
) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(
            client,
            project_id,
            [
                {"title": "A", "role": "value", "group": None},
                {"title": "B", "role": "value", "group": None},
                {"title": "Calc", "role": "value", "group": None, "formula": "[A] * 2"},
            ],
        )
        table_id = table["id"]

        blocked_rename = client.patch(
            f"/api/tables/{table_id}",
            json={
                "columns": [
                    {"title": "Alpha", "role": "value", "group": None},
                    {"title": "B", "role": "value", "group": None},
                    {"title": "Calc", "role": "value", "group": None, "formula": "[A] * 2"},
                ]
            },
        )
        assert blocked_rename.status_code == 422
        assert "unknown column" in blocked_rename.json()["detail"]
        assert client.get(f"/api/tables/{table_id}").json()["columns"][0]["title"] == "A"

        blocked_delete = client.patch(
            f"/api/tables/{table_id}",
            json={
                "columns": [
                    {"title": "B", "role": "value", "group": None},
                    {"title": "Calc", "role": "value", "group": None, "formula": "[A] * 2"},
                ]
            },
        )
        assert blocked_delete.status_code == 422
        assert "unknown column" in blocked_delete.json()["detail"]

        renamed_formula_column = client.patch(
            f"/api/tables/{table_id}",
            json={
                "columns": [
                    {"title": "A", "role": "value", "group": None},
                    {"title": "B", "role": "value", "group": None},
                    {"title": "Double", "role": "value", "group": None, "formula": "[A] * 2"},
                ]
            },
        )
        assert renamed_formula_column.status_code == 200, renamed_formula_column.text
        assert renamed_formula_column.json()["columns"][2]["title"] == "Double"

        cycle = client.patch(
            f"/api/tables/{table_id}",
            json={
                "columns": [
                    {"title": "A", "role": "value", "group": None, "formula": "[Double]"},
                    {"title": "B", "role": "value", "group": None},
                    {"title": "Double", "role": "value", "group": None, "formula": "[A] * 2"},
                ]
            },
        )
        assert cycle.status_code == 422
        assert "cycle" in cycle.json()["detail"]

        unsafe = client.patch(
            f"/api/tables/{table_id}",
            json={
                "columns": [
                    {"title": "A", "role": "value", "group": None},
                    {"title": "B", "role": "value", "group": None},
                    {
                        "title": "Double",
                        "role": "value",
                        "group": None,
                        "formula": "__import__('os').system('echo bad')",
                    },
                ]
            },
        )
        assert unsafe.status_code == 422

        blank = client.patch(
            f"/api/tables/{table_id}",
            json={
                "columns": [
                    {"title": "A", "role": "value", "group": None},
                    {"title": "B", "role": "value", "group": None},
                    {"title": "Double", "role": "value", "group": None, "formula": " = "},
                ]
            },
        )
        assert blank.status_code == 422

        other_kind = client.post(
            f"/api/projects/{project_id}/tables",
            json={
                "name": "Column data",
                "kind": "column",
                "columns": [
                    {"title": "A", "role": "value", "group": None},
                    {"title": "Calc", "role": "value", "group": None, "formula": "[A] * 2"},
                ],
            },
        )
        assert other_kind.status_code == 422
        assert "Multiple variables" in other_kind.json()["detail"]

        missing_response = client.post(
            f"/api/projects/{project_id}/tables",
            json={
                "name": "Missing reference",
                "kind": "multiple_variables",
                "columns": [
                    {"title": "A", "role": "value", "group": None},
                    {"title": "Calc", "role": "value", "group": None, "formula": "[Missing] * 2"},
                ],
            },
        )
        assert missing_response.status_code == 422
        assert "unknown column" in missing_response.json()["detail"]
