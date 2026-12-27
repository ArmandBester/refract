from __future__ import annotations

import pytest

from app.models import DataTable


@pytest.fixture
def app_factory(both_backends_app_factory):
    return both_backends_app_factory


def _create_project(client, name: str = "Reshape") -> int:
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
            {"title": "Age", "role": "value", "group": None},
            {"title": "Score", "role": "value", "group": None},
        ],
    }
    created = client.post(f"/api/projects/{project_id}/tables", json=body)
    if created.status_code == 201 and rows is not None:
        table = created.json()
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
    assert created.status_code == 201, created.text
    return created.json()


def _mapping(*entries: tuple[int, str, str, str | None]) -> list[dict]:
    return [
        {
            "source_column_index": index,
            "title": title,
            "role": role,
            "group": group,
        }
        for index, title, role, group in entries
    ]


def test_reshape_creates_new_table_and_keeps_source(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        columns = [
            {"title": "Group", "role": "value", "group": None},
            {"title": "A", "role": "value", "group": "Rep"},
            {"title": "B", "role": "value", "group": "Rep"},
        ]
        table = _create_table(
            client,
            project_id,
            kind="column",
            columns=columns,
            rows=[["alpha", "1", "2"], ["beta", "3", "4"]],
        )
        source_rows = table["rows"]

        response = client.post(
            f"/api/tables/{table['id']}/reshape",
            json={
                "name": "  Grouped  ",
                "target_kind": "grouped",
                "columns": _mapping(
                    (0, "Group", "value", None),
                    (1, "First", "value", " Rep "),
                ),
            },
        )
        assert response.status_code == 422
        assert "exactly once" in response.json()["detail"]

        response = client.post(
            f"/api/tables/{table['id']}/reshape",
            json={
                "name": "  Grouped  ",
                "target_kind": "grouped",
                "columns": _mapping(
                    (1, "First", "value", " Rep "),
                    (2, "Second", "value", "Rep"),
                    (0, "Group", "value", None),
                ),
            },
        )
        assert response.status_code == 201, response.text
        reshaped = response.json()
        assert reshaped["name"] == "Grouped"
        assert reshaped["project_id"] == project_id
        assert reshaped["kind"] == "grouped"
        assert reshaped["columns"] == [
            {"title": "First", "role": "value", "group": "Rep"},
            {"title": "Second", "role": "value", "group": "Rep"},
            {"title": "Group", "role": "value", "group": None},
        ]
        assert reshaped["rows"] == [["1", "2", "alpha"], ["3", "4", "beta"]]
        assert client.get(f"/api/tables/{table['id']}").json()["rows"] == source_rows

        listed = client.get(f"/api/projects/{project_id}/tables").json()
        assert {item["name"] for item in listed} == {"Raw", "Grouped"}


def test_reshape_to_xy_and_keeps_source_order(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(
            client,
            project_id,
            kind="column",
            rows=[["1", "2"], ["3", "4"]],
        )
        response = client.post(
            f"/api/tables/{table['id']}/reshape",
            json={
                "name": "XY",
                "target_kind": "xy",
                "columns": _mapping(
                    (1, "Y", "y", None),
                    (0, "X", "x", None),
                ),
            },
        )
        assert response.status_code == 201, response.text
        reshaped = response.json()
        assert reshaped["kind"] == "xy"
        assert [column["role"] for column in reshaped["columns"]] == ["y", "x"]
        assert reshaped["rows"] == [["2", "1"], ["4", "3"]]
        assert client.get(f"/api/tables/{table['id']}").json()["kind"] == "column"

        bad = client.post(
            f"/api/tables/{table['id']}/reshape",
            json={
                "name": "No Y",
                "target_kind": "xy",
                "columns": _mapping(
                    (0, "X", "x", None),
                    (1, "X2", "x", None),
                ),
            },
        )
        assert bad.status_code == 422
        assert "at least one X column and one Y column" in bad.json()["detail"]


def test_reshape_keeps_and_recomputes_formulas_for_multiple_variables(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(
            client,
            project_id,
            columns=[
                {"title": "Age", "role": "value", "group": None},
                {"title": "Score", "role": "value", "group": None},
                {
                    "title": "Total",
                    "role": "value",
                    "group": None,
                    "formula": "[Age] + [Score]",
                },
            ],
            rows=[
                ["10", "5"],
                ["20", "10"],
            ],
        )
        with client.app.state.session_factory() as db:
            source = db.get(DataTable, table["id"])
            assert source is not None
            stale_rows = [list(row) for row in source.rows]
            stale_rows[0][2] = "999"
            source.rows = stale_rows
            db.commit()

        response = client.post(
            f"/api/tables/{table['id']}/reshape",
            json={
                "name": "Reordered",
                "target_kind": "multiple_variables",
                "columns": _mapping(
                    (2, "Total", "value", None),
                    (0, "Age", "value", None),
                    (1, "Score", "value", None),
                ),
            },
        )
        assert response.status_code == 201, response.text
        reshaped = response.json()
        assert reshaped["columns"][0]["formula"] == "[Age] + [Score]"
        assert reshaped["rows"][0] == ["15", "10", "5"]
        assert client.get(f"/api/tables/{table['id']}").json()["rows"][0][2] == "999"

        renamed = client.post(
            f"/api/tables/{table['id']}/reshape",
            json={
                "name": "Renamed",
                "target_kind": "multiple_variables",
                "columns": _mapping(
                    (0, "Years", "value", None),
                    (1, "Score", "value", None),
                    (2, "Total", "value", None),
                ),
            },
        )
        assert renamed.status_code == 422
        assert "same columns" in renamed.json()["detail"]

        not_allowed = client.post(
            f"/api/tables/{table['id']}/reshape",
            json={
                "name": "Column",
                "target_kind": "column",
                "columns": _mapping(
                    (0, "Age", "value", None),
                    (1, "Score", "value", None),
                    (2, "Total", "value", None),
                ),
            },
        )
        assert not_allowed.status_code == 422
        assert "Calculated columns are only supported" in not_allowed.json()["detail"]


def test_reshape_validates_cells_for_target_kind(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(
            client,
            project_id,
            kind="column",
            rows=[["1.5", "2"], ["-3", "4"]],
        )

        contingency = client.post(
            f"/api/tables/{table['id']}/reshape",
            json={
                "name": "Counts",
                "target_kind": "contingency",
                "columns": _mapping(
                    (1, "Row", "label", None),
                    (0, "Count 1", "value", None),
                ),
            },
        )
        assert contingency.status_code == 422
        assert "at least two count columns" in contingency.json()["detail"]

        line = _create_table(
            client,
            project_id,
            name="Line",
            kind="column",
            columns=[
                {"title": "A", "role": "value", "group": None},
                {"title": "B", "role": "value", "group": None},
                {"title": "C", "role": "value", "group": None},
            ],
            rows=[["1", "2", "x"], ["4", "5", "6"]],
        )
        bad_count = client.post(
            f"/api/tables/{line['id']}/reshape",
            json={
                "name": "Counts",
                "target_kind": "contingency",
                "columns": _mapping(
                    (0, "Row", "label", None),
                    (1, "Count 1", "value", None),
                    (2, "Count 2", "value", None),
                ),
            },
        )
        assert bad_count.status_code == 422
        assert "non-negative whole number" in bad_count.json()["detail"]

        bad_survival = client.post(
            f"/api/tables/{line['id']}/reshape",
            json={
                "name": "Survival",
                "target_kind": "survival",
                "columns": _mapping(
                    (0, "Time", "time", None),
                    (1, "Event", "event", None),
                    (2, "Group", "group", None),
                ),
            },
        )
        assert bad_survival.status_code == 422
        assert "Event" in bad_survival.json()["detail"]

        parts = _create_table(
            client,
            project_id,
            name="Parts",
            kind="column",
            rows=[["A", "-1"]],
        )
        bad_parts = client.post(
            f"/api/tables/{parts['id']}/reshape",
            json={
                "name": "Parts of whole",
                "target_kind": "parts_of_whole",
                "columns": _mapping(
                    (0, "Label", "label", None),
                    (1, "Value", "value", None),
                ),
            },
        )
        assert bad_parts.status_code == 422
        assert "non-negative number" in bad_parts.json()["detail"]


def test_reshape_validation_and_owner_scoping(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(
            client,
            project_id,
            rows=[["1", "2"]],
        )
        endpoint = f"/api/tables/{table['id']}/reshape"
        valid_columns = _mapping(
            (0, "Age", "value", None),
            (1, "Score", "value", None),
        )

        invalid_bodies = [
            {"name": " ", "target_kind": "column", "columns": valid_columns},
            {"name": "Bad", "target_kind": "column", "columns": []},
            {
                "name": "Bad",
                "target_kind": "column",
                "columns": _mapping((0, "Age", "value", None)),
            },
            {
                "name": "Bad",
                "target_kind": "column",
                "columns": _mapping(
                    (0, "Age", "value", None),
                    (0, "Again", "value", None),
                ),
            },
            {
                "name": "Bad",
                "target_kind": "column",
                "columns": _mapping(
                    (0, "Age", "value", None),
                    (1, "  ", "value", None),
                ),
            },
            {
                "name": "Bad",
                "target_kind": "column",
                "columns": _mapping(
                    (0, "Age", "value", None),
                    (5, "Score", "value", None),
                ),
            },
            {
                "name": "Bad",
                "target_kind": "unknown_kind",
                "columns": valid_columns,
            },
        ]
        for body in invalid_bodies:
            response = client.post(endpoint, json=body)
            assert response.status_code == 422, body
        assert len(client.get(f"/api/projects/{project_id}/tables").json()) == 1

    with app_factory("multi_user") as client:
        client.post("/api/auth/register", json={"username": "alice", "password": "password123"})
        client.post("/api/auth/login", json={"username": "alice", "password": "password123"})
        project_id = _create_project(client, "Alice project")
        table = _create_table(client, project_id, rows=[["1", "2"]])
        table_id = table["id"]
        client.post("/api/auth/logout")

        client.post("/api/auth/register", json={"username": "bob", "password": "password456"})
        client.post("/api/auth/login", json={"username": "bob", "password": "password456"})
        body = {
            "name": "Hijack",
            "target_kind": "column",
            "columns": _mapping(
                (0, "Age", "value", None),
                (1, "Score", "value", None),
            ),
        }
        assert client.post(f"/api/tables/{table_id}/reshape", json=body).status_code == 404
        client.post("/api/auth/logout")
        client.post("/api/auth/login", json={"username": "alice", "password": "password123"})
        assert len(client.get(f"/api/projects/{project_id}/tables").json()) == 1
