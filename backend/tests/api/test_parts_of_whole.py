from __future__ import annotations

import time

import pytest


@pytest.fixture
def app_factory(both_backends_app_factory):
    return both_backends_app_factory


def _create_project(client, name: str = "Parts") -> int:
    response = client.post("/api/projects", json={"name": name})
    assert response.status_code == 201
    return int(response.json()["id"])


def _columns() -> list[dict[str, object]]:
    return [
        {"title": "Label", "role": "label", "group": None},
        {"title": "Value", "role": "value", "group": None},
    ]


def _create_table(
    client,
    project_id: int,
    rows: list[list[str | None]] | None = None,
    name: str = "Shares",
) -> dict:
    created = client.post(
        f"/api/projects/{project_id}/tables",
        json={"name": name, "kind": "parts_of_whole", "columns": _columns()},
    )
    assert created.status_code == 201, created.text
    table = created.json()
    if rows is not None:
        updated = client.patch(f"/api/tables/{table['id']}", json={"rows": rows})
        assert updated.status_code == 200, updated.text
        table = updated.json()
    return table


def _wait_job(client, job_id: str, timeout: float = 10.0) -> dict:
    deadline = time.monotonic() + timeout
    while True:
        response = client.get(f"/api/analysis-jobs/{job_id}")
        assert response.status_code == 200
        body = response.json()
        if body["status"] in {"completed", "failed"}:
            return body
        assert time.monotonic() < deadline, "timed out waiting for analysis job"
        time.sleep(0.02)


