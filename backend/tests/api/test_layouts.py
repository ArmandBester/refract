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
