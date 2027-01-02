from __future__ import annotations

import time

import pytest


@pytest.fixture
def app_factory(both_backends_app_factory):
    return both_backends_app_factory


def _create_project(client, name="AUCG"):
    response = client.post("/api/projects", json={"name": name})
    assert response.status_code == 201
    return int(response.json()["id"])


def _create_table(client, project_id, rows=None, name="XY"):
    created = client.post(
        f"/api/projects/{project_id}/tables",
        json={
            "name": name,
            "kind": "xy",
            "columns": [
                {"title": "X", "role": "x", "group": None},
                {"title": "Y", "role": "y", "group": None},
            ],
        },
    )
    assert created.status_code == 201, created.text
    table = created.json()
    updated = client.patch(
        f"/api/tables/{table['id']}", json={"rows": rows or [["1", "2"], ["2", "4"], ["3", "5"], ["4", "7"]]}
    )
    assert updated.status_code == 200, updated.text
    return updated.json()


def test_auc_graph_endpoint_settings_export_and_scoping(app_factory, monkeypatch):
    from app.services import auc_graphs as auc_service

    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(client, project_id)
        table_id = table["id"]

        response = client.post(f"/api/tables/{table_id}/graphs/auc")
        assert response.status_code == 200, response.text
        result = response.json()
        assert result["auc"] is not None
        assert result["params"]["show_baseline"] is True
        assert result["params"]["show_range"] is True
        assert result["params"]["analysis"]["baseline"] == 0.0
        assert len(result["figure"]["data"]) >= 1

        custom = {
            "analysis": {"baseline": 1.0, "x_from": None, "x_to": None},
            "show_baseline": False,
            "show_range": False,
            "show_auc_annotation": True,
            "style": {"title": "AUC export"},
        }
        computed = client.post(f"/api/tables/{table_id}/graphs/auc", json=custom)
        assert computed.status_code == 200, computed.text
        computed_result = computed.json()
        assert computed_result["params"]["analysis"]["baseline"] == 1.0
        assert computed_result["params"]["show_baseline"] is False
        assert computed_result["params"]["show_range"] is False
        assert computed_result["params"]["show_auc_annotation"] is True
        assert computed_result["figure"]["layout"]["title"]["text"] == "AUC export"

        initial = client.get(f"/api/tables/{table_id}/graphs/auc/settings")
        assert initial.status_code == 200
        assert initial.json()["saved"] is False

        saved = client.put(f"/api/tables/{table_id}/graphs/auc/settings", json=custom)
        assert saved.status_code == 200
        assert saved.json()["saved"] is True

        cleared = client.delete(f"/api/tables/{table_id}/graphs/auc/settings")
        assert cleared.status_code == 200
        assert cleared.json()["saved"] is False

        original = auc_service.render_graph_export
        captured = []

        def capture(figure, export_params, *, filename_stem):
            captured.append(figure)
            return original(figure, export_params, filename_stem=filename_stem)

        monkeypatch.setattr(auc_service, "render_graph_export", capture)
        exported = client.post(
            f"/api/tables/{table_id}/graphs/auc/export",
            json={
                "graph": {"style": {"title": "AUC export"}},
                "export": {"format": "svg", "width_inches": 6, "height_inches": 4, "dpi": 150},
            },
        )
        assert exported.status_code == 200, exported.text
        assert exported.headers["content-type"] == "image/svg+xml"
        assert b"AUC export" in exported.content

        # wrong kind
        col = client.post(
            f"/api/projects/{project_id}/tables",
            json={"name": "Col", "kind": "column", "columns": [{"title": "A", "role": "value", "group": None}]},
        ).json()
        wrong = client.post(f"/api/tables/{col['id']}/graphs/auc")
        assert wrong.status_code == 422
        assert client.post("/api/tables/9999/graphs/auc").status_code == 404

    with app_factory("multi_user") as client:
        client.post("/api/auth/register", json={"username": "alice", "password": "password123"})
        client.post("/api/auth/login", json={"username": "alice", "password": "password123"})
        project_id = _create_project(client)
        table = _create_table(client, project_id)
        assert client.post(f"/api/tables/{table['id']}/graphs/auc").status_code == 200
        client.post("/api/auth/logout")

        client.post("/api/auth/register", json={"username": "bob", "password": "password456"})
        client.post("/api/auth/login", json={"username": "bob", "password": "password456"})
        assert client.post(f"/api/tables/{table['id']}/graphs/auc").status_code == 404
        assert client.get(f"/api/tables/{table['id']}/graphs/auc/settings").status_code == 404