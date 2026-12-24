from __future__ import annotations

import pytest


@pytest.fixture
def app_factory(both_backends_app_factory):
    return both_backends_app_factory


def test_single_user_project_crud(app_factory) -> None:
    with app_factory("single_user") as client:
        assert client.get("/api/projects").json() == []

        created = client.post(
            "/api/projects",
            json={"name": "Dose response", "description": "First experiment"},
        )
        assert created.status_code == 201
        project = created.json()
        assert project["name"] == "Dose response"

        reopened = client.get(f"/api/projects/{project['id']}")
        assert reopened.status_code == 200
        assert reopened.json()["description"] == "First experiment"

        updated = client.patch(
            f"/api/projects/{project['id']}", json={"name": "Renamed", "description": "v2"}
        )
        assert updated.status_code == 200
        assert updated.json()["name"] == "Renamed"
        assert updated.json()["description"] == "v2"

        listed = client.get("/api/projects")
        assert [item["id"] for item in listed.json()] == [project["id"]]

        deleted = client.delete(f"/api/projects/{project['id']}")
        assert deleted.status_code == 204
        assert client.get(f"/api/projects/{project['id']}").status_code == 404


def test_project_validation(app_factory) -> None:
    with app_factory("single_user") as client:
        assert client.post("/api/projects", json={"name": ""}).status_code == 422
        assert client.get("/api/projects/999").status_code == 404


def test_projects_are_isolated_between_users(app_factory) -> None:
    with app_factory("multi_user") as client:
        client.post("/api/auth/register", json={"username": "alice", "password": "password123"})
        client.post("/api/auth/login", json={"username": "alice", "password": "password123"})
        created = client.post("/api/projects", json={"name": "Alice project"})
        assert created.status_code == 201
        project_id = created.json()["id"]
        client.post("/api/auth/logout")

        client.post("/api/auth/register", json={"username": "bob", "password": "password456"})
        client.post("/api/auth/login", json={"username": "bob", "password": "password456"})
        assert client.get("/api/projects").json() == []
        assert client.get(f"/api/projects/{project_id}").status_code == 404
        assert (
            client.patch(f"/api/projects/{project_id}", json={"name": "Hijacked"}).status_code
            == 404
        )
        assert client.delete(f"/api/projects/{project_id}").status_code == 404
        client.post("/api/auth/logout")

        client.post("/api/auth/login", json={"username": "alice", "password": "password123"})
        assert client.get(f"/api/projects/{project_id}").json()["name"] == "Alice project"
