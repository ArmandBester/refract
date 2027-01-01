from __future__ import annotations

import base64
import io

import pytest

from tests.api.analysis_test_support import disable_analysis_run


def _create_project(client, name: str = "Import") -> int:
    response = client.post("/api/projects", json={"name": name})
    assert response.status_code == 201
    return int(response.json()["id"])


def test_preview_csv_import(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        csv_text = "X,Y\n1,10\n2,20\n"
        payload = {
            "filename": "data.csv",
            "content_base64": base64.b64encode(csv_text.encode()).decode(),
            "has_header": True,
        }
        response = client.post(
            f"/api/projects/{project_id}/tables/import/preview", json=payload
        )
        assert response.status_code == 200
        body = response.json()
        assert body["titles"] == ["X", "Y"]
        assert body["rows"] == [["1", "10"], ["2", "20"]]
        assert body["inferred"][0]["is_numeric"] is True
        assert body["inferred"][1]["is_numeric"] is True


def test_import_excel_file(app_factory) -> None:
    import openpyxl

    with app_factory("single_user") as client:
        project_id = _create_project(client)
        workbook = openpyxl.Workbook()
        sheet = workbook.active
        sheet.append(["A", "B"])
        sheet.append([1, 2])
        sheet.append([3, 4])
        buffer = io.BytesIO()
        workbook.save(buffer)
        content = buffer.getvalue()

        preview = client.post(
            f"/api/projects/{project_id}/tables/import/preview",
            json={
                "filename": "data.xlsx",
                "content_base64": base64.b64encode(content).decode(),
                "has_header": True,
            },
        )
        assert preview.status_code == 200
        assert preview.json()["titles"] == ["A", "B"]

        created = client.post(
            f"/api/projects/{project_id}/tables/import/file",
            json={
                "name": "Excel table",
                "kind": "column",
                "filename": "data.xlsx",
                "content_base64": base64.b64encode(content).decode(),
                "has_header": True,
            },
        )
        assert created.status_code == 201
        assert created.json()["name"] == "Excel table"
        assert len(created.json()["columns"]) == 2
        assert len(created.json()["rows"]) == 2


def test_preview_invalid_base64(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        response = client.post(
            f"/api/projects/{project_id}/tables/import/preview",
            json={"filename": "data.csv", "content_base64": "!!!", "has_header": True},
        )
        assert response.status_code == 422


def test_preview_owner_scope(app_factory) -> None:
    with app_factory("multi_user") as client:
        client.post("/api/auth/register", json={"username": "alice", "password": "password123"})
        client.post("/api/auth/login", json={"username": "alice", "password": "password123"})
        project_id = _create_project(client, "Alice")
        client.post("/api/auth/logout")

        client.post("/api/auth/register", json={"username": "bob", "password": "password456"})
        client.post("/api/auth/login", json={"username": "bob", "password": "password456"})
        csv_text = "X,Y\n1,2\n"
        response = client.post(
            f"/api/projects/{project_id}/tables/import/preview",
            json={
                "filename": "data.csv",
                "content_base64": base64.b64encode(csv_text.encode()).decode(),
                "has_header": True,
            },
        )
        assert response.status_code == 404
