from __future__ import annotations

import pytest
from sqlalchemy import func, select

from app.models import AnalysisCache
from app.services.analysis_registry import ANALYSIS_SPECS, AnalysisSpec


@pytest.fixture
def app_factory(both_backends_app_factory):
    return both_backends_app_factory


def _create_project(client, name: str = "Volcano") -> int:
    response = client.post("/api/projects", json={"name": name})
    assert response.status_code == 201
    return int(response.json()["id"])


def _create_table(
    client,
    project_id: int,
    *,
    name: str = "Volcano data",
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


def _column_table(client, project_id: int, *, name: str = "Volcano data") -> dict:
    rows = [
        ["10.0", "12.0", "8.0"],
        ["10.1", "12.1", "8.1"],
        ["9.9", "11.9", "7.9"],
        ["10.2", "12.2", "8.2"],
        ["9.8", "11.8", "7.8"],
        ["10.0", "12.0", "8.0"],
    ]
    columns = [
        {"title": "Control", "role": "value", "group": None},
        {"title": "High", "role": "value", "group": None},
        {"title": "Low", "role": "value", "group": None},
    ]
    return _create_table(client, project_id, name=name, columns=columns, rows=rows)


def test_volcano_defaults_echo_points_traces_and_grouped_tables(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _column_table(client, project_id)
        response = client.post(f"/api/tables/{table['id']}/graphs/volcano")
        assert response.status_code == 200
        result = response.json()
        assert result["table_id"] == table["id"]
        assert result["table_name"] == "Volcano data"
        assert result["kind"] == "column"
        assert result["params"] == {
            "analysis": {
                "test": "student_t",
                "comparison_mode": "all_pairs",
                "control_group": 0,
                "alternative": "two-sided",
                "confidence_level": 0.95,
                "alpha": 0.05,
                "adjustment": "benjamini_hochberg",
            },
            "effect_metric": "mean_difference",
            "p_value_type": "adjusted",
            "alpha": 0.05,
            "effect_threshold": 0.0,
            "show_labels": True,
            "style": {
                "color": "#b23a48",
                "background_color": "#ffffff",
                "font_family": 'system-ui, -apple-system, "Segoe UI", sans-serif',
                "font_size": 14.0,
                "title": "",
                "x_axis_title": "Effect size",
                "y_axis_title": "-log10(p-value)",
                "point_shape": "circle",
                "point_size": 9.0,
                "down_color": "#2f6f9f",
                "non_significant_color": "#9aa5b1",
            },
        }
        assert len(result["points"]) == 3
        assert {point["direction"] for point in result["points"]} == {"up", "down"}
        trace_names = [trace["name"] for trace in result["figure"]["data"]]
        assert trace_names == ["Up (significant)", "Down (significant)"]
        assert result["figure"]["layout"]["showlegend"] is True
        assert len(result["figure"]["layout"]["shapes"]) == 2
        assert "NaN" not in response.text

        grouped = _create_table(
            client,
            project_id,
            name="Grouped volcano",
            kind="grouped",
            columns=[
                {"title": "C1", "role": "value", "group": "Control"},
                {"title": "C2", "role": "value", "group": "Control"},
                {"title": "T1", "role": "value", "group": "Treated"},
                {"title": "T2", "role": "value", "group": "Treated"},
            ],
            rows=[
                ["1", "2", "10", "11"],
                ["3", "4", "12", "13"],
                ["5", "6", "14", "15"],
            ],
        )
        grouped_result = client.post(
            f"/api/tables/{grouped['id']}/graphs/volcano",
            json={
                "analysis": {"comparison_mode": "vs_control", "control_group": 1},
                "effect_metric": "cohens_d",
                "p_value_type": "raw",
            },
        )
        assert grouped_result.status_code == 200
        grouped_payload = grouped_result.json()
        assert grouped_payload["kind"] == "grouped"
        assert len(grouped_payload["points"]) == 1
        assert grouped_payload["points"][0]["group_a_title"] == "Control"
        assert grouped_payload["points"][0]["group_b_title"] == "Treated"
        assert grouped_payload["points"][0]["direction"] == "down"
        assert grouped_payload["params"]["effect_metric"] == "cohens_d"


def test_volcano_explicit_params_style_and_recompute_after_edit(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _column_table(client, project_id)
        payload = {
            "analysis": {
                "test": "welch_t",
                "comparison_mode": "vs_control",
                "control_group": 0,
                "alternative": "less",
                "confidence_level": 0.9,
                "alpha": 0.01,
                "adjustment": "bonferroni",
            },
            "effect_metric": "cohens_d",
            "p_value_type": "raw",
            "alpha": 0.01,
            "effect_threshold": 1.5,
            "show_labels": False,
            "style": {
                "color": "#aa3300",
                "background_color": "#fafafa",
                "font_family": "Georgia, serif",
                "font_size": 16,
                "title": "Differential comparison",
                "x_axis_title": "Cohen's d",
                "y_axis_title": "-log10(raw p)",
                "point_shape": "square",
                "point_size": 12,
                "down_color": "#0033aa",
                "non_significant_color": "#777777",
            },
        }
        response = client.post(f"/api/tables/{table['id']}/graphs/volcano", json=payload)
        assert response.status_code == 200
        result = response.json()
        assert result["params"]["analysis"]["test"] == "welch_t"
        assert result["params"]["effect_metric"] == "cohens_d"
        assert result["params"]["p_value_type"] == "raw"
        assert result["params"]["alpha"] == 0.01
        assert result["params"]["effect_threshold"] == 1.5
        assert result["params"]["show_labels"] is False
        assert result["figure"]["layout"]["title"]["text"] == "Differential comparison"
        assert result["figure"]["layout"]["paper_bgcolor"] == "#fafafa"
        assert result["figure"]["layout"]["xaxis"]["title"]["text"] == "Cohen&#x27;s d"
        assert len(result["figure"]["layout"]["shapes"]) == 3
        assert all(trace["mode"] == "markers" for trace in result["figure"]["data"])

        first_effects = [point["effect"] for point in result["points"]]
        edited = client.patch(
            f"/api/tables/{table['id']}/cells",
            json={
                "updates": [
                    {"row": 0, "col": 1, "value": "30"},
                    {"row": 1, "col": 1, "value": "31"},
                    {"row": 2, "col": 1, "value": "32"},
                    {"row": 3, "col": 1, "value": "33"},
                    {"row": 4, "col": 1, "value": "34"},
                    {"row": 5, "col": 1, "value": "35"},
                ]
            },
        )
        assert edited.status_code == 200
        updated = client.post(f"/api/tables/{table['id']}/graphs/volcano", json=payload).json()
        second_effects = [point["effect"] for point in updated["points"]]
        assert second_effects != pytest.approx(first_effects)


def test_volcano_validation_wrong_kind_and_missing_table(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _column_table(client, project_id)
        for payload in (
            {"effect_metric": "odds_ratio"},
            {"p_value_type": "unadjusted"},
            {"alpha": 0.0},
            {"alpha": 1.0},
            {"analysis": {"test": "paired_t"}},
            {"analysis": {"comparison_mode": "vs_control", "control_group": 9}},
            {"style": {"color": "red"}},
            {"style": {"down_color": "#12345"}},
            {"style": {"font_size": 1}},
        ):
            response = client.post(f"/api/tables/{table['id']}/graphs/volcano", json=payload)
            assert response.status_code == 422, payload

        xy = _create_table(
            client,
            project_id,
            name="XY",
            kind="xy",
            columns=[
                {"title": "X", "role": "x", "group": None},
                {"title": "Y", "role": "y", "group": None},
            ],
            rows=[["1", "2"], ["2", "4"]],
        )
        wrong_kind = client.post(f"/api/tables/{xy['id']}/graphs/volcano")
        assert wrong_kind.status_code == 422
        assert "Column and Grouped" in wrong_kind.json()["detail"]
        assert client.post("/api/tables/9999/graphs/volcano").status_code == 404


def test_volcano_export_contract(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _column_table(client, project_id)
        response = client.post(
            f"/api/tables/{table['id']}/graphs/volcano/export",
            json={
                "graph": {
                    "analysis": {"comparison_mode": "vs_control"},
                    "style": {"title": "Volcano export"},
                },
                "export": {
                    "format": "svg",
                    "width_inches": 6,
                    "height_inches": 4,
                    "dpi": 150,
                },
            },
        )
        assert response.status_code == 200
        assert response.headers["content-type"] == "image/svg+xml"
        assert response.headers["content-disposition"] == (
            'attachment; filename="Volcano-data-volcano.svg"'
        )
        assert response.content.startswith(b"<svg")
        assert b"Volcano export" in response.content

        xy = _create_table(
            client,
            project_id,
            name="XY",
            kind="xy",
            columns=[
                {"title": "X", "role": "x", "group": None},
                {"title": "Y", "role": "y", "group": None},
            ],
            rows=[["1", "2"], ["2", "4"]],
        )
        assert client.post(f"/api/tables/{xy['id']}/graphs/volcano/export").status_code == 422


def _volcano_params_payload() -> dict:
    return {
        "analysis": {
            "test": "welch_t",
            "comparison_mode": "vs_control",
            "control_group": 0,
            "alternative": "two-sided",
            "confidence_level": 0.9,
            "alpha": 0.01,
            "adjustment": "bonferroni",
        },
        "effect_metric": "cohens_d",
        "p_value_type": "raw",
        "alpha": 0.02,
        "effect_threshold": 0.5,
        "show_labels": False,
        "style": {
            "color": "#aa3300",
            "background_color": "#fafafa",
            "font_family": "Georgia, serif",
            "font_size": 16,
            "title": "Saved volcano",
            "x_axis_title": "Effect",
            "y_axis_title": "-log10(p)",
            "point_shape": "diamond",
            "point_size": 11,
            "down_color": "#0033aa",
            "non_significant_color": "#777777",
        },
    }


def test_volcano_settings_roundtrip_isolation_and_owner_scoping(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _column_table(client, project_id)
        table_id = table["id"]
        defaults = client.post(f"/api/tables/{table_id}/graphs/volcano").json()["params"]
        initial = client.get(f"/api/tables/{table_id}/graphs/volcano/settings")
        assert initial.status_code == 200
        assert initial.json() == {
            "table_id": table_id,
            "params": defaults,
            "saved": False,
        }

        column_params = client.post(f"/api/tables/{table_id}/graphs/column").json()["params"]
        custom_volcano = _volcano_params_payload()
        custom_column = {
            **column_params,
            "graph_type": "bar",
            "style": {**column_params["style"], "color": "#00aa00"},
        }
        saved_column = client.put(
            f"/api/tables/{table_id}/graphs/column/settings", json=custom_column
        )
        assert saved_column.status_code == 200
        saved_volcano = client.put(
            f"/api/tables/{table_id}/graphs/volcano/settings", json=custom_volcano
        )
        assert saved_volcano.status_code == 200
        assert saved_volcano.json() == {
            "table_id": table_id,
            "params": custom_volcano,
            "saved": True,
        }
        assert (
            client.get(f"/api/tables/{table_id}/graphs/volcano/settings").json()
            == saved_volcano.json()
        )
        assert (
            client.get(f"/api/tables/{table_id}/graphs/column/settings").json()["params"]["style"][
                "color"
            ]
            == "#00aa00"
        )

        edited = client.patch(
            f"/api/tables/{table_id}/cells",
            json={"updates": [{"row": 0, "col": 0, "value": "9"}]},
        )
        assert edited.status_code == 200
        assert (
            client.get(f"/api/tables/{table_id}/graphs/volcano/settings").json()
            == saved_volcano.json()
        )

        cleared = client.delete(f"/api/tables/{table_id}/graphs/volcano/settings")
        assert cleared.status_code == 200
        assert cleared.json() == {
            "table_id": table_id,
            "params": defaults,
            "saved": False,
        }
        assert client.get(f"/api/tables/{table_id}/graphs/column/settings").json()["saved"] is True

        for payload in (
            {"effect_metric": "odds_ratio"},
            {"alpha": 0.0},
            {"analysis": {"test": "paired_t"}},
            {"style": {"color": "red"}},
        ):
            response = client.put(f"/api/tables/{table_id}/graphs/volcano/settings", json=payload)
            assert response.status_code == 422, payload

        xy = _create_table(
            client,
            project_id,
            name="XY",
            kind="xy",
            columns=[
                {"title": "X", "role": "x", "group": None},
                {"title": "Y", "role": "y", "group": None},
            ],
            rows=[["1", "2"]],
        )
        assert client.get(f"/api/tables/{xy['id']}/graphs/volcano/settings").status_code == 422
        assert (
            client.put(
                f"/api/tables/{xy['id']}/graphs/volcano/settings",
                json=custom_volcano,
            ).status_code
            == 422
        )
        assert client.get("/api/tables/9999/graphs/volcano/settings").status_code == 404
        assert client.delete("/api/tables/9999/graphs/volcano/settings").status_code == 404

    with app_factory("multi_user") as client:
        client.post("/api/auth/register", json={"username": "alice", "password": "password123"})
        client.post("/api/auth/login", json={"username": "alice", "password": "password123"})
        project_id = _create_project(client, "Alice")
        table = _column_table(client, project_id)
        table_id = table["id"]
        assert (
            client.put(
                f"/api/tables/{table_id}/graphs/volcano/settings",
                json=_volcano_params_payload(),
            ).status_code
            == 200
        )
        assert client.post(f"/api/tables/{table_id}/graphs/volcano").status_code == 200
        client.post("/api/auth/logout")

        client.post("/api/auth/register", json={"username": "bob", "password": "password456"})
        client.post("/api/auth/login", json={"username": "bob", "password": "password456"})
        path = f"/api/tables/{table_id}/graphs/volcano"
        assert client.get(f"{path}/settings").status_code == 404
        assert client.put(f"{path}/settings", json=_volcano_params_payload()).status_code == 404
        assert client.delete(f"{path}/settings").status_code == 404
        assert client.post(path).status_code == 404
        assert client.post(f"{path}/export").status_code == 404


def test_volcano_graph_runs_multiple_t_tests_in_worker_and_uses_cache(
    app_factory, monkeypatch
) -> None:
    original = ANALYSIS_SPECS["multiple-t-tests"]
    parent_calls: list[str] = []

    def fail_in_parent(table, params):
        parent_calls.append("called")
        raise AssertionError("analysis ran in the parent process")

    monkeypatch.setitem(
        ANALYSIS_SPECS,
        "multiple-t-tests",
        AnalysisSpec(original.key, original.label, original.params_model, fail_in_parent),
    )
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _column_table(client, project_id)
        first = client.post(f"/api/tables/{table['id']}/graphs/volcano")
        assert first.status_code == 200, first.text
        second = client.post(f"/api/tables/{table['id']}/graphs/volcano")
        assert second.status_code == 200
        assert second.json() == first.json()
        assert parent_calls == []
        with client.app.state.session_factory() as db:
            count = db.scalar(select(func.count()).select_from(AnalysisCache))
        assert count == 1
