from __future__ import annotations

import pytest

import app.services.custom_equations as custom_service


@pytest.fixture
def app_factory(both_backends_app_factory):
    return both_backends_app_factory


def _create_project(client, name: str = "Saved equations") -> int:
    response = client.post("/api/projects", json={"name": name})
    assert response.status_code == 201
    return int(response.json()["id"])


def _create_equation(
    client,
    project_id: int,
    *,
    name: str = "Line",
    expression: str = "a + b * X",
    parameters: list[str] | None = None,
) -> dict:
    response = client.post(
        f"/api/projects/{project_id}/custom-equations",
        json={
            "name": name,
            "expression": expression,
            "parameters": parameters if parameters is not None else ["a", "b"],
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def _xy_table(client, project_id: int) -> dict:
    created = client.post(
        f"/api/projects/{project_id}/tables",
        json={
            "name": "Curve",
            "kind": "xy",
            "columns": [
                {"title": "X", "role": "x", "group": None},
                {"title": "Y", "role": "y", "group": None},
            ],
        },
    )
    assert created.status_code == 201
    table = created.json()
    rows = [[str(x), f"{2.0 + 1.5 * x + (0.1 if x % 2 else -0.1):.4f}"] for x in range(1, 8)]
    updated = client.patch(f"/api/tables/{table['id']}", json={"rows": rows})
    assert updated.status_code == 200
    return updated.json()


def test_saved_custom_equation_crud_and_list_order(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        created = _create_equation(
            client,
            project_id,
            name="  Linear fit  ",
            expression="  a + b * X  ",
        )
        equation_id = created["id"]
        assert created["project_id"] == project_id
        assert created["name"] == "Linear fit"
        assert created["expression"] == "a + b * X"
        assert created["parameters"] == ["a", "b"]
        assert created["created_at"]
        assert created["updated_at"]

        decay = _create_equation(
            client,
            project_id,
            name="decay",
            expression="a * exp(-k * X)",
            parameters=["a", "k"],
        )
        listed = client.get(f"/api/projects/{project_id}/custom-equations")
        assert listed.status_code == 200
        assert [item["id"] for item in listed.json()] == [decay["id"], equation_id]

        loaded = client.get(f"/api/custom-equations/{equation_id}")
        assert loaded.status_code == 200
        assert loaded.json() == created

        updated = client.patch(
            f"/api/custom-equations/{equation_id}",
            json={
                "name": "  Polynomial  ",
                "expression": " a + b * X + c * X ** 2 ",
                "parameters": ["a", "b", "c"],
            },
        )
        assert updated.status_code == 200
        body = updated.json()
        assert body["name"] == "Polynomial"
        assert body["expression"] == "a + b * X + c * X ** 2"
        assert body["parameters"] == ["a", "b", "c"]
        assert body["id"] == equation_id
        assert body["project_id"] == project_id

        deleted = client.delete(f"/api/custom-equations/{equation_id}")
        assert deleted.status_code == 204
        assert client.get(f"/api/custom-equations/{equation_id}").status_code == 404
        assert client.get("/api/custom-equations/9999").status_code == 404
        assert client.delete("/api/custom-equations/9999").status_code == 404
        assert client.patch("/api/custom-equations/9999", json={"name": "X"}).status_code == 404
        assert client.get("/api/projects/9999/custom-equations").status_code == 404
        assert (
            client.post(
                "/api/projects/9999/custom-equations",
                json={"name": "Line", "expression": "a + b * X", "parameters": ["a", "b"]},
            ).status_code
            == 404
        )


def test_saved_custom_equation_validation(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        invalid_payloads = [
            {"name": "   ", "expression": "a + b * X", "parameters": ["a", "b"]},
            {"name": "x" * 121, "expression": "a + b * X", "parameters": ["a", "b"]},
            {"name": "Line", "expression": "   ", "parameters": ["a", "b"]},
            {"name": "Line", "expression": "a + gamma(X)", "parameters": ["a"]},
            {"name": "Line", "expression": "X + 1", "parameters": ["X"]},
            {"name": "Line", "expression": "a + a * X", "parameters": ["a", "a"]},
            {"name": "Line", "expression": "a * X", "parameters": ["a", "b"]},
            {"name": "Line", "expression": "a * X", "parameters": []},
        ]
        for payload in invalid_payloads:
            response = client.post(
                f"/api/projects/{project_id}/custom-equations",
                json=payload,
            )
            assert response.status_code == 422, payload

        equation = _create_equation(client, project_id)
        equation_id = equation["id"]
        invalid_updates = [
            {"name": "   "},
            {"expression": "a + gamma(X)"},
            {"expression": "a * X", "parameters": ["a", "b"]},
            {"parameters": ["a", "a"]},
            {"parameters": []},
        ]
        for payload in invalid_updates:
            response = client.patch(
                f"/api/custom-equations/{equation_id}",
                json=payload,
            )
            assert response.status_code == 422, payload
        unchanged = client.get(f"/api/custom-equations/{equation_id}")
        assert unchanged.status_code == 200
        assert unchanged.json() == equation


def test_saved_custom_equation_names_are_unique_per_project_case_insensitive(
    app_factory,
) -> None:
    with app_factory("single_user") as client:
        first_project = _create_project(client, "First")
        second_project = _create_project(client, "Second")
        first = _create_equation(client, first_project, name="Line")

        duplicate = client.post(
            f"/api/projects/{first_project}/custom-equations",
            json={"name": " line ", "expression": "a + b * X", "parameters": ["a", "b"]},
        )
        assert duplicate.status_code == 409
        assert "already exists" in duplicate.json()["detail"]

        other = _create_equation(
            client, first_project, name="Decay", expression="a * exp(-k * X)", parameters=["a", "k"]
        )
        renamed = client.patch(f"/api/custom-equations/{other['id']}", json={"name": "LINE"})
        assert renamed.status_code == 409

        same = client.patch(f"/api/custom-equations/{first['id']}", json={"name": " line "})
        assert same.status_code == 200
        assert same.json()["name"] == "line"

        other_project = _create_equation(client, second_project, name="Line")
        assert other_project["id"] != first["id"]


def test_saved_custom_equations_require_owner(app_factory) -> None:
    with app_factory("multi_user") as client:
        assert client.get("/api/projects/1/custom-equations").status_code == 401
        assert client.get("/api/custom-equations/1").status_code == 401
        assert client.post("/api/projects/1/custom-equations", json={}).status_code == 401
        assert client.patch("/api/custom-equations/1", json={}).status_code == 401
        assert client.delete("/api/custom-equations/1").status_code == 401

        client.post("/api/auth/register", json={"username": "alice", "password": "password123"})
        client.post("/api/auth/login", json={"username": "alice", "password": "password123"})
        alice_project = _create_project(client, "Alice project")
        alice_equation = _create_equation(client, alice_project)
        client.post("/api/auth/logout")

        client.post("/api/auth/register", json={"username": "bob", "password": "password456"})
        client.post("/api/auth/login", json={"username": "bob", "password": "password456"})
        bob_project = _create_project(client, "Bob project")
        bob_equation = _create_equation(client, bob_project, name="Bob line")
        assert bob_equation["project_id"] == bob_project

        paths = [
            f"/api/projects/{alice_project}/custom-equations",
            "/api/projects/9999/custom-equations",
        ]
        for path in paths:
            assert client.get(path).status_code == 404
        assert (
            client.post(
                f"/api/projects/{alice_project}/custom-equations",
                json={"name": "Other", "expression": "a + b * X", "parameters": ["a", "b"]},
            ).status_code
            == 404
        )
        assert client.get(f"/api/custom-equations/{alice_equation['id']}").status_code == 404
        assert (
            client.patch(
                f"/api/custom-equations/{alice_equation['id']}",
                json={"name": "Stolen"},
            ).status_code
            == 404
        )
        assert client.delete(f"/api/custom-equations/{alice_equation['id']}").status_code == 404
        assert client.get(f"/api/custom-equations/{bob_equation['id']}").status_code == 200
        client.post("/api/auth/logout")

        client.post("/api/auth/login", json={"username": "alice", "password": "password123"})
        assert client.get(f"/api/custom-equations/{alice_equation['id']}").status_code == 200


def test_saved_equation_edits_do_not_change_copies_and_project_delete_cascades(
    app_factory,
) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _xy_table(client, project_id)
        equation = _create_equation(client, project_id, name="Line")
        copy = {
            "expression": equation["expression"],
            "parameters": equation["parameters"],
        }
        graph_saved = client.put(
            f"/api/tables/{table['id']}/graphs/xy/settings",
            json={
                "graph_type": "nonlinear",
                "confidence_level": 0.95,
                "equation": "custom",
                "custom_equation": copy,
                "initial_values": {"a": 0.0, "b": 1.0},
                "weight_by": "none",
            },
        )
        assert graph_saved.status_code == 200, graph_saved.text
        analysis_saved = client.post(
            f"/api/tables/{table['id']}/saved-analyses",
            json={
                "analysis_key": "nonlinear-regression",
                "params": {
                    "equation": "custom",
                    "custom_equation": copy,
                    "initial_values": {"a": 0.0, "b": 1.0},
                },
            },
        )
        assert analysis_saved.status_code == 201, analysis_saved.text
        saved_id = analysis_saved.json()["id"]

        edited = client.patch(
            f"/api/custom-equations/{equation['id']}",
            json={"expression": "a + b * X + c * X ** 2", "parameters": ["a", "b", "c"]},
        )
        assert edited.status_code == 200
        deleted = client.delete(f"/api/custom-equations/{equation['id']}")
        assert deleted.status_code == 204

        graph_after = client.get(f"/api/tables/{table['id']}/graphs/xy/settings")
        assert graph_after.status_code == 200
        assert graph_after.json()["params"]["custom_equation"] == copy
        assert graph_after.json()["saved"] is True

        analysis_after = client.get(f"/api/saved-analyses/{saved_id}")
        assert analysis_after.status_code == 200
        assert analysis_after.json()["params"]["custom_equation"] == copy
        assert analysis_after.json()["stale"] is False
        assert analysis_after.json()["result"]["y_results"][0]["fit"]["available"] is True

        second = _create_equation(
            client, project_id, name="Second", expression="a * exp(-k * X)", parameters=["a", "k"]
        )
        assert client.delete(f"/api/projects/{project_id}").status_code == 204
        assert client.get(f"/api/custom-equations/{second['id']}").status_code == 404
        assert client.get(f"/api/custom-equations/{equation['id']}").status_code == 404
        assert client.get(f"/api/saved-analyses/{saved_id}").status_code == 404
        assert client.get(f"/api/tables/{table['id']}/graphs/xy/settings").status_code == 404


def test_saved_custom_equation_project_limit(app_factory, monkeypatch) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        monkeypatch.setattr(custom_service, "MAX_SAVED_CUSTOM_EQUATIONS", 1)
        _create_equation(client, project_id)
        over_limit = client.post(
            f"/api/projects/{project_id}/custom-equations",
            json={"name": "Second", "expression": "a * exp(-k * X)", "parameters": ["a", "k"]},
        )
        assert over_limit.status_code == 422
        assert "at most 1 saved custom equation" in over_limit.json()["detail"]
