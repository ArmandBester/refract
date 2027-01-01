from __future__ import annotations

import base64
import hashlib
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


def test_project_bundle_manifest_hashes_and_data_match(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(client, project_id)
        equation = client.post(
            f"/api/projects/{project_id}/custom-equations",
            json={"name": "Eq", "expression": "x + 1", "parameters": ["x"]},
        )
        assert equation.status_code == 201

        response = client.get(f"/api/projects/{project_id}/bundle")
        assert response.status_code == 200
        archive = zipfile.ZipFile(io.BytesIO(response.content))
        manifest = json.loads(archive.read("manifest.json"))

        for entry in manifest["files"]:
            data = archive.read(entry["path"])
            assert hashlib.sha256(data).hexdigest() == entry["sha256"]
            assert len(data) == entry["size"]

        table_payload = json.loads(archive.read(f"tables/{table['id']}.json"))
        assert table_payload["name"] == table["name"]
        assert table_payload["kind"] == table["kind"]
        assert table_payload["columns"] == table["columns"]
        assert table_payload["rows"] == table["rows"]

        equations = json.loads(archive.read("custom_equations.json"))
        assert equations[0]["name"] == "Eq"
        assert equations[0]["expression"] == "x + 1"
        assert equations[0]["parameters"] == ["x"]


def test_project_bundle_import_restores_data(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(client, project_id)
        equation = client.post(
            f"/api/projects/{project_id}/custom-equations",
            json={"name": "Eq", "expression": "x + 1", "parameters": ["x"]},
        )
        assert equation.status_code == 201

        exported = client.get(f"/api/projects/{project_id}/bundle")
        assert exported.status_code == 200
        import_response = client.post(
            "/api/projects/import-bundle",
            json={"content_base64": base64.b64encode(exported.content).decode()},
        )
        assert import_response.status_code == 200, import_response.text
        restored_project_id = import_response.json()["id"]
        assert restored_project_id != project_id

        restored_tables = client.get(f"/api/projects/{restored_project_id}/tables")
        assert restored_tables.status_code == 200
        assert len(restored_tables.json()) == 1
        restored_table = client.get(
            f"/api/tables/{restored_tables.json()[0]['id']}"
        ).json()
        assert restored_table["columns"] == table["columns"]
        assert restored_table["rows"] == table["rows"]

        restored_equations = client.get(
            f"/api/projects/{restored_project_id}/custom-equations"
        )
        assert restored_equations.status_code == 200
        assert restored_equations.json()[0]["name"] == "Eq"


def test_project_bundle_round_trip_data_matches(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(client, project_id)
        client.post(
            f"/api/projects/{project_id}/custom-equations",
            json={"name": "Eq", "expression": "x + 1", "parameters": ["x"]},
        )

        first_export = client.get(f"/api/projects/{project_id}/bundle")
        assert first_export.status_code == 200
        imported = client.post(
            "/api/projects/import-bundle",
            json={"content_base64": base64.b64encode(first_export.content).decode()},
        )
        assert imported.status_code == 200
        restored_project_id = imported.json()["id"]

        second_export = client.get(f"/api/projects/{restored_project_id}/bundle")
        assert second_export.status_code == 200

        first_archive = zipfile.ZipFile(io.BytesIO(first_export.content))
        second_archive = zipfile.ZipFile(io.BytesIO(second_export.content))

        first_table = json.loads(first_archive.read(f"tables/{table['id']}.json"))
        second_table_name = json.loads(second_archive.read("tables/index.json"))[0]["name"]
        second_table = json.loads(
            second_archive.read(
                [name for name in second_archive.namelist() if name.startswith("tables/") and name.endswith(".json") and name != "tables/index.json"][0]
            )
        )
        assert second_table["name"] == first_table["name"]
        assert second_table["kind"] == first_table["kind"]
        assert second_table["columns"] == first_table["columns"]
        assert second_table["rows"] == first_table["rows"]

        first_equations = json.loads(first_archive.read("custom_equations.json"))
        second_equations = json.loads(second_archive.read("custom_equations.json"))
        assert [
            {key: value for key, value in item.items() if key != "id"}
            for item in first_equations
        ] == [
            {key: value for key, value in item.items() if key != "id"}
            for item in second_equations
        ]


def test_project_bundle_import_rejects_invalid_zip(app_factory) -> None:
    with app_factory("single_user") as client:
        response = client.post(
            "/api/projects/import-bundle",
            json={"content_base64": base64.b64encode(b"not a zip").decode()},
        )
        assert response.status_code == 422


def test_project_bundle_import_rejects_missing_manifest(app_factory) -> None:
    with app_factory("single_user") as client:
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w") as archive:
            archive.writestr("project.json", b'{"name": "Missing manifest"}')
        response = client.post(
            "/api/projects/import-bundle",
            json={"content_base64": base64.b64encode(buffer.getvalue()).decode()},
        )
        assert response.status_code == 422


def test_project_bundle_import_rejects_checksum_mismatch(app_factory) -> None:
    with app_factory("single_user") as client:
        project_json = b'{"name": "Bad checksum"}'
        manifest = {
            "format": "refract-bundle",
            "version": 1,
            "files": [
                {"path": "project.json", "sha256": "0" * 64, "size": len(project_json)}
            ],
        }
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w") as archive:
            archive.writestr("manifest.json", json.dumps(manifest))
            archive.writestr("project.json", project_json)
        response = client.post(
            "/api/projects/import-bundle",
            json={"content_base64": base64.b64encode(buffer.getvalue()).decode()},
        )
        assert response.status_code == 422


def test_project_bundle_import_rejects_tampered_table(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(client, project_id)
        exported = client.get(f"/api/projects/{project_id}/bundle")
        assert exported.status_code == 200

        archive = zipfile.ZipFile(io.BytesIO(exported.content))
        tampered = io.BytesIO()
        with zipfile.ZipFile(tampered, "w") as output:
            for name in archive.namelist():
                data = archive.read(name)
                if name == f"tables/{table['id']}.json":
                    data = data.replace(b'"rows":', b'"rowsX":')
                output.writestr(name, data)

        response = client.post(
            "/api/projects/import-bundle",
            json={"content_base64": base64.b64encode(tampered.getvalue()).decode()},
        )
        assert response.status_code == 422


def test_project_bundle_import_into_different_owner(app_factory) -> None:
    with app_factory("multi_user") as client:
        client.post("/api/auth/register", json={"username": "alice", "password": "password123"})
        client.post("/api/auth/login", json={"username": "alice", "password": "password123"})
        project_id = _create_project(client, "Alice")
        table = _create_table(client, project_id)
        exported = client.get(f"/api/projects/{project_id}/bundle")
        assert exported.status_code == 200
        client.post("/api/auth/logout")

        client.post("/api/auth/register", json={"username": "bob", "password": "password456"})
        client.post("/api/auth/login", json={"username": "bob", "password": "password456"})
        imported = client.post(
            "/api/projects/import-bundle",
            json={"content_base64": base64.b64encode(exported.content).decode()},
        )
        assert imported.status_code == 200
        restored_project_id = imported.json()["id"]

        restored_tables = client.get(f"/api/projects/{restored_project_id}/tables")
        assert restored_tables.status_code == 200
        assert len(restored_tables.json()) == 1
        assert restored_tables.json()[0]["column_count"] == len(table["columns"])


def test_project_bundle_dry_run_valid(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        _create_table(client, project_id)
        exported = client.get(f"/api/projects/{project_id}/bundle")
        assert exported.status_code == 200

        before = client.get("/api/projects")
        assert before.status_code == 200
        before_count = len(before.json())

        response = client.post(
            "/api/projects/import-bundle",
            json={"content_base64": base64.b64encode(exported.content).decode(), "dry_run": True},
        )
        assert response.status_code == 200
        assert response.json()["valid"] is True
        assert response.json()["table_count"] == 1

        after = client.get("/api/projects")
        assert after.status_code == 200
        assert len(after.json()) == before_count


def test_project_bundle_dry_run_invalid_checksum(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        _create_table(client, project_id)
        exported = client.get(f"/api/projects/{project_id}/bundle")
        assert exported.status_code == 200

        archive = zipfile.ZipFile(io.BytesIO(exported.content))
        tampered = io.BytesIO()
        with zipfile.ZipFile(tampered, "w") as output:
            for name in archive.namelist():
                data = archive.read(name)
                if name == "project.json":
                    data = data.replace(b"Bundle", b"Changed")
                output.writestr(name, data)

        response = client.post(
            "/api/projects/import-bundle",
            json={"content_base64": base64.b64encode(tampered.getvalue()).decode(), "dry_run": True},
        )
        assert response.status_code == 422


def test_project_bundle_round_trip_graph_settings(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(client, project_id)
        settings_response = client.put(
            f"/api/tables/{table['id']}/graphs/column/settings",
            json={},
        )
        assert settings_response.status_code == 200

        original_table = client.get(f"/api/tables/{table['id']}")
        assert original_table.status_code == 200
        original_settings = original_table.json().get("graph_settings")

        exported = client.get(f"/api/projects/{project_id}/bundle")
        assert exported.status_code == 200
        imported = client.post(
            "/api/projects/import-bundle",
            json={"content_base64": base64.b64encode(exported.content).decode()},
        )
        assert imported.status_code == 200
        restored_project_id = imported.json()["id"]

        restored_tables = client.get(f"/api/projects/{restored_project_id}/tables")
        assert restored_tables.status_code == 200
        restored_table_id = restored_tables.json()[0]["id"]
        restored_table = client.get(f"/api/tables/{restored_table_id}")
        assert restored_table.status_code == 200
        assert restored_table.json().get("graph_settings") == original_settings


def test_project_bundle_round_trip_layouts(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(client, project_id)
        table_id = table["id"]

        created = client.post(
            f"/api/projects/{project_id}/layouts",
            json={
                "name": "My layout",
                "spec": {
                    "rows": 2,
                    "columns": 2,
                    "panels": [
                        {
                            "row": 0,
                            "col": 0,
                            "rowspan": 1,
                            "colspan": 1,
                            "table_id": table_id,
                            "graph_family": "column",
                        }
                    ],
                },
            },
        )
        assert created.status_code == 201, created.text
        original_layout = created.json()

        exported = client.get(f"/api/projects/{project_id}/bundle")
        assert exported.status_code == 200
        assert "layouts.json" in zipfile.ZipFile(io.BytesIO(exported.content)).namelist()

        imported = client.post(
            "/api/projects/import-bundle",
            json={"content_base64": base64.b64encode(exported.content).decode()},
        )
        assert imported.status_code == 200
        restored_project_id = imported.json()["id"]

        restored_layouts = client.get(f"/api/projects/{restored_project_id}/layouts")
        assert restored_layouts.status_code == 200
        assert len(restored_layouts.json()) == 1
        restored_layout = restored_layouts.json()[0]
        assert restored_layout["name"] == original_layout["name"]
        assert restored_layout["spec"]["rows"] == original_layout["spec"]["rows"]
        assert restored_layout["spec"]["columns"] == original_layout["spec"]["columns"]
        assert len(restored_layout["spec"]["panels"]) == 1
        panel = restored_layout["spec"]["panels"][0]
        assert panel["graph_family"] == "column"

        restored_tables = client.get(f"/api/projects/{restored_project_id}/tables")
        assert restored_tables.status_code == 200
        restored_table_id = restored_tables.json()[0]["id"]
        assert panel["table_id"] == restored_table_id
        assert restored_table_id != table_id
