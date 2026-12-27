from __future__ import annotations

import time

import pytest


@pytest.fixture
def app_factory(both_backends_app_factory):
    return both_backends_app_factory


def _create_project(client, name: str = "Bland-Altman") -> int:
    response = client.post("/api/projects", json={"name": name})
    assert response.status_code == 201
    return int(response.json()["id"])


def _create_table(
    client,
    project_id: int,
    *,
    rows: list[list[str | None]] | None = None,
    kind: str = "xy",
    columns: list[dict[str, object]] | None = None,
    name: str = "Methods",
) -> dict:
    created = client.post(
        f"/api/projects/{project_id}/tables",
        json={
            "name": name,
            "kind": kind,
            "columns": columns
            or [
                {"title": "X", "role": "x", "group": None},
                {"title": "Y", "role": "y", "group": None},
            ],
        },
    )
    assert created.status_code == 201, created.text
    table = created.json()
    updated = client.patch(
        f"/api/tables/{table['id']}",
        json={"rows": rows or _ROWS},
    )
    assert updated.status_code == 200, updated.text
    return updated.json()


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


_ROWS: list[list[str | None]] = [["1", "2"], ["2", "4"], ["3", "5"], ["4", "7"]]


def test_bland_altman_analysis_saved_job_and_validation(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(client, project_id)
        table_id = table["id"]

        response = client.post(f"/api/tables/{table_id}/analyses/bland-altman")
        assert response.status_code == 200, response.text
        result = response.json()
        assert result["table_id"] == table_id
        assert result["kind"] == "xy"
        assert result["params"] == {"confidence_level": 0.95, "alpha": 0.05}
        assert result["available"] is True
        assert result["n_pairs"] == 4
        assert result["x_column_title"] == "X"
        assert result["y_column_title"] == "Y"
        assert result["bias"] == pytest.approx(2.0)
        assert result["bias_df"] == 3
        assert result["proportional_available"] is True
        assert result["proportional_slope"] == pytest.approx(4.0 / 8.5)
        assert result["proportional_df"] == 2
        assert len(result["points"]) == 4
        assert result["points"][0]["mean"] == pytest.approx(1.5)
        assert result["points"][0]["difference"] == pytest.approx(1.0)
        assert result["checks"]
        assert "Bias = 2" in result["summary"]

        custom = client.post(
            f"/api/tables/{table_id}/analyses/bland-altman",
            json={"confidence_level": 0.9, "alpha": 0.01},
        )
        assert custom.status_code == 200, custom.text
        custom_result = custom.json()
        assert custom_result["params"]["confidence_level"] == 0.9
        assert custom_result["params"]["alpha"] == 0.01
        assert custom_result["bias_ci_upper"] < result["bias_ci_upper"]

        for payload in ({"alpha": 0}, {"confidence_level": 1}, {"alpha": 1.0}):
            invalid = client.post(f"/api/tables/{table_id}/analyses/bland-altman", json=payload)
            assert invalid.status_code == 422, payload

        saved = client.post(
            f"/api/tables/{table_id}/saved-analyses",
            json={"analysis_key": "bland-altman", "params": {"confidence_level": 0.95}},
        )
        assert saved.status_code == 201, saved.text
        detail = client.get(f"/api/saved-analyses/{saved.json()['id']}")
        assert detail.status_code == 200
        assert detail.json()["result"]["bias"] == pytest.approx(2.0)

        job = client.post(
            f"/api/tables/{table_id}/analysis-jobs",
            json={"analysis_key": "bland-altman", "params": {}},
        )
        assert job.status_code == 202, job.text
        done = _wait_job(client, job.json()["id"])
        assert done["status"] == "completed"
        job_result = client.get(f"/api/analysis-jobs/{job.json()['id']}/result").json()
        assert job_result["available"] is True
        assert job_result["bias"] == pytest.approx(2.0)

        column = _create_table(
            client,
            project_id,
            kind="column",
            name="Column data",
            columns=[{"title": "A", "role": "value", "group": None}],
            rows=[["1"], ["2"]],
        )
        wrong_kind = client.post(f"/api/tables/{column['id']}/analyses/bland-altman")
        assert wrong_kind.status_code == 422
        assert "XY tables" in wrong_kind.json()["detail"]

        two_y = _create_table(
            client,
            project_id,
            name="Two Y",
            columns=[
                {"title": "X", "role": "x", "group": None},
                {"title": "Y1", "role": "y", "group": None},
                {"title": "Y2", "role": "y", "group": None},
            ],
            rows=[["1", "2", "3"], ["2", "4", "5"]],
        )
        wrong_y = client.post(f"/api/tables/{two_y['id']}/analyses/bland-altman")
        assert wrong_y.status_code == 422
        assert "exactly one Y column" in wrong_y.json()["detail"]

    with app_factory("multi_user") as client:
        client.post("/api/auth/register", json={"username": "alice", "password": "password123"})
        client.post("/api/auth/login", json={"username": "alice", "password": "password123"})
        project_id = _create_project(client)
        table = _create_table(client, project_id)
        assert client.post(f"/api/tables/{table['id']}/analyses/bland-altman").status_code == 200
        client.post("/api/auth/logout")

        client.post("/api/auth/register", json={"username": "bob", "password": "password456"})
        client.post("/api/auth/login", json={"username": "bob", "password": "password456"})
        assert client.post(f"/api/tables/{table['id']}/analyses/bland-altman").status_code == 404
        assert client.post("/api/tables/9999/analyses/bland-altman").status_code == 404


def _graph_payload() -> dict:
    return {
        "analysis": {"confidence_level": 0.9, "alpha": 0.01},
        "show_bias_line": True,
        "show_loa_lines": True,
        "show_zero_line": False,
        "show_annotations": True,
        "show_proportional_bias_annotation": True,
        "style": {
            "color": "#aa3300",
            "background_color": "#fafafa",
            "font_family": "Georgia, serif",
            "font_size": 16,
            "title": "Saved Bland-Altman",
            "x_axis_title": "Mean",
            "y_axis_title": "Y - X",
            "point_shape": "diamond",
            "point_size": 11,
            "line_width": 3,
        },
    }


def test_bland_altman_graph_endpoint_settings_export_and_scoping(app_factory, monkeypatch) -> None:
    from app.services import bland_altman_graphs as graph_service

    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(client, project_id)
        table_id = table["id"]

        response = client.post(f"/api/tables/{table_id}/graphs/bland-altman")
        assert response.status_code == 200, response.text
        result = response.json()
        assert result["bias"] == pytest.approx(2.0)
        assert result["params"]["show_bias_line"] is True
        assert result["params"]["show_loa_lines"] is True
        assert result["params"]["show_zero_line"] is True
        assert result["params"]["show_annotations"] is True
        assert result["params"]["show_proportional_bias_annotation"] is False
        assert result["params"]["analysis"]["confidence_level"] == 0.95
        assert result["params"]["style"]["line_width"] == 2.0
        assert len(result["figure"]["data"]) == 1
        assert len(result["figure"]["layout"]["shapes"]) == 4

        custom = _graph_payload()
        computed = client.post(f"/api/tables/{table_id}/graphs/bland-altman", json=custom)
        assert computed.status_code == 200, computed.text
        computed_result = computed.json()
        assert computed_result["params"] == custom
        assert len(computed_result["figure"]["layout"]["shapes"]) == 3
        assert computed_result["figure"]["layout"]["title"]["text"] == "Saved Bland-Altman"
        assert (
            "Proportional bias: slope = 0.4706, p = "
            in (computed_result["figure"]["layout"]["annotations"][0]["text"])
        )

        initial = client.get(f"/api/tables/{table_id}/graphs/bland-altman/settings")
        assert initial.status_code == 200
        assert initial.json() == {
            "table_id": table_id,
            "params": result["params"],
            "saved": False,
        }
        saved = client.put(f"/api/tables/{table_id}/graphs/bland-altman/settings", json=custom)
        assert saved.status_code == 200
        assert saved.json() == {"table_id": table_id, "params": custom, "saved": True}
        xy_settings = client.get(f"/api/tables/{table_id}/graphs/xy/settings")
        assert xy_settings.status_code == 200
        assert xy_settings.json()["saved"] is False
        cleared = client.delete(f"/api/tables/{table_id}/graphs/bland-altman/settings")
        assert cleared.status_code == 200
        assert cleared.json() == {
            "table_id": table_id,
            "params": result["params"],
            "saved": False,
        }

        for payload in (
            {"analysis": {"alpha": 0}},
            {"analysis": {"confidence_level": 1}},
            {"style": {"line_width": 0.1}},
            {"style": {"color": "red"}},
        ):
            invalid = client.post(f"/api/tables/{table_id}/graphs/bland-altman", json=payload)
            assert invalid.status_code == 422, payload

        original = graph_service.render_graph_export
        captured: list[object] = []

        def capture(figure, export_params, *, filename_stem):
            captured.append(figure)
            return original(figure, export_params, filename_stem=filename_stem)

        monkeypatch.setattr(graph_service, "render_graph_export", capture)
        exported = client.post(
            f"/api/tables/{table_id}/graphs/bland-altman/export",
            json={
                "graph": {"style": {"title": "Bland-Altman export"}},
                "export": {"format": "svg", "width_inches": 6, "height_inches": 4, "dpi": 150},
            },
        )
        assert exported.status_code == 200, exported.text
        assert exported.headers["content-type"] == "image/svg+xml"
        assert exported.headers["content-disposition"] == (
            'attachment; filename="Methods-bland-altman.svg"'
        )
        assert b"Bland-Altman export" in exported.content
        displayed = client.post(
            f"/api/tables/{table_id}/graphs/bland-altman",
            json={"style": {"title": "Bland-Altman export"}},
        )
        from app.graphs.models import FigurePayload

        assert captured == [FigurePayload.model_validate(displayed.json()["figure"])]

        column = _create_table(
            client,
            project_id,
            kind="column",
            name="Column data",
            columns=[{"title": "A", "role": "value", "group": None}],
            rows=[["1"], ["2"]],
        )
        wrong_kind = client.post(f"/api/tables/{column['id']}/graphs/bland-altman")
        assert wrong_kind.status_code == 422
        assert "XY tables" in wrong_kind.json()["detail"]
        assert client.post("/api/tables/9999/graphs/bland-altman").status_code == 404
        assert (
            client.get(f"/api/tables/{column['id']}/graphs/bland-altman/settings").status_code
            == 422
        )
        assert (
            client.post(f"/api/tables/{column['id']}/graphs/bland-altman/export").status_code == 422
        )

        two_y = _create_table(
            client,
            project_id,
            name="Two Y",
            columns=[
                {"title": "X", "role": "x", "group": None},
                {"title": "Y1", "role": "y", "group": None},
                {"title": "Y2", "role": "y", "group": None},
            ],
            rows=[["1", "2", "3"], ["2", "4", "5"]],
        )
        wrong_shape = client.post(f"/api/tables/{two_y['id']}/graphs/bland-altman")
        assert wrong_shape.status_code == 422
        assert "exactly one Y column" in wrong_shape.json()["detail"]

    with app_factory("multi_user") as client:
        client.post("/api/auth/register", json={"username": "alice", "password": "password123"})
        client.post("/api/auth/login", json={"username": "alice", "password": "password123"})
        project_id = _create_project(client)
        table = _create_table(client, project_id)
        assert client.post(f"/api/tables/{table['id']}/graphs/bland-altman").status_code == 200
        client.post("/api/auth/logout")

        client.post("/api/auth/register", json={"username": "bob", "password": "password456"})
        client.post("/api/auth/login", json={"username": "bob", "password": "password456"})
        assert client.post(f"/api/tables/{table['id']}/graphs/bland-altman").status_code == 404
        assert (
            client.get(f"/api/tables/{table['id']}/graphs/bland-altman/settings").status_code == 404
        )
