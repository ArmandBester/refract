from __future__ import annotations

import pytest
from sqlalchemy import func, select

from app.models import AnalysisCache
from app.services.analysis_registry import ANALYSIS_SPECS, AnalysisSpec


@pytest.fixture
def app_factory(both_backends_app_factory):
    return both_backends_app_factory


def _create_project(client, name: str = "Graphs") -> int:
    response = client.post("/api/projects", json={"name": name})
    assert response.status_code == 201
    return int(response.json()["id"])


def _create_table(
    client,
    project_id: int,
    *,
    name: str = "Data",
    kind: str = "column",
    rows: list[list[str | None]],
    columns: list[dict[str, object]] | None = None,
) -> dict:
    payload: dict[str, object] = {
        "name": name,
        "kind": kind,
        "columns": (
            columns
            if columns is not None
            else [{"title": "Column 1", "role": "value", "group": None}]
        ),
    }
    created = client.post(f"/api/projects/{project_id}/tables", json=payload)
    assert created.status_code == 201
    table = created.json()
    updated = client.patch(f"/api/tables/{table['id']}", json={"rows": rows})
    assert updated.status_code == 200
    return updated.json()


def test_column_graph_endpoint_returns_figure_and_echoes_params(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(
            client,
            project_id,
            name="Dose response",
            rows=[["1", "2"], ["2", "3"], ["abc", "4"], ["3", None], ["4", "5"]],
            columns=[
                {"title": "Control", "role": "value", "group": None},
                {"title": "Treated", "role": "value", "group": None},
            ],
        )
        response = client.post(
            f"/api/tables/{table['id']}/graphs/column",
            json={
                "graph_type": "bar",
                "bar_statistic": "mean",
                "error_bar": "ci",
                "confidence_level": 0.9,
                "show_labels": True,
                "style": {
                    "color": "#aa3300",
                    "background_color": "#ffffff",
                    "font_family": "Georgia, serif",
                    "font_size": 16,
                    "title": "Dose response",
                    "x_axis_title": "Group",
                    "y_axis_title": "Response",
                    "point_shape": "diamond",
                    "point_size": 10,
                },
            },
        )
        assert response.status_code == 200
        result = response.json()
        assert result["table_id"] == table["id"]
        assert result["table_name"] == "Dose response"
        assert result["kind"] == "column"
        assert result["params"]["graph_type"] == "bar"
        assert result["params"]["confidence_level"] == 0.9
        assert result["params"]["style"]["color"] == "#aa3300"
        assert result["params"]["style"]["title"] == "Dose response"
        assert result["figure"]["layout"]["title"]["text"] == "Dose response"
        assert result["figure"]["layout"]["xaxis"]["ticktext"] == ["Control", "Treated"]
        assert len(result["figure"]["data"]) == 2
        control = result["columns"][0]
        assert control["title"] == "Control"
        assert control["n"] == 4
        assert control["non_numeric"] == 1
        assert control["available"] is True
        treated = result["columns"][1]
        assert treated["n"] == 4
        assert treated["missing"] == 1
        trace = result["figure"]["data"][0]
        assert trace["type"] == "bar"
        assert trace["y"][0] == 2.5
        assert trace["error_y"]["array"][0] > 0
        assert "mean = 2.5" in trace["text"][0]
        assert "n = 4" in trace["text"][0]


def test_column_graph_defaults_and_explicit_echo(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(client, project_id, rows=[["1"], ["2"], ["3"], ["4"]])

        no_body = client.post(f"/api/tables/{table['id']}/graphs/column")
        assert no_body.status_code == 200
        defaults = no_body.json()["params"]
        assert defaults == {
            "graph_type": "dot",
            "bar_statistic": "mean",
            "error_bar": "sd",
            "confidence_level": 0.95,
            "frequency_bins": 10,
            "show_labels": True,
            "significance_brackets": [],
            "bracket_source": None,
            "style": {
                "color": "#2f6f9f",
                "background_color": "#ffffff",
                "font_family": 'system-ui, -apple-system, "Segoe UI", sans-serif',
                "font_size": 14.0,
                "title": "",
                "x_axis_title": "Columns",
                "y_axis_title": "Value",
                "point_shape": "circle",
                "point_size": 9.0,
            },
        }
        assert no_body.json()["figure"]["data"][0]["type"] == "scatter"

        explicit = client.post(
            f"/api/tables/{table['id']}/graphs/column",
            json={
                "graph_type": "box",
                "bar_statistic": "mean",
                "error_bar": "none",
                "confidence_level": 0.95,
                "frequency_bins": 10,
                "show_labels": False,
                "style": defaults["style"],
            },
        )
        assert explicit.status_code == 200
        assert explicit.json()["params"]["graph_type"] == "box"
        assert explicit.json()["params"]["error_bar"] == "none"
        assert "shapes" in explicit.json()["figure"]["layout"]

        histogram = client.post(
            f"/api/tables/{table['id']}/graphs/column",
            json={"graph_type": "histogram", "frequency_bins": 3},
        )
        assert histogram.status_code == 200
        assert histogram.json()["params"]["frequency_bins"] == 3
        assert histogram.json()["figure"]["data"][0]["type"] == "bar"
        assert len(histogram.json()["figure"]["data"][0]["y"]) == 3

        qq = client.post(
            f"/api/tables/{table['id']}/graphs/column",
            json={"graph_type": "qq"},
        )
        assert qq.status_code == 200
        assert qq.json()["params"]["graph_type"] == "qq"
        assert len(qq.json()["figure"]["data"]) == 2


def test_column_graph_rejects_invalid_params_and_non_column_tables(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(client, project_id, rows=[["1"], ["2"], ["3"]])

        for payload in (
            {"graph_type": "pie"},
            {"bar_statistic": "median", "error_bar": "sd"},
            {"confidence_level": 1.5},
            {"frequency_bins": 0},
            {"frequency_bins": 201},
            {"style": {"color": "red"}},
            {"style": {"font_size": 0}},
            {"style": {"point_size": 100}},
        ):
            response = client.post(f"/api/tables/{table['id']}/graphs/column", json=payload)
            assert response.status_code == 422, payload

        xy = client.post(
            f"/api/projects/{project_id}/tables", json={"name": "XY", "kind": "xy"}
        ).json()
        response = client.post(f"/api/tables/{xy['id']}/graphs/column")
        assert response.status_code == 422
        assert "Column tables" in response.json()["detail"]

        grouped = client.post(
            f"/api/projects/{project_id}/tables",
            json={"name": "Grouped", "kind": "grouped"},
        ).json()
        response = client.post(f"/api/tables/{grouped['id']}/graphs/column")
        assert response.status_code == 422


def test_column_graph_builds_brackets_from_posthoc_source(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(
            client,
            project_id,
            rows=[
                ["1", "5", "9"],
                ["2", "6", "10"],
                ["3", "7", "11"],
                ["4", "8", "12"],
            ],
            columns=[
                {"title": "A", "role": "value", "group": None},
                {"title": "B", "role": "value", "group": None},
                {"title": "C", "role": "value", "group": None},
            ],
        )
        source = {
            "analysis": "tukey-hsd",
            "params": {"alpha": 0.05, "confidence_level": 0.95},
            "only_significant": True,
        }
        response = client.post(
            f"/api/tables/{table['id']}/graphs/column",
            json={
                "graph_type": "bar",
                "significance_brackets": [],
                "bracket_source": source,
            },
        )
        assert response.status_code == 200
        result = response.json()
        assert result["params"]["bracket_source"] == source
        assert result["params"]["significance_brackets"] == []
        assert len(result["brackets"]) >= 1
        assert [a["text"] for a in result["figure"]["layout"]["annotations"]] == [
            bracket["label"] for bracket in result["brackets"]
        ]

        effect = client.post(
            f"/api/tables/{table['id']}/graphs/column",
            json={"graph_type": "effect-size", "bracket_source": source},
        )
        assert effect.status_code == 200
        effect_result = effect.json()
        assert effect_result["figure"]["data"][0]["error_x"]["array"]
        assert effect_result["figure"]["layout"]["xaxis"]["title"]["text"] == "Hedges' g"
        assert effect_result["figure"]["layout"]["yaxis"]["title"]["text"] == "Comparison"
        assert effect_result["brackets"] == []

        rank_source = {
            "analysis": "dunn-posthoc",
            "params": {"alpha": 0.05, "confidence_level": 0.9, "adjustment": "holm"},
            "only_significant": False,
        }
        rank = client.post(
            f"/api/tables/{table['id']}/graphs/column",
            json={"graph_type": "rank-interval", "bracket_source": rank_source},
        )
        assert rank.status_code == 200
        rank_result = rank.json()
        assert rank_result["params"]["bracket_source"] == rank_source
        assert rank_result["figure"]["data"][0]["customdata"][0][3] == "Pointwise 90% CI"
        assert rank_result["figure"]["layout"]["xaxis"]["title"]["text"] == "Mean rank difference"
        assert rank_result["brackets"] == []

        invalid_rank = client.post(
            f"/api/tables/{table['id']}/graphs/column",
            json={"graph_type": "rank-interval", "bracket_source": source},
        )
        assert invalid_rank.status_code == 422
        assert "Dunn or Nemenyi" in invalid_rank.json()["detail"]

        both = client.post(
            f"/api/tables/{table['id']}/graphs/column",
            json={
                "bracket_source": source,
                "significance_brackets": [{"group_a_index": 0, "group_b_index": 1, "label": "*"}],
            },
        )
        assert both.status_code == 422

        invalid = client.post(
            f"/api/tables/{table['id']}/graphs/column",
            json={"bracket_source": {"analysis": "nemenyi"}},
        )
        assert invalid.status_code == 422


def test_column_graph_recomputes_after_edits_and_is_owner_scoped(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(client, project_id, rows=[["1"], ["2"], ["3"]])
        first = client.post(
            f"/api/tables/{table['id']}/graphs/column", json={"graph_type": "bar"}
        ).json()
        assert first["figure"]["data"][0]["y"][0] == 2.0

        edited = client.patch(
            f"/api/tables/{table['id']}/cells",
            json={"updates": [{"row": 0, "col": 0, "value": "10"}]},
        )
        assert edited.status_code == 200
        second = client.post(
            f"/api/tables/{table['id']}/graphs/column", json={"graph_type": "bar"}
        ).json()
        assert second["figure"]["data"][0]["y"][0] == 5.0

    with app_factory("multi_user") as client:
        client.post("/api/auth/register", json={"username": "alice", "password": "password123"})
        client.post("/api/auth/login", json={"username": "alice", "password": "password123"})
        project_id = _create_project(client, "Alice")
        table = _create_table(client, project_id, rows=[["1"], ["2"], ["3"]])
        assert client.post(f"/api/tables/{table['id']}/graphs/column").status_code == 200
        client.post("/api/auth/logout")

        client.post("/api/auth/register", json={"username": "bob", "password": "password456"})
        client.post("/api/auth/login", json={"username": "bob", "password": "password456"})
        assert client.post(f"/api/tables/{table['id']}/graphs/column").status_code == 404
        assert client.post("/api/tables/999/graphs/column").status_code == 404


def _disable_analysis_run(monkeypatch, *keys: str) -> list[str]:
    parent_calls: list[str] = []

    def fail_in_parent(table, params):
        parent_calls.append("called")
        raise AssertionError("analysis ran in the parent process")

    for key in keys:
        original = ANALYSIS_SPECS[key]
        monkeypatch.setitem(
            ANALYSIS_SPECS,
            key,
            AnalysisSpec(original.key, original.label, original.params_model, fail_in_parent),
        )
    return parent_calls


def test_column_graph_runs_descriptive_in_worker_and_uses_cache(app_factory, monkeypatch) -> None:
    parent_calls = _disable_analysis_run(monkeypatch, "descriptive")
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(client, project_id, rows=[["1"], ["2"], ["4"]])
        first = client.post(f"/api/tables/{table['id']}/graphs/column", json={"graph_type": "bar"})
        assert first.status_code == 200, first.text
        second = client.post(f"/api/tables/{table['id']}/graphs/column", json={"graph_type": "bar"})
        assert second.status_code == 200
        assert second.json() == first.json()
        assert parent_calls == []
        with client.app.state.session_factory() as db:
            count = db.scalar(select(func.count()).select_from(AnalysisCache))
        assert count == 1


def test_column_graph_bracket_source_runs_posthoc_in_worker_and_uses_cache(
    app_factory, monkeypatch
) -> None:
    parent_calls = _disable_analysis_run(monkeypatch, "descriptive", "tukey-hsd")
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(
            client,
            project_id,
            rows=[["1", "5"], ["2", "6"], ["3", "7"], ["4", "8"]],
            columns=[
                {"title": "A", "role": "value", "group": None},
                {"title": "B", "role": "value", "group": None},
            ],
        )
        payload = {
            "graph_type": "bar",
            "bracket_source": {
                "analysis": "tukey-hsd",
                "params": {"alpha": 0.05, "confidence_level": 0.95},
                "only_significant": False,
            },
        }
        first = client.post(f"/api/tables/{table['id']}/graphs/column", json=payload)
        assert first.status_code == 200, first.text
        second = client.post(f"/api/tables/{table['id']}/graphs/column", json=payload)
        assert second.status_code == 200
        assert second.json() == first.json()
        assert len(first.json()["brackets"]) == 1
        assert parent_calls == []
        with client.app.state.session_factory() as db:
            count = db.scalar(select(func.count()).select_from(AnalysisCache))
        assert count == 2


def test_column_graph_maps_analysis_timeout_and_memory_failure(app_factory) -> None:
    with app_factory("single_user", analysis_timeout_seconds=0.001) as client:
        project_id = _create_project(client)
        table = _create_table(client, project_id, rows=[["1"], ["2"], ["4"]])
        response = client.post(f"/api/tables/{table['id']}/graphs/column")
        assert response.status_code == 504
        assert "timed out" in response.json()["detail"]

    with app_factory("single_user", analysis_memory_limit_mb=1) as client:
        project_id = _create_project(client)
        table = _create_table(client, project_id, rows=[["1"], ["2"], ["4"]])
        response = client.post(f"/api/tables/{table['id']}/graphs/column")
        assert response.status_code == 503
        assert "memory limit" in response.json()["detail"]
