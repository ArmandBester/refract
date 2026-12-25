from __future__ import annotations

from app.services.analysis_registry import ANALYSIS_SPECS, AnalysisSpec


def app_factory(both_backends_app_factory):
    return both_backends_app_factory


XY_ROWS = [
    ["1", "2.1", "5.0"],
    ["2", "3.9", "6.8"],
    ["3", "6.2", "8.9"],
    ["4", "7.8", "10.7"],
    ["5", "10.1", "12.8"],
    ["6", "12.2", "14.9"],
]


def _create_project(client, name: str = "Compare lines") -> int:
    response = client.post("/api/projects", json={"name": name})
    assert response.status_code == 201
    return int(response.json()["id"])


def _create_table(
    client,
    project_id: int,
    *,
    kind: str = "xy",
    columns: list[dict[str, object]] | None = None,
    rows: list[list[str | None]] | None = None,
) -> dict:
    created = client.post(
        f"/api/projects/{project_id}/tables",
        json={
            "name": "Compare data",
            "kind": kind,
            "columns": columns
            or [
                {"title": "X", "role": "x", "group": None},
                {"title": "Y1", "role": "y", "group": None},
                {"title": "Y2", "role": "y", "group": None},
            ],
        },
    )
    assert created.status_code == 201
    table_id = created.json()["id"]
    updated = client.patch(
        f"/api/tables/{table_id}",
        json={"rows": rows or XY_ROWS},
    )
    assert updated.status_code == 200
    return updated.json()


def test_compare_slopes_intercepts_endpoint(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(client, project_id)
        response = client.post(
            f"/api/tables/{table['id']}/analyses/compare-slopes-intercepts",
            json={"alpha": 0.1},
        )
        assert response.status_code == 200, response.text
        data = response.json()
        assert data["params"] == {"alpha": 0.1}
        assert data["x_column_title"] == "X"
        assert [line["title"] for line in data["lines"]] == ["Y1", "Y2"]
        assert all(line["available"] for line in data["lines"])
        assert data["parallel_fit"]["available"] is True
        assert data["slope_test"]["available"] is True
        assert data["slope_test"]["df1"] == 1
        assert data["slope_test"]["df2"] == 8
        assert data["intercept_test"]["available"] is True
        assert data["intercept_test"]["note"] == "This test assumes equal slopes."
        assert len(data["checks"]) == 4
        assert data["summary"]

        default_response = client.post(
            f"/api/tables/{table['id']}/analyses/compare-slopes-intercepts"
        )
        assert default_response.status_code == 200
        assert default_response.json()["params"]["alpha"] == 0.05

        bad_alpha = client.post(
            f"/api/tables/{table['id']}/analyses/compare-slopes-intercepts",
            json={"alpha": 0},
        )
        assert bad_alpha.status_code == 422


def test_compare_slopes_intercepts_rejects_wrong_table_shapes(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        column = _create_table(
            client,
            project_id,
            kind="column",
            columns=[{"title": "A", "role": "value", "group": None}],
            rows=[["1"], ["2"], ["3"]],
        )
        wrong_kind = client.post(f"/api/tables/{column['id']}/analyses/compare-slopes-intercepts")
        assert wrong_kind.status_code == 422

        one_y = _create_table(
            client,
            project_id,
            columns=[
                {"title": "X", "role": "x", "group": None},
                {"title": "Y1", "role": "y", "group": None},
            ],
            rows=[["1", "2"], ["2", "4"], ["3", "6"]],
        )
        wrong_y_count = client.post(f"/api/tables/{one_y['id']}/analyses/compare-slopes-intercepts")
        assert wrong_y_count.status_code == 422


def test_compare_slopes_intercepts_runs_in_worker(app_factory, monkeypatch) -> None:
    original = ANALYSIS_SPECS["compare-slopes-intercepts"]
    parent_calls: list[str] = []

    def fail_in_parent(table, params):
        parent_calls.append("called")
        raise AssertionError("analysis ran in the parent process")

    monkeypatch.setitem(
        ANALYSIS_SPECS,
        "compare-slopes-intercepts",
        AnalysisSpec(original.key, original.label, original.params_model, fail_in_parent),
    )
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(client, project_id)
        response = client.post(f"/api/tables/{table['id']}/analyses/compare-slopes-intercepts")
        assert response.status_code == 200, response.text
        assert response.json()["slope_test"]["available"] is True
        assert parent_calls == []


def test_compare_slopes_intercepts_saved_analysis(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(client, project_id)
        created = client.post(
            f"/api/tables/{table['id']}/saved-analyses",
            json={
                "analysis_key": "compare-slopes-intercepts",
                "params": {"alpha": 0.05},
            },
        )
        assert created.status_code == 201, created.text
        saved = created.json()
        assert saved["analysis_label"] == "Compare slopes and intercepts"
        assert saved["stale"] is False

        detail = client.get(f"/api/saved-analyses/{saved['id']}")
        assert detail.status_code == 200
        body = detail.json()
        assert body["params"]["alpha"] == 0.05
        assert body["result"]["slope_test"]["available"] is True
        assert body["result"]["intercept_test"]["available"] is True
