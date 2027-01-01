from __future__ import annotations

import math

import pytest

from app.graphs.models import FigurePayload
from app.services import bubble_graphs as bubble_service


@pytest.fixture
def app_factory(both_backends_app_factory):
    return both_backends_app_factory


def _create_project(client, name: str = "Bubble graph") -> int:
    response = client.post("/api/projects", json={"name": name})
    assert response.status_code == 201
    return int(response.json()["id"])


def _create_table(client, project_id: int) -> dict:
    created = client.post(
        f"/api/projects/{project_id}/tables",
        json={
            "name": "Bubble data",
            "kind": "multiple_variables",
            "columns": [
                {"title": "X", "role": "value", "group": None},
                {"title": "Y", "role": "value", "group": None},
                {"title": "Size", "role": "value", "group": None},
            ],
        },
    )
    assert created.status_code == 201, created.text
    table = created.json()
    updated = client.patch(
        f"/api/tables/{table['id']}",
        json={"rows": [["1", "2", "3"], ["2", "4", "6"], ["3", "6", "9"]]},
    )
    assert updated.status_code == 200, updated.text
    return updated.json()


def test_bubble_graph_defaults(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(client, project_id)
        response = client.post(f"/api/tables/{table['id']}/graphs/bubble")
        assert response.status_code == 200, response.text
        result = response.json()
        assert result["table_id"] == table["id"]
        assert result["kind"] == "multiple_variables"
        assert result["params"]["x_column"] == 0
        assert result["params"]["y_column"] == 1
        assert result["params"]["size_column"] is None
        assert result["params"]["color_column"] is None
        assert result["params"]["color_column_type"] == "auto"
        assert result["params"]["show_size_legend"] is True
        assert result["params"]["size_legend_position"] == "auto"
        assert result["params"]["x_axis_scale"] == "linear"
        assert result["params"]["y_axis_scale"] == "linear"
        assert result["params"]["x_reference_lines"] == []
        assert result["params"]["y_reference_lines"] == []
        assert result["params"]["x_axis_min"] is None
        assert result["params"]["x_axis_max"] is None
        assert result["params"]["y_axis_min"] is None
        assert result["params"]["y_axis_max"] is None
        assert result["params"]["bubble_min_size"] == 4.0
        assert result["params"]["bubble_max_size"] == 50.0
        assert result["params"]["bubble_opacity"] == 0.7
        assert result["params"]["bubble_outline_color"] == "#ffffff"
        assert result["params"]["bubble_outline_width"] == 0.5
        assert result["params"]["size_range_min"] is None
        assert result["params"]["size_range_max"] is None
        assert result["params"]["color_palette"] == "viridis"
        assert result["params"]["category_order"] == []
        assert result["params"]["category_colors"] == {}
        assert result["params"]["color_min"] is None
        assert result["params"]["color_max"] is None
        assert result["params"]["colorbar_title"] == ""
        assert result["params"]["label_source"] == "none"
        assert result["params"]["label_column"] is None
        assert result["params"]["label_position"] == "above"
        assert result["params"]["label_overlap_mode"] == "show"
        assert result["params"]["trend_line"] == "none"
        assert result["params"]["x_error_column"] is None
        assert result["params"]["x_error_lower_column"] is None
        assert result["params"]["x_error_upper_column"] is None
        assert result["params"]["y_error_column"] is None
        assert result["params"]["y_error_lower_column"] is None
        assert result["params"]["y_error_upper_column"] is None
        assert len(result["figure"]["data"]) == 1
        assert result["figure"]["data"][0]["mode"] == "markers"
        assert result["notes"] == []


def test_bubble_graph_validation_and_scoping(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(client, project_id)
        invalid = client.post(
            f"/api/tables/{table['id']}/graphs/bubble",
            json={"x_column": 0, "y_column": 0},
        )
        assert invalid.status_code == 422
        column = client.post(
            f"/api/projects/{project_id}/tables",
            json={"name": "Columns", "kind": "column"},
        ).json()
        wrong_kind = client.post(f"/api/tables/{column['id']}/graphs/bubble")
        assert wrong_kind.status_code == 422
        assert "Multiple variables" in wrong_kind.json()["detail"]
        assert client.post("/api/tables/9999/graphs/bubble").status_code == 404
        assert client.get(f"/api/tables/{column['id']}/graphs/bubble/settings").status_code == 422
        assert client.post(f"/api/tables/{column['id']}/graphs/bubble/export").status_code == 422

    with app_factory("multi_user") as client:
        client.post("/api/auth/register", json={"username": "alice", "password": "password123"})
        client.post("/api/auth/login", json={"username": "alice", "password": "password123"})
        project_id = _create_project(client)
        table = _create_table(client, project_id)
        assert client.post(f"/api/tables/{table['id']}/graphs/bubble").status_code == 200
        client.post("/api/auth/logout")

        client.post("/api/auth/register", json={"username": "bob", "password": "password456"})
        client.post("/api/auth/login", json={"username": "bob", "password": "password456"})
        assert client.post(f"/api/tables/{table['id']}/graphs/bubble").status_code == 404
        assert client.get(f"/api/tables/{table['id']}/graphs/bubble/settings").status_code == 404


def test_bubble_graph_settings_export_and_roundtrip(app_factory, monkeypatch) -> None:
    original = bubble_service.render_graph_export
    captured = []

    def capture(figure, export_params, *, filename_stem):
        captured.append(figure)
        return original(figure, export_params, filename_stem=filename_stem)

    monkeypatch.setattr(bubble_service, "render_graph_export", capture)

    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(client, project_id)
        table_id = table["id"]

        defaults = client.get(f"/api/tables/{table_id}/graphs/bubble/settings")
        assert defaults.status_code == 200
        assert defaults.json()["saved"] is False

        custom = {
            "x_column": 1,
            "y_column": 0,
            "size_column": 2,
            "color_column": None,
            "color_column_type": "categorical",
            "show_size_legend": False,
            "size_legend_position": "bottom_left",
            "x_axis_scale": "log",
            "y_axis_scale": "linear",
            "x_reference_lines": [2.5],
            "y_reference_lines": [0],
            "x_axis_min": 0.5,
            "x_axis_max": 20,
            "y_axis_min": -1,
            "y_axis_max": 10,
            "bubble_min_size": 10.0,
            "bubble_max_size": 40.0,
            "bubble_opacity": 0.4,
            "bubble_outline_color": "#223344",
            "bubble_outline_width": 1.5,
            "size_range_min": 0.0,
            "size_range_max": 12.0,
            "color_palette": "cividis",
            "category_order": ["blue", "red"],
            "category_colors": {"blue": "#112233"},
            "color_min": 0.0,
            "color_max": 100.0,
            "color_midpoint": None,
            "colorbar_title": "Signal",
            "label_source": "row",
            "label_column": None,
            "label_position": "left",
            "label_overlap_mode": "stagger",
            "trend_line": "linear",
            "trend_line_confidence_level": 0.99,
            "trend_line_standardized_residual_threshold": 2.0,
            "trend_line_refit_omitting_flagged": False,
            "trend_line_refit_max_rounds": 5,
            "trend_line_weighted_by_size": False,
            "x_error_column": None,
            "x_error_lower_column": None,
            "x_error_upper_column": None,
            "y_error_column": None,
            "y_error_lower_column": None,
            "y_error_upper_column": None,
            "style": {
                "color": "#aa3300",
                "background_color": "#fafafa",
                "font_family": "Georgia, serif",
                "font_size": 16,
                "title": "Saved bubble",
                "x_axis_title": "X axis",
                "y_axis_title": "Y axis",
                "point_shape": "diamond",
                "point_size": 11,
            },
        }
        saved = client.put(f"/api/tables/{table_id}/graphs/bubble/settings", json=custom)
        assert saved.status_code == 200
        assert saved.json() == {"table_id": table_id, "params": custom, "saved": True}
        assert client.get(f"/api/tables/{table_id}/graphs/bubble/settings").json() == saved.json()

        displayed = client.post(f"/api/tables/{table_id}/graphs/bubble", json=custom)
        assert displayed.status_code == 200
        export = client.post(
            f"/api/tables/{table_id}/graphs/bubble/export",
            json={
                "graph": custom,
                "export": {"format": "svg", "width_inches": 6, "height_inches": 4, "dpi": 150},
            },
        )
        assert export.status_code == 200
        assert export.headers["content-type"] == "image/svg+xml"
        assert export.headers["content-disposition"] == (
            'attachment; filename="Bubble-data-bubble.svg"'
        )
        assert b"Saved bubble" in export.content
        assert captured == [FigurePayload.model_validate(displayed.json()["figure"])]

        cleared = client.delete(f"/api/tables/{table_id}/graphs/bubble/settings")
        assert cleared.status_code == 200
        assert cleared.json()["saved"] is False


def test_bubble_graph_trend_line_statistics_api(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(client, project_id)
        table_id = table["id"]
        response = client.post(
            f"/api/tables/{table_id}/graphs/bubble",
            json={"trend_line": "linear", "trend_line_confidence_level": 0.99},
        )
        assert response.status_code == 200, response.text
        result = response.json()
        assert len(result["trend_line_results"]) == 1
        trend = result["trend_line_results"][0]
        assert trend["label"] == "all"
        assert isinstance(trend["slope"], (int, float))
        assert isinstance(trend["intercept"], (int, float))
        assert isinstance(trend["point_count"], int)
        assert trend["point_count"] == 3
        assert trend["p_value"] is not None
        assert trend["slope_stderr"] is not None
        assert trend["intercept_stderr"] is not None
        assert trend["slope_ci_lower"] is not None
        assert trend["slope_ci_upper"] is not None
        assert trend["intercept_ci_lower"] is not None
        assert trend["intercept_ci_upper"] is not None
        assert trend["confidence_level"] == 0.99
        assert all(
            isinstance(trend[key], (int, float)) and math.isfinite(trend[key])
            for key in (
                "slope_ci_lower",
                "slope_ci_upper",
                "intercept_ci_lower",
                "intercept_ci_upper",
            )
        )
        assert trend["slope_ci_lower"] <= trend["slope_ci_upper"]
        assert trend["intercept_ci_lower"] <= trend["intercept_ci_upper"]


def test_bubble_graph_trend_influence_plot_null_when_off(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(client, project_id)
        response = client.post(f"/api/tables/{table['id']}/graphs/bubble")
        assert response.status_code == 200, response.text
        assert response.json()["influence_plot"] is None


def test_bubble_graph_trend_influence_plot_present_when_on(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(client, project_id)
        table_id = table["id"]
        client.patch(
            f"/api/tables/{table_id}",
            json={
                "rows": [
                    ["1", "2.1", "3"],
                    ["2", "3.9", "6"],
                    ["3", "6.2", "9"],
                    ["4", "7.8", "12"],
                    ["5", "10.1", "15"],
                    ["6", "12.3", "18"],
                ]
            },
        )
        response = client.post(
            f"/api/tables/{table_id}/graphs/bubble",
            json={"trend_line": "linear"},
        )
        assert response.status_code == 200, response.text
        result = response.json()
        assert result["influence_plot"] is not None
        plot = result["influence_plot"]
        assert isinstance(plot["data"], list)
        assert len(plot["data"]) == 4
        assert all(trace["mode"] == "markers" for trace in plot["data"])
        assert all(
            len(trace["x"]) == 6
            for trace in plot["data"]
            if trace.get("name") != "Flagged"
        )
