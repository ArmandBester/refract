from __future__ import annotations

import time

import pytest


@pytest.fixture
def app_factory(both_backends_app_factory):
    return both_backends_app_factory


def _create_project(client, name: str = "ROC") -> int:
    response = client.post("/api/projects", json={"name": name})
    assert response.status_code == 201
    return int(response.json()["id"])


def _columns() -> list[dict[str, object]]:
    return [
        {"title": "Negative", "role": "value", "group": None},
        {"title": "Positive", "role": "value", "group": None},
    ]


def _create_table(
    client,
    project_id: int,
    rows: list[list[str | None]] | None = None,
    name: str = "Markers",
    *,
    kind: str = "column",
    columns: list[dict[str, object]] | None = None,
) -> dict:
    created = client.post(
        f"/api/projects/{project_id}/tables",
        json={"name": name, "kind": kind, "columns": columns or _columns()},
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


_ROWS: list[list[str | None]] = [["1", "2"], ["2", "3"], ["2", "4"], ["3", "5"], ["4", "6"]]


def test_roc_analysis_saved_job_grouped_and_validation(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(client, project_id, rows=_ROWS)
        table_id = table["id"]

        response = client.post(f"/api/tables/{table_id}/analyses/roc")
        assert response.status_code == 200, response.text
        result = response.json()
        assert result["table_id"] == table_id
        assert result["kind"] == "column"
        assert result["params"] == {
            "positive_group": 1,
            "negative_group": 0,
            "alpha": 0.05,
            "confidence_level": 0.95,
        }
        assert result["available"] is True
        assert result["auc"] == pytest.approx(0.8)
        assert result["ci_lower"] == pytest.approx(0.5159742349)
        assert result["ci_upper"] == 1.0
        assert result["p_value"] == pytest.approx(0.0384339302)
        assert result["negative_group"]["title"] == "Negative"
        assert result["negative_group"]["n"] == 5
        assert result["positive_group"]["title"] == "Positive"
        assert result["positive_group"]["n"] == 5
        assert result["points"][0]["threshold"] is None
        assert result["points"][1]["threshold"] == 1.5
        assert len(result["points"]) == 7
        assert result["checks"]
        assert "AUC = 0.8000" in result["summary"]

        swapped = client.post(
            f"/api/tables/{table_id}/analyses/roc",
            json={"positive_group": 0, "negative_group": 1, "alpha": 0.01, "confidence_level": 0.9},
        )
        assert swapped.status_code == 200, swapped.text
        swapped_result = swapped.json()
        assert swapped_result["auc"] == pytest.approx(0.2)
        assert swapped_result["params"]["confidence_level"] == 0.9
        assert swapped_result["positive_group"]["title"] == "Negative"

        for payload in (
            {"positive_group": 1, "negative_group": 1},
            {"positive_group": 2},
            {"negative_group": 2},
            {"alpha": 0},
            {"confidence_level": 1},
        ):
            invalid = client.post(f"/api/tables/{table_id}/analyses/roc", json=payload)
            assert invalid.status_code == 422, payload

        saved = client.post(
            f"/api/tables/{table_id}/saved-analyses",
            json={"analysis_key": "roc", "params": {"positive_group": 1, "negative_group": 0}},
        )
        assert saved.status_code == 201, saved.text
        detail = client.get(f"/api/saved-analyses/{saved.json()['id']}")
        assert detail.status_code == 200
        assert detail.json()["result"]["auc"] == pytest.approx(0.8)

        job = client.post(
            f"/api/tables/{table_id}/analysis-jobs",
            json={"analysis_key": "roc", "params": {}},
        )
        assert job.status_code == 202, job.text
        done = _wait_job(client, job.json()["id"])
        assert done["status"] == "completed"
        job_result = client.get(f"/api/analysis-jobs/{job.json()['id']}/result").json()
        assert job_result["available"] is True
        assert job_result["auc"] == pytest.approx(0.8)

        grouped = _create_table(
            client,
            project_id,
            rows=[["1", "2", "2", "3"], ["2", "2", "4", "5"], ["3", "4", "6", None]],
            name="Grouped markers",
            kind="grouped",
            columns=[
                {"title": "R1", "role": "value", "group": "Control"},
                {"title": "R2", "role": "value", "group": "Control"},
                {"title": "R1", "role": "value", "group": "Disease"},
                {"title": "R2", "role": "value", "group": "Disease"},
            ],
        )
        grouped_response = client.post(f"/api/tables/{grouped['id']}/analyses/roc")
        assert grouped_response.status_code == 200, grouped_response.text
        grouped_result = grouped_response.json()
        assert grouped_result["kind"] == "grouped"
        assert grouped_result["negative_group"]["title"] == "Control"
        assert grouped_result["negative_group"]["n"] == 6
        assert grouped_result["positive_group"]["title"] == "Disease"
        assert grouped_result["positive_group"]["n"] == 5

        xy = client.post(
            f"/api/projects/{project_id}/tables",
            json={"name": "XY", "kind": "xy"},
        ).json()
        wrong_kind = client.post(f"/api/tables/{xy['id']}/analyses/roc")
        assert wrong_kind.status_code == 422
        assert "Column and Grouped tables" in wrong_kind.json()["detail"]

    with app_factory("multi_user") as client:
        client.post("/api/auth/register", json={"username": "alice", "password": "password123"})
        client.post("/api/auth/login", json={"username": "alice", "password": "password123"})
        project_id = _create_project(client)
        table = _create_table(client, project_id, rows=_ROWS)
        assert client.post(f"/api/tables/{table['id']}/analyses/roc").status_code == 200
        client.post("/api/auth/logout")

        client.post("/api/auth/register", json={"username": "bob", "password": "password456"})
        client.post("/api/auth/login", json={"username": "bob", "password": "password456"})
        assert client.post(f"/api/tables/{table['id']}/analyses/roc").status_code == 404
        assert client.post("/api/tables/9999/analyses/roc").status_code == 404


def _graph_payload() -> dict:
    return {
        "analysis": {
            "positive_group": 1,
            "negative_group": 0,
            "alpha": 0.05,
            "confidence_level": 0.95,
        },
        "show_diagonal": False,
        "show_auc_annotation": True,
        "style": {
            "color": "#2f6f9f",
            "background_color": "#fafafa",
            "font_family": "Georgia, serif",
            "font_size": 16,
            "title": "Saved ROC",
            "x_axis_title": "1 - specificity",
            "y_axis_title": "Sensitivity",
            "point_shape": "circle",
            "point_size": 9,
            "line_width": 3,
        },
    }


def test_roc_graph_endpoint_settings_export_and_scoping(app_factory, monkeypatch) -> None:
    from app.services import roc_graphs as roc_service

    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(client, project_id, rows=_ROWS)
        table_id = table["id"]

        response = client.post(f"/api/tables/{table_id}/graphs/roc")
        assert response.status_code == 200, response.text
        result = response.json()
        assert result["auc"] == pytest.approx(0.8)
        assert result["params"]["show_diagonal"] is True
        assert result["params"]["show_auc_annotation"] is False
        assert result["params"]["analysis"]["positive_group"] == 1
        assert result["params"]["style"]["line_width"] == 2.0
        assert len(result["figure"]["data"]) == 2
        assert result["figure"]["data"][1]["line"]["dash"] == "dash"

        custom = _graph_payload()
        computed = client.post(f"/api/tables/{table_id}/graphs/roc", json=custom)
        assert computed.status_code == 200, computed.text
        computed_result = computed.json()
        assert computed_result["params"] == custom
        assert len(computed_result["figure"]["data"]) == 1
        annotation = computed_result["figure"]["layout"]["annotations"][0]
        assert annotation["text"] == "AUC = 0.8000 (CI 0.5160 to 1.0000)"
        assert computed_result["figure"]["layout"]["title"]["text"] == "Saved ROC"

        initial = client.get(f"/api/tables/{table_id}/graphs/roc/settings")
        assert initial.status_code == 200
        assert initial.json() == {
            "table_id": table_id,
            "params": result["params"],
            "saved": False,
        }
        saved = client.put(f"/api/tables/{table_id}/graphs/roc/settings", json=custom)
        assert saved.status_code == 200
        assert saved.json() == {"table_id": table_id, "params": custom, "saved": True}
        column_settings = client.get(f"/api/tables/{table_id}/graphs/column/settings")
        assert column_settings.status_code == 200
        assert column_settings.json()["saved"] is False
        cleared = client.delete(f"/api/tables/{table_id}/graphs/roc/settings")
        assert cleared.status_code == 200
        assert cleared.json() == {
            "table_id": table_id,
            "params": result["params"],
            "saved": False,
        }

        for payload in (
            {"analysis": {"positive_group": 1, "negative_group": 1}},
            {"analysis": {"positive_group": 2}},
            {"analysis": {"negative_group": 2}},
            {"analysis": {"alpha": 0}},
            {"style": {"line_width": 0.1}},
            {"style": {"color": "red"}},
        ):
            invalid = client.post(f"/api/tables/{table_id}/graphs/roc", json=payload)
            assert invalid.status_code == 422, payload

        original = roc_service.render_graph_export
        captured: list[object] = []

        def capture(figure, export_params, *, filename_stem):
            captured.append(figure)
            return original(figure, export_params, filename_stem=filename_stem)

        monkeypatch.setattr(roc_service, "render_graph_export", capture)
        exported = client.post(
            f"/api/tables/{table_id}/graphs/roc/export",
            json={
                "graph": {"style": {"title": "ROC export"}},
                "export": {"format": "svg", "width_inches": 6, "height_inches": 4, "dpi": 150},
            },
        )
        assert exported.status_code == 200, exported.text
        assert exported.headers["content-type"] == "image/svg+xml"
        assert exported.headers["content-disposition"] == ('attachment; filename="Markers-roc.svg"')
        assert b"ROC export" in exported.content
        displayed = client.post(
            f"/api/tables/{table_id}/graphs/roc", json={"style": {"title": "ROC export"}}
        )
        from app.graphs.models import FigurePayload

        assert captured == [FigurePayload.model_validate(displayed.json()["figure"])]

        grouped = _create_table(
            client,
            project_id,
            rows=[["1", "2", "2", "3"], ["2", "2", "4", "5"], ["3", "4", "6", None]],
            name="Grouped markers",
            kind="grouped",
            columns=[
                {"title": "R1", "role": "value", "group": "Control"},
                {"title": "R2", "role": "value", "group": "Control"},
                {"title": "R1", "role": "value", "group": "Disease"},
                {"title": "R2", "role": "value", "group": "Disease"},
            ],
        )
        grouped_graph = client.post(f"/api/tables/{grouped['id']}/graphs/roc")
        assert grouped_graph.status_code == 200, grouped_graph.text
        assert grouped_graph.json()["auc"] == pytest.approx(0.8166666667, rel=1e-6)

        xy = client.post(
            f"/api/projects/{project_id}/tables",
            json={"name": "XY", "kind": "xy"},
        ).json()
        wrong_kind = client.post(f"/api/tables/{xy['id']}/graphs/roc")
        assert wrong_kind.status_code == 422
        assert "Column and Grouped tables" in wrong_kind.json()["detail"]
        assert client.post("/api/tables/9999/graphs/roc").status_code == 404
        assert client.get(f"/api/tables/{xy['id']}/graphs/roc/settings").status_code == 422
        assert client.post(f"/api/tables/{xy['id']}/graphs/roc/export").status_code == 422

    with app_factory("multi_user") as client:
        client.post("/api/auth/register", json={"username": "alice", "password": "password123"})
        client.post("/api/auth/login", json={"username": "alice", "password": "password123"})
        project_id = _create_project(client)
        table = _create_table(client, project_id, rows=_ROWS)
        assert client.post(f"/api/tables/{table['id']}/graphs/roc").status_code == 200
        client.post("/api/auth/logout")

        client.post("/api/auth/register", json={"username": "bob", "password": "password456"})
        client.post("/api/auth/login", json={"username": "bob", "password": "password456"})
        assert client.post(f"/api/tables/{table['id']}/graphs/roc").status_code == 404
        assert client.get(f"/api/tables/{table['id']}/graphs/roc/settings").status_code == 404
