from __future__ import annotations

import json
import struct

import pytest

import app.graphs.export as export_module
from tests.api.analysis_test_support import analysis_cache_count, disable_analysis_run


@pytest.fixture
def app_factory(both_backends_app_factory):
    return both_backends_app_factory


def _create_project(client, name: str = "Exports") -> int:
    response = client.post("/api/projects", json={"name": name})
    assert response.status_code == 201
    return int(response.json()["id"])


def _create_table(
    client,
    project_id: int,
    *,
    name: str = "Data",
    kind: str = "column",
    columns: list[dict[str, object]],
    rows: list[list[str | None]],
) -> dict:
    created = client.post(
        f"/api/projects/{project_id}/tables",
        json={"name": name, "kind": kind, "columns": columns},
    )
    assert created.status_code == 201
    table = created.json()
    updated = client.patch(f"/api/tables/{table['id']}", json={"rows": rows})
    assert updated.status_code == 200
    return updated.json()


def _column_table(client, project_id: int, *, name: str = "Dose response") -> dict:
    return _create_table(
        client,
        project_id,
        name=name,
        columns=[
            {"title": "Control", "role": "value", "group": None},
            {"title": "Treated", "role": "value", "group": None},
        ],
        rows=[["1", "3"], ["2", "4"], ["3", "5"]],
    )


def _xy_table(client, project_id: int, *, name: str = "Curve") -> dict:
    return _create_table(
        client,
        project_id,
        name=name,
        kind="xy",
        columns=[
            {"title": "X", "role": "x", "group": None},
            {"title": "Y", "role": "y", "group": None},
        ],
        rows=[["1", "10"], ["2", "20"], ["3", "30"]],
    )


def _grouped_table(client, project_id: int, *, name: str = "Groups") -> dict:
    return _create_table(
        client,
        project_id,
        name=name,
        kind="grouped",
        columns=[
            {"title": "A", "role": "value", "group": "Set 1"},
            {"title": "B", "role": "value", "group": "Set 2"},
        ],
        rows=[["1", "5"], ["3", "7"]],
    )


def test_exports_return_files_and_echo_explicit_params(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)

        column = _column_table(client, project_id)
        response = client.post(
            f"/api/tables/{column['id']}/graphs/column/export",
            json={
                "graph": {"graph_type": "bar"},
                "export": {"format": "png", "width_inches": 4, "height_inches": 3, "dpi": 150},
            },
        )
        assert response.status_code == 200
        assert response.headers["content-type"] == "image/png"
        assert (
            response.headers["content-disposition"]
            == 'attachment; filename="Dose-response-column.png"'
        )
        assert json.loads(response.headers["x-refract-export-params"]) == {
            "format": "png",
            "width_inches": 4.0,
            "height_inches": 3.0,
            "dpi": 150,
        }
        assert response.content.startswith(b"\x89PNG\r\n\x1a\n")
        assert struct.unpack(">II", response.content[16:24]) == (600, 450)

        xy = _xy_table(client, project_id)
        response = client.post(
            f"/api/tables/{xy['id']}/graphs/xy/export",
            json={"export": {"format": "svg", "width_inches": 6, "height_inches": 4}},
        )
        assert response.status_code == 200
        assert response.headers["content-type"] == "image/svg+xml"
        assert response.headers["content-disposition"] == 'attachment; filename="Curve-xy.svg"'
        assert response.content.startswith(b"<svg")
        assert b'width="576" height="384"' in response.content

        custom = client.post(
            f"/api/tables/{xy['id']}/graphs/xy/export",
            json={
                "graph": {
                    "graph_type": "nonlinear",
                    "equation": "custom",
                    "custom_equation": {
                        "expression": "a + b * X",
                        "parameters": ["a", "b"],
                    },
                    "initial_values": {"a": 0.0, "b": 1.0},
                },
                "export": {"format": "svg", "width_inches": 6, "height_inches": 4},
            },
        )
        assert custom.status_code == 200
        assert custom.headers["content-type"] == "image/svg+xml"
        assert custom.content.startswith(b"<svg")

        grouped = _grouped_table(client, project_id)
        response = client.post(
            f"/api/tables/{grouped['id']}/graphs/grouped/export",
            json={"export": {"format": "pdf", "width_inches": 6, "height_inches": 4}},
        )
        assert response.status_code == 200
        assert response.headers["content-type"] == "application/pdf"
        assert (
            response.headers["content-disposition"] == 'attachment; filename="Groups-grouped.pdf"'
        )
        assert response.content.startswith(b"%PDF-")


