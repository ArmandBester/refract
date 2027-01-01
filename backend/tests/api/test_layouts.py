from __future__ import annotations

import pytest


@pytest.fixture
def app_factory(both_backends_app_factory):
    return both_backends_app_factory


def _create_project(client, name: str = "Layouts") -> int:
    response = client.post("/api/projects", json={"name": name})
    assert response.status_code == 201
    return int(response.json()["id"])


def _create_table(client, project_id: int, kind: str = "column") -> dict:
    created = client.post(
        f"/api/projects/{project_id}/tables",
        json={"name": "Table", "kind": kind},
    )
    assert created.status_code == 201
    return created.json()


def _spec(columns: int = 2, rows: int = 2, panels: list | None = None) -> dict:
    return {"columns": columns, "rows": rows, "panels": panels or []}


def test_layout_crud_and_list_order(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(client, project_id, "column")
        table_id = table["id"]

        created = client.post(
            f"/api/projects/{project_id}/layouts",
            json={
                "name": "  First layout  ",
                "spec": _spec(
                    panels=[
                        {
                            "row": 0,
                            "col": 0,
                            "rowspan": 1,
                            "colspan": 1,
                            "table_id": table_id,
                            "graph_family": "column",
                        }
                    ]
                ),
            },
        )
        assert created.status_code == 201, created.text
        body = created.json()
        layout_id = body["id"]
        assert body["project_id"] == project_id
        assert body["name"] == "First layout"
        assert body["spec"]["columns"] == 2
        assert body["spec"]["panels"][0]["table_id"] == table_id

        second = client.post(
            f"/api/projects/{project_id}/layouts",
            json={"name": "Second", "spec": _spec()},
        )
        assert second.status_code == 201

        listed = client.get(f"/api/projects/{project_id}/layouts")
        assert listed.status_code == 200
        assert [item["id"] for item in listed.json()] == [layout_id, second.json()["id"]]

        loaded = client.get(f"/api/layouts/{layout_id}")
        assert loaded.status_code == 200
        assert loaded.json() == body

        updated = client.patch(
            f"/api/layouts/{layout_id}",
            json={"name": "  Renamed  ", "spec": _spec(columns=3, rows=3)},
        )
        assert updated.status_code == 200
        assert updated.json()["name"] == "Renamed"
        assert updated.json()["spec"]["columns"] == 3

        deleted = client.delete(f"/api/layouts/{layout_id}")
        assert deleted.status_code == 204
        assert client.get(f"/api/layouts/{layout_id}").status_code == 404
        assert client.get("/api/layouts/9999").status_code == 404
        assert client.delete("/api/layouts/9999").status_code == 404
        assert client.patch("/api/layouts/9999", json={"name": "X"}).status_code == 404
        assert client.get("/api/projects/9999/layouts").status_code == 404
        assert (
            client.post("/api/projects/9999/layouts", json={"name": "X", "spec": _spec()}).status_code
            == 404
        )


def test_layout_validation(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(client, project_id, "column")
        table_id = table["id"]

        # unknown family
        response = client.post(
            f"/api/projects/{project_id}/layouts",
            json={
                "name": "Bad",
                "spec": _spec(panels=[{"row": 0, "col": 0, "table_id": table_id, "graph_family": "nope"}]),
            },
        )
        assert response.status_code == 422

        # table not in project
        response = client.post(
            f"/api/projects/{project_id}/layouts",
            json={
                "name": "Bad2",
                "spec": _spec(panels=[{"row": 0, "col": 0, "table_id": 9999, "graph_family": "column"}]),
            },
        )
        assert response.status_code == 422

        # incompatible family/kind
        response = client.post(
            f"/api/projects/{project_id}/layouts",
            json={
                "name": "Bad3",
                "spec": _spec(panels=[{"row": 0, "col": 0, "table_id": table_id, "graph_family": "xy"}]),
            },
        )
        assert response.status_code == 422

        # panel extends beyond grid
        response = client.post(
            f"/api/projects/{project_id}/layouts",
            json={
                "name": "Bad4",
                "spec": _spec(
                    columns=2,
                    rows=2,
                    panels=[{"row": 0, "col": 0, "rowspan": 3, "colspan": 1, "table_id": table_id, "graph_family": "column"}],
                ),
            },
        )
        assert response.status_code == 422

        # overlapping panels
        response = client.post(
            f"/api/projects/{project_id}/layouts",
            json={
                "name": "Bad5",
                "spec": _spec(
                    panels=[
                        {"row": 0, "col": 0, "table_id": table_id, "graph_family": "column"},
                        {"row": 0, "col": 0, "table_id": table_id, "graph_family": "column"},
                    ],
                ),
            },
        )
        assert response.status_code == 422

        # invalid name
        response = client.post(
            f"/api/projects/{project_id}/layouts",
            json={"name": "   ", "spec": _spec()},
        )
        assert response.status_code == 422


def test_layout_names_unique_per_project_case_insensitive(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        first = client.post(f"/api/projects/{project_id}/layouts", json={"name": "Layout", "spec": _spec()})
        assert first.status_code == 201
        duplicate = client.post(f"/api/projects/{project_id}/layouts", json={"name": " layout ", "spec": _spec()})
        assert duplicate.status_code == 409
        second_project = _create_project(client, "Second")
        other = client.post(f"/api/projects/{second_project}/layouts", json={"name": "Layout", "spec": _spec()})
        assert other.status_code == 201


def test_layout_owner_scoping(app_factory) -> None:
    with app_factory("multi_user") as client:
        assert client.get("/api/projects/1/layouts").status_code == 401

        client.post("/api/auth/register", json={"username": "alice", "password": "password123"})
        client.post("/api/auth/login", json={"username": "alice", "password": "password123"})
        alice_project = _create_project(client, "Alice")
        alice_table = _create_table(client, alice_project, "column")
        alice_layout = client.post(
            f"/api/projects/{alice_project}/layouts",
            json={"name": "Alice layout", "spec": _spec(panels=[{"row": 0, "col": 0, "table_id": alice_table["id"], "graph_family": "column"}])},
        )
        assert alice_layout.status_code == 201
        alice_layout_id = alice_layout.json()["id"]
        client.post("/api/auth/logout")

        client.post("/api/auth/register", json={"username": "bob", "password": "password456"})
        client.post("/api/auth/login", json={"username": "bob", "password": "password456"})
        bob_project = _create_project(client, "Bob")
        bob_table = _create_table(client, bob_project, "column")
        bob_layout = client.post(
            f"/api/projects/{bob_project}/layouts",
            json={"name": "Bob layout", "spec": _spec(panels=[{"row": 0, "col": 0, "table_id": bob_table["id"], "graph_family": "column"}])},
        )
        assert bob_layout.status_code == 201

        assert client.get(f"/api/projects/{alice_project}/layouts").status_code == 404
        assert client.get(f"/api/layouts/{alice_layout_id}").status_code == 404
        assert client.patch(f"/api/layouts/{alice_layout_id}", json={"name": "Stolen"}).status_code == 404
        assert client.delete(f"/api/layouts/{alice_layout_id}").status_code == 404
        client.post("/api/auth/logout")

        client.post("/api/auth/login", json={"username": "alice", "password": "password123"})
        assert client.get(f"/api/layouts/{alice_layout_id}").status_code == 200


def test_layout_cascade_on_project_delete(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(client, project_id, "column")
        layout = client.post(
            f"/api/projects/{project_id}/layouts",
            json={"name": "L", "spec": _spec(panels=[{"row": 0, "col": 0, "table_id": table["id"], "graph_family": "column"}])},
        )
        assert layout.status_code == 201
        layout_id = layout.json()["id"]
        assert client.delete(f"/api/projects/{project_id}").status_code == 204
        assert client.get(f"/api/layouts/{layout_id}").status_code == 404


def test_layout_export_multi_panel_grid(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        tables = [_create_table(client, project_id, "column") for _ in range(4)]
        table_ids = [t["id"] for t in tables]

        created = client.post(
            f"/api/projects/{project_id}/layouts",
            json={
                "name": "Grid",
                "spec": {
                    "rows": 2,
                    "columns": 2,
                    "panels": [
                        {"row": 0, "col": 0, "rowspan": 1, "colspan": 1, "table_id": table_ids[0], "graph_family": "column"},
                        {"row": 0, "col": 1, "rowspan": 1, "colspan": 1, "table_id": table_ids[1], "graph_family": "column"},
                        {"row": 1, "col": 0, "rowspan": 1, "colspan": 1, "table_id": table_ids[2], "graph_family": "column"},
                        {"row": 1, "col": 1, "rowspan": 1, "colspan": 1, "table_id": table_ids[3], "graph_family": "column"},
                    ],
                },
            },
        )
        assert created.status_code == 201, created.text
        layout_id = created.json()["id"]

        response = client.post(
            f"/api/layouts/{layout_id}/export",
            json={"format": "png", "width_inches": 8, "height_inches": 6, "dpi": 100},
        )
        assert response.status_code == 200, response.text
        assert response.headers["content-type"] == "image/png"
        assert len(response.content) > 0


def test_layout_export_spanning_panels(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table_a = _create_table(client, project_id, "column")
        table_b = _create_table(client, project_id, "column")

        created = client.post(
            f"/api/projects/{project_id}/layouts",
            json={
                "name": "Span",
                "spec": {
                    "rows": 2,
                    "columns": 2,
                    "panels": [
                        {"row": 0, "col": 0, "rowspan": 2, "colspan": 1, "table_id": table_a["id"], "graph_family": "column"},
                        {"row": 0, "col": 1, "rowspan": 1, "colspan": 1, "table_id": table_b["id"], "graph_family": "column"},
                    ],
                },
            },
        )
        assert created.status_code == 201, created.text
        layout_id = created.json()["id"]

        response = client.post(
            f"/api/layouts/{layout_id}/export",
            json={"format": "pdf", "width_inches": 8, "height_inches": 6, "dpi": 100},
        )
        assert response.status_code == 200, response.text
        assert response.headers["content-type"] == "application/pdf"
        assert len(response.content) > 0


def _xy_table(client, project_id: int) -> dict:
    created = client.post(
        f"/api/projects/{project_id}/tables",
        json={
            "name": "XY",
            "kind": "xy",
            "columns": [
                {"title": "Dose", "role": "x", "group": None},
                {"title": "Response", "role": "y", "group": None},
            ],
        },
    )
    assert created.status_code == 201
    table = created.json()
    updated = client.patch(
        f"/api/tables/{table['id']}",
        json={"rows": [["0", "1"], ["1", "2"], ["2", "3"]]},
    )
    assert updated.status_code == 200
    return updated.json()


def _volcano_table(client, project_id: int) -> dict:
    columns = [
        {"title": "Control", "role": "value", "group": None},
        {"title": "High", "role": "value", "group": None},
        {"title": "Low", "role": "value", "group": None},
    ]
    rows = [
        ["10.0", "12.0", "8.0"],
        ["10.1", "12.1", "8.1"],
        ["9.9", "11.9", "7.9"],
    ]
    created = client.post(
        f"/api/projects/{project_id}/tables",
        json={"name": "Volcano", "kind": "column", "columns": columns},
    )
    assert created.status_code == 201
    table = created.json()
    updated = client.patch(f"/api/tables/{table['id']}", json={"rows": rows})
    assert updated.status_code == 200
    return updated.json()


def test_layout_export_xy_family(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _xy_table(client, project_id)
        created = client.post(
            f"/api/projects/{project_id}/layouts",
            json={
                "name": "XY layout",
                "spec": {
                    "rows": 1,
                    "columns": 1,
                    "panels": [
                        {"row": 0, "col": 0, "rowspan": 1, "colspan": 1, "table_id": table["id"], "graph_family": "xy"},
                    ],
                },
            },
        )
        assert created.status_code == 201, created.text
        layout_id = created.json()["id"]
        response = client.post(
            f"/api/layouts/{layout_id}/export",
            json={"format": "png", "width_inches": 4, "height_inches": 3, "dpi": 100},
        )
        assert response.status_code == 200, response.text
        assert response.headers["content-type"] == "image/png"
        assert len(response.content) > 0


def test_layout_export_volcano_family(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _volcano_table(client, project_id)
        created = client.post(
            f"/api/projects/{project_id}/layouts",
            json={
                "name": "Volcano layout",
                "spec": {
                    "rows": 1,
                    "columns": 1,
                    "panels": [
                        {"row": 0, "col": 0, "rowspan": 1, "colspan": 1, "table_id": table["id"], "graph_family": "volcano"},
                    ],
                },
            },
        )
        assert created.status_code == 201, created.text
        layout_id = created.json()["id"]
        response = client.post(
            f"/api/layouts/{layout_id}/export",
            json={"format": "png", "width_inches": 4, "height_inches": 3, "dpi": 100},
        )
        assert response.status_code == 200, response.text
        assert response.headers["content-type"] == "image/png"
        assert len(response.content) > 0


def _grouped_table(client, project_id: int) -> dict:
    created = client.post(
        f"/api/projects/{project_id}/tables",
        json={
            "name": "Groups",
            "kind": "grouped",
            "columns": [
                {"title": "Control", "role": "value", "group": "Set A"},
                {"title": "Control", "role": "value", "group": "Set A"},
                {"title": "Treated", "role": "value", "group": "Set B"},
            ],
        },
    )
    assert created.status_code == 201
    table = created.json()
    updated = client.patch(
        f"/api/tables/{table['id']}",
        json={"rows": [["1", "2", "5"], ["3", "4", "6"]]},
    )
    assert updated.status_code == 200
    return updated.json()


def _survival_table(client, project_id: int) -> dict:
    columns = [
        {"title": "Time", "role": "time", "group": None},
        {"title": "Event", "role": "event", "group": None},
        {"title": "Group", "role": "group", "group": None},
    ]
    rows = [
        ["1", "1", "A"],
        ["2", "0", "A"],
        ["3", "1", "A"],
        ["5", "1", "B"],
        ["6", "0", "B"],
    ]
    created = client.post(
        f"/api/projects/{project_id}/tables",
        json={"name": "Times", "kind": "survival", "columns": columns},
    )
    assert created.status_code == 201
    table = created.json()
    updated = client.patch(f"/api/tables/{table['id']}", json={"rows": rows})
    assert updated.status_code == 200
    return updated.json()


def _contingency_table(client, project_id: int) -> dict:
    columns = [
        {"title": "Row", "role": "label", "group": None},
        {"title": "Disease", "role": "value", "group": None},
        {"title": "No disease", "role": "value", "group": None},
    ]
    rows = [["Exposed", "20", "10"], ["Unexposed", "8", "22"]]
    created = client.post(
        f"/api/projects/{project_id}/tables",
        json={"name": "Counts", "kind": "contingency", "columns": columns},
    )
    assert created.status_code == 201
    table = created.json()
    updated = client.patch(f"/api/tables/{table['id']}", json={"rows": rows})
    assert updated.status_code == 200
    return updated.json()


def _roc_table(client, project_id: int) -> dict:
    columns = [
        {"title": "Negative", "role": "value", "group": None},
        {"title": "Positive", "role": "value", "group": None},
    ]
    rows = [["1", "2"], ["2", "3"], ["2", "4"], ["3", "5"], ["4", "6"]]
    created = client.post(
        f"/api/projects/{project_id}/tables",
        json={"name": "Markers", "kind": "column", "columns": columns},
    )
    assert created.status_code == 201
    table = created.json()
    updated = client.patch(f"/api/tables/{table['id']}", json={"rows": rows})
    assert updated.status_code == 200
    return updated.json()


def _bland_altman_table(client, project_id: int) -> dict:
    columns = [
        {"title": "X", "role": "x", "group": None},
        {"title": "Y", "role": "y", "group": None},
    ]
    rows = [["1", "2"], ["2", "3"], ["3", "4"]]
    created = client.post(
        f"/api/projects/{project_id}/tables",
        json={"name": "Methods", "kind": "xy", "columns": columns},
    )
    assert created.status_code == 201
    table = created.json()
    updated = client.patch(f"/api/tables/{table['id']}", json={"rows": rows})
    assert updated.status_code == 200
    return updated.json()


def _bubble_table(client, project_id: int) -> dict:
    columns = [
        {"title": "X", "role": "value", "group": None},
        {"title": "Y", "role": "value", "group": None},
        {"title": "Size", "role": "value", "group": None},
    ]
    rows = [["1", "2", "3"], ["2", "4", "6"]]
    created = client.post(
        f"/api/projects/{project_id}/tables",
        json={"name": "Bubble", "kind": "multiple_variables", "columns": columns},
    )
    assert created.status_code == 201
    table = created.json()
    updated = client.patch(f"/api/tables/{table['id']}", json={"rows": rows})
    assert updated.status_code == 200
    return updated.json()


def _pie_table(client, project_id: int) -> dict:
    columns = [
        {"title": "Label", "role": "label", "group": None},
        {"title": "Value", "role": "value", "group": None},
    ]
    created = client.post(
        f"/api/projects/{project_id}/tables",
        json={"name": "Shares", "kind": "parts_of_whole", "columns": columns},
    )
    assert created.status_code == 201
    table = created.json()
    updated = client.patch(
        f"/api/tables/{table['id']}",
        json={"rows": [["A", "10"], ["B", "20"]]},
    )
    assert updated.status_code == 200
    return updated.json()


def _nway_table(client, project_id: int) -> dict:
    rows: list[list[str]] = []
    for _a in ("a1", "a2"):
        for _b in ("b1", "b2"):
            for _c in ("c1", "c2"):
                for _rep in range(2):
                    _value = 10.0 + (4.5 if _a == "a2" else 0.0)
                    rows.append([f"{_value:.12g}", _a, _b, _c, "unused"])
    columns = [
        {"title": "Y", "role": "value", "group": None},
        {"title": "A", "role": "value", "group": None},
        {"title": "B", "role": "value", "group": None},
        {"title": "C", "role": "value", "group": None},
        {"title": "Unused", "role": "value", "group": None},
    ]
    created = client.post(
        f"/api/projects/{project_id}/tables",
        json={"name": "Factor", "kind": "multiple_variables", "columns": columns},
    )
    assert created.status_code == 201
    table = created.json()
    updated = client.patch(f"/api/tables/{table['id']}", json={"rows": rows})
    assert updated.status_code == 200
    return updated.json()


def _export_layout(client, project_id: int, table: dict, family: str) -> None:
    created = client.post(
        f"/api/projects/{project_id}/layouts",
        json={
            "name": f"{family} layout",
            "spec": {
                "rows": 1,
                "columns": 1,
                "panels": [
                    {"row": 0, "col": 0, "rowspan": 1, "colspan": 1, "table_id": table["id"], "graph_family": family},
                ],
            },
        },
    )
    assert created.status_code == 201, created.text
    layout_id = created.json()["id"]
    response = client.post(
        f"/api/layouts/{layout_id}/export",
        json={"format": "png", "width_inches": 4, "height_inches": 3, "dpi": 100},
    )
    assert response.status_code == 200, response.text
    assert response.headers["content-type"] == "image/png"
    assert len(response.content) > 0


def test_layout_export_grouped_family(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _grouped_table(client, project_id)
        _export_layout(client, project_id, table, "grouped")


def test_layout_export_survival_family(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _survival_table(client, project_id)
        _export_layout(client, project_id, table, "survival")


def test_layout_export_contingency_family(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _contingency_table(client, project_id)
        _export_layout(client, project_id, table, "contingency")


def test_layout_export_roc_family(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _roc_table(client, project_id)
        _export_layout(client, project_id, table, "roc")


def test_layout_export_bland_altman_family(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _bland_altman_table(client, project_id)
        _export_layout(client, project_id, table, "bland-altman")


def test_layout_export_bubble_family(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _bubble_table(client, project_id)
        _export_layout(client, project_id, table, "bubble")


def test_layout_export_pie_family(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _pie_table(client, project_id)
        _export_layout(client, project_id, table, "pie")


def test_layout_export_nway_family(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _nway_table(client, project_id)
        _export_layout(client, project_id, table, "n-way-anova-means")
