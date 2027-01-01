from __future__ import annotations

import pytest


@pytest.fixture
def app_factory(both_backends_app_factory):
    return both_backends_app_factory


def _create_project(client, name: str = "XY graphs") -> int:
    response = client.post("/api/projects", json={"name": name})
    assert response.status_code == 201
    return int(response.json()["id"])


def _create_table(
    client,
    project_id: int,
    *,
    name: str = "Curve",
    kind: str = "xy",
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


def test_xy_graph_defaults_echo_and_preserve_row_order(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(
            client,
            project_id,
            name="Dose response",
            columns=[
                {"title": "Dose", "role": "x", "group": None},
                {"title": "Response", "role": "y", "group": None},
                {"title": "Rep2", "role": "y", "group": None},
            ],
            rows=[
                ["2", "1", "10"],
                ["0", "2", "20"],
                ["1", "abc", "30"],
                ["3", None, "40"],
            ],
        )
        response = client.post(f"/api/tables/{table['id']}/graphs/xy")
        assert response.status_code == 200
        result = response.json()
        assert result["table_id"] == table["id"]
        assert result["table_name"] == "Dose response"
        assert result["kind"] == "xy"
        assert result["params"] == {
            "graph_type": "scatter",
            "confidence_level": 0.95,
            "equation": None,
            "custom_equation": None,
            "initial_values": None,
            "fixed_values": None,
            "bounds": None,
            "shared_parameters": None,
            "interpolation_y": None,
            "weight_by": "none",
            "refit_omitted_indices": [],
            "style": {
                "color": "#2f6f9f",
                "background_color": "#ffffff",
                "font_family": 'system-ui, -apple-system, "Segoe UI", sans-serif',
                "font_size": 14.0,
                "title": "",
                "x_axis_title": "X",
                "y_axis_title": "Y",
                "point_shape": "circle",
                "point_size": 9.0,
                "line_width": 2.0,
                "series_styles": [],
            },
        }
        assert result["x_column_index"] == 0
        assert result["x_column_title"] == "Dose"
        traces = result["figure"]["data"]
        assert [trace["name"] for trace in traces] == ["Response", "Rep2"]
        assert traces[0]["mode"] == "markers"
        assert traces[0]["x"] == [2.0, 0.0]
        assert traces[0]["y"] == [1.0, 2.0]
        assert traces[1]["x"] == [2.0, 0.0, 1.0, 3.0]
        assert traces[1]["y"] == [10.0, 20.0, 30.0, 40.0]
        assert result["figure"]["layout"]["showlegend"] is True
        assert result["figure"]["layout"]["template"] == {}
        assert result["figure"]["layout"]["xaxis"]["title"]["text"] == "X"
        assert result["series"][0]["n"] == 2
        assert result["series"][0]["non_numeric"] == 1
        assert result["series"][0]["missing"] == 1
        assert result["series"][1]["n"] == 4
        assert "NaN" not in response.text

        styled = client.post(
            f"/api/tables/{table['id']}/graphs/xy",
            json={
                "style": {
                    "series_styles": [
                        {"color": "#aa0000", "point_shape": "square"},
                        {"color": "#00aa00", "point_shape": "diamond"},
                    ]
                }
            },
        )
        assert styled.status_code == 200
        styled_result = styled.json()
        assert styled_result["params"]["style"]["series_styles"] == [
            {"color": "#aa0000", "point_shape": "square"},
            {"color": "#00aa00", "point_shape": "diamond"},
        ]
        assert [trace["marker"]["color"] for trace in styled_result["figure"]["data"]] == [
            "#aa0000",
            "#00aa00",
        ]


def test_xy_graph_explicit_line_params_and_recompute_after_edit(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(
            client,
            project_id,
            columns=[
                {"title": "X", "role": "x", "group": None},
                {"title": "Y", "role": "y", "group": None},
            ],
            rows=[["1", "10"], ["2", "20"], ["3", "30"]],
        )
        payload = {
            "graph_type": "line",
            "style": {
                "color": "#aa3300",
                "background_color": "#fafafa",
                "font_family": "Georgia, serif",
                "font_size": 16,
                "title": "Curve",
                "x_axis_title": "Time",
                "y_axis_title": "Signal",
                "point_shape": "diamond",
                "point_size": 10,
                "line_width": 3.5,
            },
        }
        response = client.post(f"/api/tables/{table['id']}/graphs/xy", json=payload)
        assert response.status_code == 200
        result = response.json()
        assert result["params"]["graph_type"] == "line"
        assert result["params"]["style"]["line_width"] == 3.5
        assert result["params"]["style"]["x_axis_title"] == "Time"
        trace = result["figure"]["data"][0]
        assert trace["mode"] == "lines+markers"
        assert trace["line"] == {"color": "#aa3300", "width": 3.5}
        assert trace["marker"]["symbol"] == "diamond"
        assert result["figure"]["layout"]["title"]["text"] == "Curve"
        assert result["figure"]["layout"]["xaxis"]["title"]["text"] == "Time"

        edited = client.patch(
            f"/api/tables/{table['id']}/cells",
            json={"updates": [{"row": 0, "col": 1, "value": "99"}]},
        )
        assert edited.status_code == 200
        updated = client.post(f"/api/tables/{table['id']}/graphs/xy", json=payload).json()
        assert updated["figure"]["data"][0]["y"] == [99.0, 20.0, 30.0]


def test_xy_regression_graph_endpoint(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(
            client,
            project_id,
            columns=[
                {"title": "X", "role": "x", "group": None},
                {"title": "Y", "role": "y", "group": None},
            ],
            rows=[["1", "2"], ["2", "4"], ["3", "5"], ["4", "7"], ["5", "8"]],
        )
        response = client.post(
            f"/api/tables/{table['id']}/graphs/xy",
            json={"graph_type": "regression", "confidence_level": 0.9},
        )
        assert response.status_code == 200
        result = response.json()
        assert result["params"]["graph_type"] == "regression"
        assert result["params"]["confidence_level"] == 0.9
        assert result["series"][0]["available"] is True
        traces = result["figure"]["data"]
        assert traces[1]["name"] == "90% prediction band"
        assert traces[3]["name"] == "90% confidence band"
        assert traces[4]["name"] == "Fitted line"
        assert traces[5]["name"] == "Y"
        assert traces[6]["name"] == "Standardized residuals"
        assert traces[7]["name"] == "Cook's distance"
        assert result["figure"]["layout"]["yaxis2"]["title"]["text"] == "Standardized residual"
        assert result["figure"]["layout"]["yaxis3"]["title"]["text"] == "Cook's distance"
        assert any("Influence diagnostics:" in note for note in result["notes"])
        assert "NaN" not in response.text

        multi_y = _create_table(
            client,
            project_id,
            name="Multi Y",
            columns=[
                {"title": "X", "role": "x", "group": None},
                {"title": "Y1", "role": "y", "group": None},
                {"title": "Y2", "role": "y", "group": None},
            ],
            rows=[["1", "2", "3"], ["2", "4", "5"], ["3", "6", "7"]],
        )
        multi_response = client.post(
            f"/api/tables/{multi_y['id']}/graphs/xy",
            json={"graph_type": "regression"},
        )
        assert multi_response.status_code == 422
        assert "exactly one Y column" in multi_response.json()["detail"]


def test_xy_nonlinear_graph_endpoint(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(
            client,
            project_id,
            columns=[
                {"title": "X", "role": "x", "group": None},
                {"title": "Y", "role": "y", "group": None},
            ],
            rows=[
                ["1", "4.2"],
                ["2", "5.9"],
                ["3", "7.5"],
                ["4", "9.4"],
                ["5", "11.0"],
                ["6", "12.8"],
            ],
        )
        response = client.post(
            f"/api/tables/{table['id']}/graphs/xy",
            json={"graph_type": "nonlinear", "equation": "linear"},
        )
        assert response.status_code == 200
        result = response.json()
        assert result["params"]["graph_type"] == "nonlinear"
        assert result["params"]["equation"] == "linear"
        assert result["series"][0]["available"] is True
        traces = result["figure"]["data"]
        assert len(traces) == 7
        assert traces[1]["name"] == "95% prediction band"
        assert traces[3]["name"] == "95% confidence band"
        assert traces[4]["name"] == "Fitted straight line"
        assert traces[4]["mode"] == "lines"
        assert len(traces[4]["x"]) == 100
        assert traces[5]["name"] == "Y"
        assert traces[5]["mode"] == "markers"
        assert traces[6]["name"] == "Standardized residuals"
        assert result["figure"]["layout"]["yaxis2"]["title"]["text"] == ("Standardized residual")
        assert "NaN" not in response.text

        interpolated = client.post(
            f"/api/tables/{table['id']}/graphs/xy",
            json={
                "graph_type": "nonlinear",
                "equation": "linear",
                "interpolation_y": [7.0],
            },
        )
        assert interpolated.status_code == 200
        interpolated_data = interpolated.json()
        assert interpolated_data["params"]["interpolation_y"] == [7.0]
        interpolated_traces = interpolated_data["figure"]["data"]
        assert [trace.get("name") for trace in interpolated_traces] == [
            None,
            "95% prediction band",
            None,
            "95% confidence band",
            "Fitted straight line",
            "Y",
            "Interpolated Y = 7",
            "Standardized residuals",
        ]
        marker_trace = interpolated_traces[6]
        assert marker_trace["marker"]["symbol"] == "x"
        assert marker_trace["y"] == [7.0]
        assert marker_trace["error_x"]["array"][0] > 0.0

        weighted = client.post(
            f"/api/tables/{table['id']}/graphs/xy",
            json={
                "graph_type": "nonlinear",
                "equation": "linear",
                "weight_by": "inverse_y_squared",
            },
        )
        assert weighted.status_code == 200
        weighted_data = weighted.json()
        assert weighted_data["params"]["weight_by"] == "inverse_y_squared"
        assert weighted_data["series"][0]["available"] is True

        constrained = client.post(
            f"/api/tables/{table['id']}/graphs/xy",
            json={
                "graph_type": "nonlinear",
                "equation": "linear",
                "fixed_values": {"Intercept": 2.5},
                "bounds": {"Slope": {"lower": 1.0, "upper": 2.0}},
                "initial_values": {"Slope": 1.5},
            },
        )
        assert constrained.status_code == 200
        constrained_data = constrained.json()
        assert constrained_data["params"]["fixed_values"] == {"Intercept": 2.5}
        assert constrained_data["params"]["bounds"] == {"Slope": {"lower": 1.0, "upper": 2.0}}
        assert constrained_data["series"][0]["available"] is True
        assert constrained_data["figure"]["data"][4]["name"] == "Fitted straight line"

        missing_equation = client.post(
            f"/api/tables/{table['id']}/graphs/xy",
            json={"graph_type": "nonlinear"},
        )
        assert missing_equation.status_code == 422

        too_few = _create_table(
            client,
            project_id,
            name="Too few",
            columns=[
                {"title": "X", "role": "x", "group": None},
                {"title": "Y", "role": "y", "group": None},
            ],
            rows=[["1", "2"], ["2", "4"]],
        )
        failed = client.post(
            f"/api/tables/{too_few['id']}/graphs/xy",
            json={"graph_type": "nonlinear", "equation": "linear"},
        )
        assert failed.status_code == 200
        assert failed.json()["series"][0]["available"] is False
        assert "At least 3 paired observations" in failed.json()["series"][0]["note"]
        assert failed.json()["figure"]["data"] == []

        multi_y = _create_table(
            client,
            project_id,
            name="Multi Y",
            columns=[
                {"title": "X", "role": "x", "group": None},
                {"title": "Y1", "role": "y", "group": None},
                {"title": "Y2", "role": "y", "group": None},
            ],
            rows=[["1", "2", "3"], ["2", "4", "5"], ["3", "6", "7"]],
        )
        multi_response = client.post(
            f"/api/tables/{multi_y['id']}/graphs/xy",
            json={"graph_type": "nonlinear", "equation": "linear"},
        )
        assert multi_response.status_code == 422
        assert "exactly one Y column" in multi_response.json()["detail"]


def test_xy_nonlinear_custom_graph_endpoint(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(
            client,
            project_id,
            name="Custom curve",
            columns=[
                {"title": "X", "role": "x", "group": None},
                {"title": "Y", "role": "y", "group": None},
            ],
            rows=[
                [str(x), f"{2.0 + 1.5 * x + (0.08 if x % 2 else -0.08):.5f}"] for x in range(1, 8)
            ],
        )
        payload = {
            "graph_type": "nonlinear",
            "equation": "custom",
            "custom_equation": {"expression": "a + b * X", "parameters": ["a", "b"]},
            "initial_values": {"b": 1.0},
            "fixed_values": {"a": 2.0},
        }
        response = client.post(f"/api/tables/{table['id']}/graphs/xy", json=payload)
        assert response.status_code == 200
        result = response.json()
        assert result["params"]["equation"] == "custom"
        assert result["params"]["custom_equation"] == {
            "expression": "a + b * X",
            "parameters": ["a", "b"],
        }
        assert result["params"]["initial_values"] == {"b": 1.0}
        assert result["series"][0]["available"] is True
        traces = result["figure"]["data"]
        assert traces[4]["name"] == "Fitted user-defined equation"
        assert len(traces[4]["x"]) == 100
        assert "NaN" not in response.text

        interpolated = client.post(
            f"/api/tables/{table['id']}/graphs/xy",
            json={**payload, "interpolation_y": [7.0]},
        )
        assert interpolated.status_code == 200
        interpolated_data = interpolated.json()
        assert interpolated_data["params"]["interpolation_y"] == [7.0]
        interpolated_traces = interpolated_data["figure"]["data"]
        assert interpolated_traces[6]["name"] == "Interpolated Y = 7"
        assert interpolated_traces[6]["marker"]["symbol"] == "x"
        assert interpolated_traces[6]["y"] == [7.0]
        assert interpolated_traces[6]["error_x"]["array"][0] > 0.0

        rejected = client.post(
            f"/api/tables/{table['id']}/graphs/xy",
            json={**payload, "initial_values": None},
        )
        assert rejected.status_code == 422
        single_shared = client.post(
            f"/api/tables/{table['id']}/graphs/xy",
            json={
                **payload,
                "initial_values": {"a": 0.0, "b": 1.0},
                "fixed_values": None,
                "shared_parameters": ["b"],
            },
        )
        assert single_shared.status_code == 422
        assert "at least two Y columns" in single_shared.json()["detail"]

        multi_y = _create_table(
            client,
            project_id,
            name="Custom shared curves",
            columns=[
                {"title": "X", "role": "x", "group": None},
                {"title": "Y1", "role": "y", "group": None},
                {"title": "Y2", "role": "y", "group": None},
            ],
            rows=[
                [
                    str(x),
                    f"{2.0 + 1.5 * x + (0.08 if x % 2 else -0.08):.5f}",
                    f"{4.0 + 1.5 * x + (-0.06 if x % 2 else 0.06):.5f}",
                ]
                for x in range(1, 8)
            ],
        )
        shared_response = client.post(
            f"/api/tables/{multi_y['id']}/graphs/xy",
            json={
                "graph_type": "nonlinear",
                "equation": "custom",
                "custom_equation": payload["custom_equation"],
                "initial_values": {"a": 0.0, "b": 1.0},
                "shared_parameters": ["b"],
                "interpolation_y": [7.0],
            },
        )
        assert shared_response.status_code == 200
        shared_data = shared_response.json()
        assert shared_data["params"]["shared_parameters"] == ["b"]
        assert shared_data["params"]["interpolation_y"] == [7.0]
        assert [series["available"] for series in shared_data["series"]] == [True, True]
        shared_trace_names = [trace.get("name") for trace in shared_data["figure"]["data"]]
        assert shared_trace_names[4] == "Fitted Y1: user-defined equation"
        assert "Interpolated Y1: Y = 7" in shared_trace_names
        assert "Interpolated Y2: Y = 7" in shared_trace_names
        assert "NaN" not in shared_response.text


def test_xy_global_nonlinear_graph_endpoint(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(
            client,
            project_id,
            name="Global curves",
            columns=[
                {"title": "X", "role": "x", "group": None},
                {"title": "Y1", "role": "y", "group": None},
                {"title": "Y2", "role": "y", "group": None},
            ],
            rows=[
                ["1", "5.0", "8.0"],
                ["2", "8.0", "11.0"],
                ["3", "11.0", "14.0"],
                ["4", "14.0", "17.0"],
                ["5", "17.0", "20.0"],
                ["6", "20.0", "23.0"],
            ],
        )
        payload = {
            "graph_type": "nonlinear",
            "equation": "linear",
            "shared_parameters": ["Slope"],
            "initial_values": {"Intercept": 1.0, "Slope": 1.0},
        }
        response = client.post(
            f"/api/tables/{table['id']}/graphs/xy",
            json=payload,
        )
        assert response.status_code == 200
        result = response.json()
        assert result["params"]["shared_parameters"] == ["Slope"]
        assert result["params"]["initial_values"] == {"Intercept": 1.0, "Slope": 1.0}
        assert [series["title"] for series in result["series"]] == ["Y1", "Y2"]
        assert [series["available"] for series in result["series"]] == [True, True]
        assert [series["n"] for series in result["series"]] == [6, 6]
        traces = result["figure"]["data"]
        assert [trace.get("name") for trace in traces] == [
            None,
            "95% prediction band: Y1",
            None,
            "95% confidence band: Y1",
            "Fitted Y1: straight line",
            "Y1",
            None,
            "95% prediction band: Y2",
            None,
            "95% confidence band: Y2",
            "Fitted Y2: straight line",
            "Y2",
            "Y1: standardized residuals",
            "Y2: standardized residuals",
        ]
        assert traces[4]["mode"] == "lines"
        assert len(traces[4]["x"]) == 100
        assert traces[5]["x"] == [1.0, 2.0, 3.0, 4.0, 5.0, 6.0]
        assert traces[5]["y"] == [5.0, 8.0, 11.0, 14.0, 17.0, 20.0]
        assert result["figure"]["layout"]["yaxis2"]["title"]["text"] == (
            "Standardized residual: Y1"
        )
        assert result["figure"]["layout"]["yaxis3"]["title"]["text"] == (
            "Standardized residual: Y2"
        )
        assert "NaN" not in response.text

        edited = client.patch(
            f"/api/tables/{table['id']}/cells",
            json={"updates": [{"row": 0, "col": 1, "value": "9.0"}]},
        )
        assert edited.status_code == 200
        recomputed = client.post(
            f"/api/tables/{table['id']}/graphs/xy",
            json=payload,
        )
        assert recomputed.status_code == 200
        new_traces = recomputed.json()["figure"]["data"]
        assert new_traces[5]["y"][0] == 9.0
        assert new_traces[5]["y"] != traces[5]["y"]

        single_y = _create_table(
            client,
            project_id,
            name="Single global Y",
            columns=[
                {"title": "X", "role": "x", "group": None},
                {"title": "Y", "role": "y", "group": None},
            ],
            rows=[["1", "2.0"], ["2", "5.0"], ["3", "8.0"]],
        )
        single_response = client.post(
            f"/api/tables/{single_y['id']}/graphs/xy",
            json={"graph_type": "nonlinear", "equation": "linear", "shared_parameters": ["Slope"]},
        )
        assert single_response.status_code == 422
        assert "at least two Y columns" in single_response.json()["detail"]


def test_xy_graph_rejects_invalid_params_and_non_xy_tables(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(
            client,
            project_id,
            columns=[
                {"title": "X", "role": "x", "group": None},
                {"title": "Y", "role": "y", "group": None},
            ],
            rows=[["1", "2"], ["3", "4"]],
        )
        for payload in (
            {"graph_type": "bar"},
            {"confidence_level": 1.0},
            {"confidence_level": 0.0},
            {"style": {"line_width": 0.1}},
            {"style": {"color": "red"}},
            {"style": {"font_size": 1}},
            {"style": {"point_size": 100}},
            {"style": {"series_styles": [{"color": "red", "point_shape": "circle"}]}},
            {"style": {"series_styles": [{"color": "#aa0000", "point_shape": "star"}]}},
            {"style": {"series_styles": [{"color": "#aa0000", "point_shape": "circle"}] * 51}},
            {
                "graph_type": "nonlinear",
                "equation": "linear",
                "fixed_values": {"Bad": 1.0},
            },
            {
                "graph_type": "nonlinear",
                "equation": "linear",
                "bounds": {"Slope": {"lower": 2.0, "upper": 1.0}},
            },
            {
                "graph_type": "line",
                "fixed_values": {"Slope": 1.0},
            },
            {
                "graph_type": "nonlinear",
                "equation": "linear",
                "shared_parameters": ["Bad"],
            },
            {
                "graph_type": "nonlinear",
                "equation": "linear",
                "shared_parameters": ["Slope", "Slope"],
            },
            {
                "graph_type": "nonlinear",
                "equation": "linear",
                "fixed_values": {"Slope": 1.0},
                "shared_parameters": ["Slope"],
            },
            {
                "graph_type": "line",
                "shared_parameters": ["Slope"],
            },
            {"graph_type": "line", "interpolation_y": [1.0]},
            {"graph_type": "line", "weight_by": "inverse_y"},
            {
                "graph_type": "nonlinear",
                "equation": "linear",
                "weight_by": "bad",
            },
            {
                "graph_type": "nonlinear",
                "equation": "linear",
                "interpolation_y": [1.0] * 21,
            },
            {
                "graph_type": "nonlinear",
                "equation": "linear",
                "interpolation_y": ["a"],
            },
        ):
            response = client.post(f"/api/tables/{table['id']}/graphs/xy", json=payload)
            assert response.status_code == 422, payload

        multi_x = _create_table(
            client,
            project_id,
            name="Multi X",
            columns=[
                {"title": "X1", "role": "x", "group": None},
                {"title": "X2", "role": "x", "group": None},
                {"title": "Y", "role": "y", "group": None},
            ],
            rows=[["1", "2", "3"]],
        )
        response = client.post(f"/api/tables/{multi_x['id']}/graphs/xy")
        assert response.status_code == 422
        assert "exactly one X column" in response.json()["detail"]

        column = _create_table(
            client,
            project_id,
            name="Column",
            kind="column",
            columns=[{"title": "A", "role": "value", "group": None}],
            rows=[["1"]],
        )
        response = client.post(f"/api/tables/{column['id']}/graphs/xy")
        assert response.status_code == 422
        assert "XY tables" in response.json()["detail"]

        grouped = _create_table(
            client,
            project_id,
            name="Grouped",
            kind="grouped",
            columns=[{"title": "A", "role": "value", "group": None}],
            rows=[["1"]],
        )
        assert client.post(f"/api/tables/{grouped['id']}/graphs/xy").status_code == 422
        assert client.post("/api/tables/999/graphs/xy").status_code == 404


def test_xy_graph_is_owner_scoped(app_factory) -> None:
    with app_factory("multi_user") as client:
        client.post("/api/auth/register", json={"username": "alice", "password": "password123"})
        client.post("/api/auth/login", json={"username": "alice", "password": "password123"})
        project_id = _create_project(client, "Alice")
        table = _create_table(
            client,
            project_id,
            columns=[
                {"title": "X", "role": "x", "group": None},
                {"title": "Y", "role": "y", "group": None},
            ],
            rows=[["1", "2"]],
        )
        assert client.post(f"/api/tables/{table['id']}/graphs/xy").status_code == 200
        client.post("/api/auth/logout")

        client.post("/api/auth/register", json={"username": "bob", "password": "password456"})
        client.post("/api/auth/login", json={"username": "bob", "password": "password456"})
        assert client.post(f"/api/tables/{table['id']}/graphs/xy").status_code == 404