def test_export_reflects_style_and_cell_edits(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _column_table(client, project_id)
        payload = {
            "graph": {
                "graph_type": "bar",
                "style": {"color": "#aa3300", "title": "Dose response"},
            },
            "export": {"format": "svg"},
        }
        first = client.post(f"/api/tables/{table['id']}/graphs/column/export", json=payload)
        assert first.status_code == 200
        assert b"rgb(170, 51, 0)" in first.content
        assert b"Dose response" in first.content

        edited = client.patch(
            f"/api/tables/{table['id']}/cells",
            json={"updates": [{"row": 0, "col": 0, "value": "10"}]},
        )
        assert edited.status_code == 200
        second = client.post(f"/api/tables/{table['id']}/graphs/column/export", json=payload)
        assert second.status_code == 200
        assert second.content != first.content


def test_export_rejects_invalid_params_and_wrong_kind(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _column_table(client, project_id)
        for payload in (
            {"export": {"format": "gif"}},
            {"export": {"dpi": 601}},
            {"export": {"width_inches": 0.5}},
            {"export": {"width_inches": 30, "height_inches": 5, "dpi": 600}},
            {"graph": {"graph_type": "pie"}},
            {"graph": {"bar_statistic": "median", "error_bar": "sd"}},
        ):
            response = client.post(f"/api/tables/{table['id']}/graphs/column/export", json=payload)
            assert response.status_code == 422, payload

        xy = _xy_table(client, project_id)
        assert client.post(f"/api/tables/{xy['id']}/graphs/column/export").status_code == 422
        assert client.post(f"/api/tables/{xy['id']}/graphs/xy/export").status_code == 200
        assert client.post(f"/api/tables/{xy['id']}/graphs/grouped/export").status_code == 422
        assert client.post("/api/tables/999/graphs/column/export").status_code == 404


def test_export_renderer_failure_returns_503(app_factory, monkeypatch) -> None:
    def fail(*_args, **_kwargs):
        raise RuntimeError("no browser")

    monkeypatch.setattr(export_module.pio, "to_image", fail)
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _column_table(client, project_id)
        response = client.post(f"/api/tables/{table['id']}/graphs/column/export")
        assert response.status_code == 503
        assert "could not be rendered" in response.json()["detail"]


def test_export_defaults_roundtrip_and_owner_scope(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _column_table(client, project_id)
        defaults = client.get(f"/api/tables/{table['id']}/graphs/export-defaults")
        assert defaults.status_code == 200
        assert defaults.json() == {
            "table_id": table["id"],
            "params": {
                "format": "png",
                "width_inches": 8.0,
                "height_inches": 5.0,
                "dpi": 300,
            },
            "saved": False,
        }

        custom = {
            "format": "svg",
            "width_inches": 6.5,
            "height_inches": 4.0,
            "dpi": 144,
        }
        saved = client.put(f"/api/tables/{table['id']}/graphs/export-defaults", json=custom)
        assert saved.status_code == 200
        assert saved.json() == {
            "table_id": table["id"],
            "params": custom,
            "saved": True,
        }
        loaded = client.get(f"/api/tables/{table['id']}/graphs/export-defaults")
        assert loaded.json()["saved"] is True
        assert loaded.json()["params"] == custom

        invalid = client.put(
            f"/api/tables/{table['id']}/graphs/export-defaults",
            json={"format": "png", "dpi": 1000},
        )
        assert invalid.status_code == 422

        cleared = client.delete(f"/api/tables/{table['id']}/graphs/export-defaults")
        assert cleared.status_code == 200
        assert cleared.json()["saved"] is False
        assert cleared.json()["params"]["format"] == "png"

    with app_factory("multi_user") as client:
        client.post("/api/auth/register", json={"username": "alice", "password": "password123"})
        client.post("/api/auth/login", json={"username": "alice", "password": "password123"})
        project_id = _create_project(client, "Alice")
        table = _column_table(client, project_id)
        assert (
            client.put(
                f"/api/tables/{table['id']}/graphs/export-defaults",
                json={"format": "pdf"},
            ).status_code
            == 200
        )
        client.post("/api/auth/logout")

        client.post("/api/auth/register", json={"username": "bob", "password": "password456"})
        client.post("/api/auth/login", json={"username": "bob", "password": "password456"})
        assert client.get(f"/api/tables/{table['id']}/graphs/export-defaults").status_code == 404
        assert (
            client.put(
                f"/api/tables/{table['id']}/graphs/export-defaults",
                json={"format": "png"},
            ).status_code
            == 404
        )
        assert client.delete(f"/api/tables/{table['id']}/graphs/export-defaults").status_code == 404
        assert client.post(f"/api/tables/{table['id']}/graphs/column/export").status_code == 404


def test_saved_defaults_are_removed_with_table(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _column_table(client, project_id)
        client.put(
            f"/api/tables/{table['id']}/graphs/export-defaults",
            json={"format": "svg"},
        )
        deleted = client.delete(f"/api/tables/{table['id']}")
        assert deleted.status_code == 204
        assert client.get(f"/api/tables/{table['id']}/graphs/export-defaults").status_code == 404


def test_export_uses_new_saved_defaults_only_when_requested(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _column_table(client, project_id)
        saved = client.put(
            f"/api/tables/{table['id']}/graphs/export-defaults",
            json={"format": "svg", "width_inches": 6, "height_inches": 4, "dpi": 100},
        )
        assert saved.status_code == 200
        response = client.post(
            f"/api/tables/{table['id']}/graphs/column/export",
            json={"export": saved.json()["params"]},
        )
        assert response.status_code == 200
        assert response.headers["content-type"] == "image/svg+xml"
        assert b'width="576" height="384"' in response.content


def test_graph_exports_use_analysis_worker_and_cache(app_factory, monkeypatch) -> None:
    parent_calls = disable_analysis_run(monkeypatch, "descriptive", "multiple-t-tests")
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        column = _column_table(client, project_id)
        grouped = _grouped_table(client, project_id)
        paths = [
            f"/api/tables/{column['id']}/graphs/column/export",
            f"/api/tables/{column['id']}/graphs/volcano/export",
            f"/api/tables/{grouped['id']}/graphs/grouped/export",
        ]
        for path in paths:
            first = client.post(path, json={"export": {"format": "svg"}})
            assert first.status_code == 200, path
            second = client.post(path, json={"export": {"format": "svg"}})
            assert second.status_code == 200, path
        assert parent_calls == []
        assert analysis_cache_count(client) == 4


def test_export_analysis_timeout_returns_504(app_factory) -> None:
    with app_factory("single_user", analysis_timeout_seconds=0.001) as client:
        project_id = _create_project(client)
        table = _column_table(client, project_id)
        response = client.post(f"/api/tables/{table['id']}/graphs/column/export")
        assert response.status_code == 504
