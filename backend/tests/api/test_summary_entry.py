from __future__ import annotations

import pytest


@pytest.fixture
def app_factory(both_backends_app_factory):
    return both_backends_app_factory


def _create_project(client, name: str = "Experiment") -> int:
    response = client.post("/api/projects", json={"name": name})
    assert response.status_code == 201
    return int(response.json()["id"])


def test_summary_entry_descriptive_and_graph(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        created = client.post(
            f"/api/projects/{project_id}/tables",
            json={
                "name": "Summary",
                "kind": "column",
                "entry_mode": "summary",
                "summary_sd_kind": "sd",
                "row_count": 3,
                "columns": [{"title": "Control", "role": "value", "group": None}],
            },
        )
        assert created.status_code == 201
        table = created.json()
        updated = client.patch(
            f"/api/tables/{table['id']}",
            json={"rows": [["10"], ["2"], ["5"]]},
        )
        assert updated.status_code == 200

        descriptive = client.post(
            f"/api/tables/{table['id']}/analyses/descriptive",
            json={"confidence_level": 0.95, "frequency_bins": 4, "alpha": 0.05},
        )
        assert descriptive.status_code == 200
        result = descriptive.json()
        assert result["columns"][0]["n"] == 5
        assert result["columns"][0]["mean"] == 10.0
        assert result["columns"][0]["sd"] == 2.0

        graph = client.post(
            f"/api/tables/{table['id']}/graphs/column",
            json={
                "graph_type": "bar",
                "bar_statistic": "mean",
                "error_bar": "sd",
                "confidence_level": 0.95,
                "frequency_bins": 10,
                "show_labels": True,
                "significance_brackets": [],
                "bracket_source": None,
                "style": {
                    "color": "#1f77b4",
                    "point_size": 6,
                    "point_shape": "circle",
                    "line_width": 1,
                    "bar_width": 0.6,
                    "font_family": "Arial",
                    "font_size": 12,
                    "title": "",
                    "x_axis_title": "",
                    "y_axis_title": "",
                },
            },
        )
        assert graph.status_code == 200
        assert graph.json()["columns"][0]["available"] is True


def test_summary_entry_csv_import(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        response = client.post(
            f"/api/projects/{project_id}/tables/import",
            json={
                "name": "Imported summary",
                "kind": "column",
                "entry_mode": "summary",
                "summary_sd_kind": "sem",
                "csv_text": "Control\n10\n2\n5\n",
                "has_header": True,
                "delimiter": "auto",
            },
        )
        assert response.status_code == 201
        table = response.json()
        assert table["entry_mode"] == "summary"
        assert table["summary_sd_kind"] == "sem"
        assert table["rows"] == [["10"], ["2"], ["5"]]


def test_summary_entry_invalid_row_count(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        created = client.post(
            f"/api/projects/{project_id}/tables",
            json={
                "name": "Bad summary",
                "kind": "column",
                "entry_mode": "summary",
                "summary_sd_kind": "sd",
                "row_count": 2,
                "columns": [{"title": "Control", "role": "value", "group": None}],
            },
        )
        assert created.status_code == 422

        valid = client.post(
            f"/api/projects/{project_id}/tables",
            json={
                "name": "Summary",
                "kind": "column",
                "entry_mode": "summary",
                "summary_sd_kind": "sd",
                "row_count": 3,
                "columns": [{"title": "Control", "role": "value", "group": None}],
            },
        )
        assert valid.status_code == 201
        table_id = valid.json()["id"]
        updated = client.patch(
            f"/api/tables/{table_id}",
            json={"rows": [["10"], ["2"]]},
        )
        assert updated.status_code == 422

        imported = client.post(
            f"/api/projects/{project_id}/tables/import",
            json={
                "name": "Bad import",
                "kind": "column",
                "entry_mode": "summary",
                "summary_sd_kind": "sem",
                "csv_text": "Control\n10\n2\n",
                "has_header": True,
                "delimiter": "auto",
            },
        )
        assert imported.status_code == 422
