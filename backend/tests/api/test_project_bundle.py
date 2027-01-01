from __future__ import annotations

import io
import json
import zipfile

from tests.api.analysis_test_support import disable_analysis_run


def _create_project(client, name: str = "Bundle") -> int:
    response = client.post("/api/projects", json={"name": name})
    assert response.status_code == 201
    return int(response.json()["id"])


def _create_table(client, project_id: int) -> dict:
    created = client.post(
        f"/api/projects/{project_id}/tables",
        json={
            "name": "Data",
            "kind": "column",
            "columns": [{"title": "A", "role": "value", "group": None}],
        },
    )
    assert created.status_code == 201
    table = created.json()
    updated = client.patch(f"/api/tables/{table['id']}", json={"rows": [["1"], ["2"]]})
    assert updated.status_code == 200
    return updated.json()


def test_project_bundle_contains_manifest_and_table(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(client, project_id)

        response = client.get(f"/api/projects/{project_id}/bundle")
        assert response.status_code == 200
        assert response.headers["content-type"] == "application/zip"

        archive = zipfile.ZipFile(io.BytesIO(response.content))
        names = archive.namelist()
        assert "manifest.json" in names
        assert f"tables/{table['id']}.json" in names
        assert "project.json" in names

        manifest = json.loads(archive.read("manifest.json"))
        assert manifest["format"] == "refract-bundle"
        assert manifest["version"] == 1
        assert manifest["project_id"] == project_id
        paths = {entry["path"] for entry in manifest["files"]}
        assert "manifest.json" not in paths
        assert "project.json" in paths

        # Determinism: two calls yield identical bytes.
        second = client.get(f"/api/projects/{project_id}/bundle")
        assert second.status_code == 200
        assert second.content == response.content


def test_project_bundle_owner_scope(app_factory) -> None:
    with app_factory("multi_user") as client:
        client.post("/api/auth/register", json={"username": "alice", "password": "password123"})
        client.post("/api/auth/login", json={"username": "alice", "password": "password123"})
        project_id = _create_project(client, "Alice")
        client.post("/api/auth/logout")

        client.post("/api/auth/register", json={"username": "bob", "password": "password456"})
        client.post("/api/auth/login", json={"username": "bob", "password": "password456"})
        assert client.get(f"/api/projects/{project_id}/bundle").status_code == 404