def test_parts_of_whole_table_defaults_validation_and_import(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        default = client.post(
            f"/api/projects/{project_id}/tables",
            json={"name": "Shares", "kind": "parts_of_whole"},
        )
        assert default.status_code == 201, default.text
        table = default.json()
        assert table["kind"] == "parts_of_whole"
        assert table["columns"] == _columns()
        assert len(table["rows"]) == 10
        table_id = table["id"]

        for columns in (
            [{"title": "Label", "role": "value", "group": None}],
            [
                {"title": "Label", "role": "value", "group": None},
                {"title": "Value", "role": "label", "group": None},
            ],
            _columns() + [{"title": "Extra", "role": "value", "group": None}],
        ):
            bad = client.patch(f"/api/tables/{table_id}", json={"columns": columns})
            assert bad.status_code == 422, columns

        for rows in ([["A", "-1"]], [["A", "abc"]], [["A", "nan"]]):
            bad_rows = client.patch(f"/api/tables/{table_id}", json={"rows": rows})
            assert bad_rows.status_code == 422, rows

        bad_cell = client.patch(
            f"/api/tables/{table_id}/cells",
            json={"updates": [{"row": 0, "col": 1, "value": "-2"}]},
        )
        assert bad_cell.status_code == 422
        good_cell = client.patch(
            f"/api/tables/{table_id}/cells",
            json={
                "updates": [{"row": 0, "col": 0, "value": "A"}, {"row": 0, "col": 1, "value": "4"}]
            },
        )
        assert good_cell.status_code == 200

        imported = client.post(
            f"/api/projects/{project_id}/tables/import",
            json={
                "name": "Imported shares",
                "kind": "parts_of_whole",
                "csv_text": "Label,Value\nA,1\nB,2\nC,3\n",
                "has_header": True,
            },
        )
        assert imported.status_code == 201, imported.text
        assert imported.json()["columns"] == _columns()
        bad_import = client.post(
            f"/api/projects/{project_id}/tables/import",
            json={
                "name": "Bad shares",
                "kind": "parts_of_whole",
                "csv_text": "Label,Value\nA,1\nB,-2\n",
                "has_header": True,
            },
        )
        assert bad_import.status_code == 422


def test_parts_of_whole_analysis_saved_job_and_scoping(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(
            client,
            project_id,
            rows=[["A", "1"], ["B", "2"], ["C", "1"], [None, None]],
        )
        table_id = table["id"]
        response = client.post(f"/api/tables/{table_id}/analyses/parts-of-whole")
        assert response.status_code == 200, response.text
        result = response.json()
        assert result["table_id"] == table_id
        assert result["params"] == {}
        assert result["available"] is True
        assert result["total"] == 4.0
        assert result["rows"] == {"total_rows": 4, "used_rows": 3, "ignored_rows": 1}
        assert [s["label"] for s in result["slices"]] == ["A", "B", "C"]
        assert [s["percent"] for s in result["slices"]] == pytest.approx([25.0, 50.0, 25.0])
        assert any("ignored" in note for note in result["notes"])
        assert result["checks"]
        assert "50%" in result["summary"]

        saved = client.post(
            f"/api/tables/{table_id}/saved-analyses",
            json={"analysis_key": "parts-of-whole", "params": {}},
        )
        assert saved.status_code == 201, saved.text
        detail = client.get(f"/api/saved-analyses/{saved.json()['id']}")
        assert detail.status_code == 200
        assert detail.json()["result"]["slices"][1]["percent"] == pytest.approx(50.0)

        job = client.post(
            f"/api/tables/{table_id}/analysis-jobs",
            json={"analysis_key": "parts-of-whole", "params": {}},
        )
        assert job.status_code == 202, job.text
        done = _wait_job(client, job.json()["id"])
        assert done["status"] == "completed"
        job_result = client.get(f"/api/analysis-jobs/{job.json()['id']}/result").json()
        assert job_result["available"] is True
        assert job_result["total"] == 4.0

        column = client.post(
            f"/api/projects/{project_id}/tables",
            json={"name": "Columns", "kind": "column"},
        ).json()
        wrong_kind = client.post(f"/api/tables/{column['id']}/analyses/parts-of-whole")
        assert wrong_kind.status_code == 422
        assert "Parts-of-whole tables" in wrong_kind.json()["detail"]

    with app_factory("multi_user") as client:
        client.post("/api/auth/register", json={"username": "alice", "password": "password123"})
        client.post("/api/auth/login", json={"username": "alice", "password": "password123"})
        project_id = _create_project(client)
        table = _create_table(client, project_id, rows=[["A", "1"], ["B", "2"]])
        assert client.post(f"/api/tables/{table['id']}/analyses/parts-of-whole").status_code == 200
        client.post("/api/auth/logout")

        client.post("/api/auth/register", json={"username": "bob", "password": "password456"})
        client.post("/api/auth/login", json={"username": "bob", "password": "password456"})
        assert client.post(f"/api/tables/{table['id']}/analyses/parts-of-whole").status_code == 404
        assert client.post("/api/tables/9999/analyses/parts-of-whole").status_code == 404


def _pie_payload() -> dict:
    return {
        "graph_type": "donut",
        "hole": 0.6,
        "show_labels": False,
        "show_legend": False,
        "style": {
            "color": "#2f6f9f",
            "background_color": "#fafafa",
            "font_family": "Georgia, serif",
            "font_size": 16,
            "title": "Saved shares",
            "x_axis_title": "Columns",
            "y_axis_title": "Value",
            "point_shape": "circle",
            "point_size": 9,
            "series_colors": ["#aa3300", "#0033aa"],
        },
    }


def test_pie_graph_endpoint_settings_export_and_scoping(app_factory, monkeypatch) -> None:
    from app.services import pie_graphs as pie_service

    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(client, project_id, rows=[["A", "1"], ["B", "3"]])
        table_id = table["id"]
        response = client.post(f"/api/tables/{table_id}/graphs/pie")
        assert response.status_code == 200, response.text
        result = response.json()
        assert result["labels"] == ["A", "B"]
        assert result["values"] == [1.0, 3.0]
        assert result["params"]["graph_type"] == "pie"
        assert result["params"]["hole"] == 0.5
        assert result["params"]["show_labels"] is True
        assert result["params"]["show_legend"] is True
        assert result["params"]["style"]["series_colors"][0] == "#2f6f9f"
        trace = result["figure"]["data"][0]
        assert trace["type"] == "pie"
        assert trace["hole"] == 0.0
        assert trace["textinfo"] == "label+percent"

        custom = _pie_payload()
        computed = client.post(f"/api/tables/{table_id}/graphs/pie", json=custom)
        assert computed.status_code == 200, computed.text
        computed_result = computed.json()
        assert computed_result["params"] == custom
        trace = computed_result["figure"]["data"][0]
        assert trace["hole"] == 0.6
        assert trace["marker"]["colors"] == ["#aa3300", "#0033aa"]
        assert computed_result["figure"]["layout"]["title"]["text"] == "Saved shares"

        initial = client.get(f"/api/tables/{table_id}/graphs/pie/settings")
        assert initial.status_code == 200
        assert initial.json() == {
            "table_id": table_id,
            "params": result["params"],
            "saved": False,
        }
        saved = client.put(f"/api/tables/{table_id}/graphs/pie/settings", json=custom)
        assert saved.status_code == 200
        assert saved.json() == {"table_id": table_id, "params": custom, "saved": True}
        cleared = client.delete(f"/api/tables/{table_id}/graphs/pie/settings")
        assert cleared.status_code == 200
        assert cleared.json() == {
            "table_id": table_id,
            "params": result["params"],
            "saved": False,
        }

        for payload in (
            {"hole": 0.0},
            {"hole": 1.0},
            {"graph_type": "bar"},
            {"style": {"series_colors": []}},
            {"style": {"series_colors": ["red"]}},
            {"style": {"series_colors": ["#112233"] * 51}},
        ):
            invalid = client.post(f"/api/tables/{table_id}/graphs/pie", json=payload)
            assert invalid.status_code == 422, payload

        original = pie_service.render_graph_export
        captured: list[object] = []

        def capture(figure, export_params, *, filename_stem):
            captured.append(figure)
            return original(figure, export_params, filename_stem=filename_stem)

        monkeypatch.setattr(pie_service, "render_graph_export", capture)
        exported = client.post(
            f"/api/tables/{table_id}/graphs/pie/export",
            json={
                "graph": {"style": {"title": "Pie export"}},
                "export": {"format": "svg", "width_inches": 6, "height_inches": 4, "dpi": 150},
            },
        )
        assert exported.status_code == 200, exported.text
        assert exported.headers["content-type"] == "image/svg+xml"
        assert exported.headers["content-disposition"] == ('attachment; filename="Shares-pie.svg"')
        assert b"Pie export" in exported.content
        displayed = client.post(
            f"/api/tables/{table_id}/graphs/pie", json={"style": {"title": "Pie export"}}
        )
        from app.graphs.models import FigurePayload

        assert captured == [FigurePayload.model_validate(displayed.json()["figure"])]

        column = client.post(
            f"/api/projects/{project_id}/tables",
            json={"name": "Columns", "kind": "column"},
        ).json()
        wrong_kind = client.post(f"/api/tables/{column['id']}/graphs/pie")
        assert wrong_kind.status_code == 422
        assert "Parts-of-whole tables" in wrong_kind.json()["detail"]
        assert client.post("/api/tables/9999/graphs/pie").status_code == 404
        assert client.get(f"/api/tables/{column['id']}/graphs/pie/settings").status_code == 422
        assert client.post(f"/api/tables/{column['id']}/graphs/pie/export").status_code == 422

    with app_factory("multi_user") as client:
        client.post("/api/auth/register", json={"username": "alice", "password": "password123"})
        client.post("/api/auth/login", json={"username": "alice", "password": "password123"})
        project_id = _create_project(client)
        table = _create_table(client, project_id, rows=[["A", "1"], ["B", "2"]])
        assert client.post(f"/api/tables/{table['id']}/graphs/pie").status_code == 200
        client.post("/api/auth/logout")

        client.post("/api/auth/register", json={"username": "bob", "password": "password456"})
        client.post("/api/auth/login", json={"username": "bob", "password": "password456"})
        assert client.post(f"/api/tables/{table['id']}/graphs/pie").status_code == 404
        assert client.get(f"/api/tables/{table['id']}/graphs/pie/settings").status_code == 404
