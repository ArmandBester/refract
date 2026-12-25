from __future__ import annotations

import pytest
from sqlalchemy import func, select

from app.models import AnalysisCache
from app.services.analysis_registry import ANALYSIS_SPECS, AnalysisSpec


@pytest.fixture
def app_factory(both_backends_app_factory):
    return both_backends_app_factory


def _create_project(client, name: str = "Grouped graphs") -> int:
    response = client.post("/api/projects", json={"name": name})
    assert response.status_code == 201
    return int(response.json()["id"])


def _create_table(
    client,
    project_id: int,
    *,
    name: str = "Groups",
    kind: str = "grouped",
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


def test_grouped_graph_defaults_echo_and_pooled_groups(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(
            client,
            project_id,
            name="Treatment",
            columns=[
                {"title": "Control", "role": "value", "group": "Set A"},
                {"title": "Control", "role": "value", "group": "Set A"},
                {"title": "Treated", "role": "value", "group": "Set B"},
                {"title": "Solo", "role": "value", "group": None},
            ],
            rows=[
                ["1", "2", "5", "7"],
                ["3", "4", "6", "8"],
                ["5", None, "abc", None],
            ],
        )
        response = client.post(f"/api/tables/{table['id']}/graphs/grouped")
        assert response.status_code == 200
        result = response.json()
        assert result["table_id"] == table["id"]
        assert result["table_name"] == "Treatment"
        assert result["kind"] == "grouped"
        assert result["params"] == {
            "graph_type": "bar",
            "bar_statistic": "mean",
            "error_bar": "sd",
            "confidence_level": 0.95,
            "show_labels": True,
            "significance_brackets": [],
            "bracket_source": None,
            "style": {
                "color": "#2f6f9f",
                "background_color": "#ffffff",
                "font_family": 'system-ui, -apple-system, "Segoe UI", sans-serif',
                "font_size": 14.0,
                "title": "",
                "x_axis_title": "Groups",
                "y_axis_title": "Value",
                "point_shape": "circle",
                "point_size": 9.0,
            },
        }
        assert result["figure"]["layout"]["xaxis"]["ticktext"] == [
            "Set A",
            "Set B",
            "Solo",
        ]
        groups = result["groups"]
        assert [(g["title"], g["column_indices"], g["n"]) for g in groups] == [
            ("Set A", [0, 1], 5),
            ("Set B", [2], 2),
            ("Solo", [3], 2),
        ]
        assert groups[0]["missing"] == 1
        assert groups[1]["non_numeric"] == 1
        assert groups[1]["notes"] == ["1 non-numeric or non-finite cell(s) were ignored."]
        traces = result["figure"]["data"]
        assert [trace["y"][0] for trace in traces] == [3.0, 5.5, 7.5]
        assert traces[0]["text"] == ["mean = 3, n = 5"]
        assert traces[0]["error_y"]["array"][0] > 0
        assert "NaN" not in response.text


def test_grouped_graph_explicit_params_and_recompute_after_edit(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(
            client,
            project_id,
            columns=[{"title": "Group", "role": "value", "group": None}],
            rows=[["1"], ["2"], ["10"]],
        )
        payload = {
            "graph_type": "bar",
            "bar_statistic": "median",
            "error_bar": "none",
            "confidence_level": 0.9,
            "show_labels": False,
            "style": {
                "color": "#aa3300",
                "background_color": "#fafafa",
                "font_family": "Georgia, serif",
                "font_size": 16,
                "title": "Comparison",
                "x_axis_title": "Condition",
                "y_axis_title": "Score",
                "point_shape": "square",
                "point_size": 12,
            },
        }
        response = client.post(f"/api/tables/{table['id']}/graphs/grouped", json=payload)
        assert response.status_code == 200
        result = response.json()
        assert result["params"]["bar_statistic"] == "median"
        assert result["params"]["confidence_level"] == 0.9
        assert result["params"]["show_labels"] is False
        assert result["params"]["style"]["color"] == "#aa3300"
        trace = result["figure"]["data"][0]
        assert trace["y"] == [2.0]
        assert "error_y" not in trace
        assert "text" not in trace
        assert trace["marker"] == {"color": "#aa3300"}
        assert result["figure"]["layout"]["title"]["text"] == "Comparison"
        assert result["figure"]["layout"]["xaxis"]["title"]["text"] == "Condition"

        edited = client.patch(
            f"/api/tables/{table['id']}/cells",
            json={"updates": [{"row": 2, "col": 0, "value": "20"}]},
        )
        assert edited.status_code == 200
        updated = client.post(f"/api/tables/{table['id']}/graphs/grouped", json=payload).json()
        assert updated["figure"]["data"][0]["y"] == [2.0]
        mean = client.post(
            f"/api/tables/{table['id']}/graphs/grouped",
            json={"graph_type": "bar", "show_labels": True},
        ).json()
        assert mean["figure"]["data"][0]["y"][0] == pytest.approx((1 + 2 + 20) / 3)


def test_grouped_rank_interval_graph_accepts_dunn_and_nemenyi(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(
            client,
            project_id,
            columns=[
                {"title": "A", "role": "value", "group": None},
                {"title": "B", "role": "value", "group": None},
                {"title": "C", "role": "value", "group": None},
            ],
            rows=[
                ["1", "5", "9"],
                ["2", "6", "10"],
                ["3", "7", "11"],
                ["4", "8", "12"],
            ],
        )
        for analysis, expected_label in (
            ("dunn-posthoc", "Pointwise 90% CI"),
            ("nemenyi", "Simultaneous 90% CI"),
        ):
            source = {
                "analysis": analysis,
                "params": {"alpha": 0.05, "confidence_level": 0.9},
                "only_significant": False,
            }
            response = client.post(
                f"/api/tables/{table['id']}/graphs/grouped",
                json={"graph_type": "rank-interval", "bracket_source": source},
            )
            assert response.status_code == 200, analysis
            result = response.json()
            assert result["params"]["bracket_source"]["analysis"] == analysis
            assert result["figure"]["data"][0]["customdata"][0][3] == expected_label
            assert result["figure"]["layout"]["xaxis"]["title"]["text"] == "Mean rank difference"
            assert result["brackets"] == []

        invalid = client.post(
            f"/api/tables/{table['id']}/graphs/grouped",
            json={
                "graph_type": "rank-interval",
                "bracket_source": {"analysis": "tukey-hsd"},
            },
        )
        assert invalid.status_code == 422
        assert "Dunn or Nemenyi" in invalid.json()["detail"]


def test_grouped_graph_rejects_invalid_params_and_non_grouped_tables(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(
            client,
            project_id,
            columns=[{"title": "Group", "role": "value", "group": None}],
            rows=[["1"], ["2"]],
        )
        for payload in (
            {"graph_type": "line"},
            {"bar_statistic": "median", "error_bar": "sd"},
            {"confidence_level": 1.5},
            {"style": {"color": "red"}},
            {"style": {"font_size": 1}},
            {"style": {"point_size": 100}},
        ):
            response = client.post(f"/api/tables/{table['id']}/graphs/grouped", json=payload)
            assert response.status_code == 422, payload

        column = _create_table(
            client,
            project_id,
            name="Column",
            kind="column",
            columns=[{"title": "A", "role": "value", "group": None}],
            rows=[["1"]],
        )
        response = client.post(f"/api/tables/{column['id']}/graphs/grouped")
        assert response.status_code == 422
        assert "Grouped tables" in response.json()["detail"]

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
        assert client.post(f"/api/tables/{xy['id']}/graphs/grouped").status_code == 422
        assert client.post("/api/tables/999/graphs/grouped").status_code == 404


def test_grouped_graph_is_owner_scoped(app_factory) -> None:
    with app_factory("multi_user") as client:
        client.post("/api/auth/register", json={"username": "alice", "password": "password123"})
        client.post("/api/auth/login", json={"username": "alice", "password": "password123"})
        project_id = _create_project(client, "Alice")
        table = _create_table(
            client,
            project_id,
            columns=[{"title": "Group", "role": "value", "group": None}],
            rows=[["1"], ["2"]],
        )
        assert client.post(f"/api/tables/{table['id']}/graphs/grouped").status_code == 200
        client.post("/api/auth/logout")

        client.post("/api/auth/register", json={"username": "bob", "password": "password456"})
        client.post("/api/auth/login", json={"username": "bob", "password": "password456"})
        assert client.post(f"/api/tables/{table['id']}/graphs/grouped").status_code == 404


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


def test_grouped_graph_runs_one_worker_descriptive_call_per_group_and_uses_cache(
    app_factory, monkeypatch
) -> None:
    parent_calls = _disable_analysis_run(monkeypatch, "descriptive")
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(
            client,
            project_id,
            columns=[
                {"title": "Control", "role": "value", "group": "Set A"},
                {"title": "Control 2", "role": "value", "group": "Set A"},
                {"title": "Treated", "role": "value", "group": "Set B"},
                {"title": "Solo", "role": "value", "group": None},
            ],
            rows=[
                ["1", "2", "5", "7"],
                ["3", "4", "6", "8"],
                ["5", None, "9", None],
            ],
        )
        first = client.post(f"/api/tables/{table['id']}/graphs/grouped")
        assert first.status_code == 200, first.text
        second = client.post(f"/api/tables/{table['id']}/graphs/grouped")
        assert second.status_code == 200
        assert second.json() == first.json()
        assert [trace["y"][0] for trace in first.json()["figure"]["data"]] == [3.0, 20.0 / 3.0, 7.5]
        assert parent_calls == []
        with client.app.state.session_factory() as db:
            count = db.scalar(select(func.count()).select_from(AnalysisCache))
        assert count == 3


def test_grouped_bracket_source_runs_posthoc_in_worker_and_uses_cache(
    app_factory, monkeypatch
) -> None:
    parent_calls = _disable_analysis_run(monkeypatch, "descriptive", "nemenyi")
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(
            client,
            project_id,
            columns=[
                {"title": "A", "role": "value", "group": None},
                {"title": "B", "role": "value", "group": None},
                {"title": "C", "role": "value", "group": None},
            ],
            rows=[["1", "5", "9"], ["2", "6", "10"], ["3", "7", "11"], ["4", "8", "12"]],
        )
        payload = {
            "graph_type": "rank-interval",
            "bracket_source": {
                "analysis": "nemenyi",
                "params": {"alpha": 0.05, "confidence_level": 0.9},
                "only_significant": False,
            },
        }
        first = client.post(f"/api/tables/{table['id']}/graphs/grouped", json=payload)
        assert first.status_code == 200, first.text
        second = client.post(f"/api/tables/{table['id']}/graphs/grouped", json=payload)
        assert second.status_code == 200
        assert second.json() == first.json()
        assert first.json()["figure"]["data"][0]["customdata"][0][3] == "Simultaneous 90% CI"
        assert parent_calls == []
        with client.app.state.session_factory() as db:
            count = db.scalar(select(func.count()).select_from(AnalysisCache))
        assert count == 4
