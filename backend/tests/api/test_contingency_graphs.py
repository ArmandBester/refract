from __future__ import annotations

import pytest

import app.services.contingency_graphs as contingency_service
from app.graphs.models import FigurePayload


@pytest.fixture
def app_factory(both_backends_app_factory):
    return both_backends_app_factory


def _create_project(client, name: str = "Contingency graph") -> int:
    response = client.post("/api/projects", json={"name": name})
    assert response.status_code == 201
    return int(response.json()["id"])


def _create_table(
    client,
    project_id: int,
    *,
    name: str = "Disease counts",
    kind: str = "contingency",
    columns: list[dict[str, object]] | None = None,
    rows: list[list[str | None]] | None = None,
) -> dict:
    table_columns = columns or [
        {"title": "Row", "role": "label", "group": None},
        {"title": "Disease", "role": "value", "group": None},
        {"title": "No disease", "role": "value", "group": None},
    ]
    table_rows = (
        rows
        if rows is not None
        else [
            ["Exposed", "20", "10"],
            ["Unexposed", "8", "22"],
        ]
    )
    created = client.post(
        f"/api/projects/{project_id}/tables",
        json={"name": name, "kind": kind, "columns": table_columns},
    )
    assert created.status_code == 201
    table = created.json()
    updated = client.patch(f"/api/tables/{table['id']}", json={"rows": table_rows})
    assert updated.status_code == 200
    return updated.json()


def _column_table(client, project_id: int) -> dict:
    return _create_table(
        client,
        project_id,
        name="Column data",
        kind="column",
        columns=[
            {"title": "Control", "role": "value", "group": None},
            {"title": "Treated", "role": "value", "group": None},
        ],
        rows=[["1", "2"], ["3", "4"]],
    )


def test_contingency_graph_defaults_echo_counts_and_traces(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(client, project_id)
        response = client.post(f"/api/tables/{table['id']}/graphs/contingency")
        assert response.status_code == 200
        result = response.json()
        assert result["table_id"] == table["id"]
        assert result["table_name"] == "Disease counts"
        assert result["kind"] == "contingency"
        assert result["params"] == {
            "graph_type": "grouped",
            "orientation": "vertical",
            "percent_base": "row",
            "show_labels": True,
            "show_expected_residuals": False,
            "show_chi_square": False,
            "chi_square_yates_correction": False,
            "show_fisher_exact": False,
            "style": {
                "color": "#2f6f9f",
                "background_color": "#ffffff",
                "font_family": 'system-ui, -apple-system, "Segoe UI", sans-serif',
                "font_size": 14.0,
                "title": "",
                "x_axis_title": "Rows",
                "y_axis_title": "Count",
                "point_shape": "circle",
                "point_size": 9.0,
                "series_colors": [],
            },
        }
        assert result["row_labels"] == ["Exposed", "Unexposed"]
        assert result["column_labels"] == ["Disease", "No disease"]
        assert result["counts"] == [[20, 10], [8, 22]]
        assert result["notes"] == []
        traces = result["figure"]["data"]
        assert [trace["name"] for trace in traces] == ["Disease", "No disease"]
        assert [trace["y"] for trace in traces] == [[20, 8], [10, 22]]
        assert [trace["marker"]["color"] for trace in traces] == ["#2f6f9f", "#2f6f9f"]
        assert result["figure"]["layout"]["xaxis"]["ticktext"] == ["Exposed", "Unexposed"]
        assert result["figure"]["layout"]["yaxis"]["title"]["text"] == "Count"
        assert all(trace["orientation"] == "v" for trace in traces)
        assert all(trace["outsidetextfont"] == {"color": "#000000"} for trace in traces)
        assert "NaN" not in response.text

        horizontal = client.post(
            f"/api/tables/{table['id']}/graphs/contingency",
            json={"orientation": "horizontal"},
        )
        assert horizontal.status_code == 200
        horizontal_result = horizontal.json()
        assert horizontal_result["params"]["orientation"] == "horizontal"
        horizontal_traces = horizontal_result["figure"]["data"]
        assert all(trace["orientation"] == "h" for trace in horizontal_traces)
        assert [trace["x"] for trace in horizontal_traces] == [[20, 8], [10, 22]]
        assert [trace["y"] for trace in horizontal_traces] == [[0.0, 1.0], [0.0, 1.0]]
        horizontal_layout = horizontal_result["figure"]["layout"]
        assert horizontal_layout["yaxis"]["ticktext"] == ["Exposed", "Unexposed"]
        assert horizontal_layout["yaxis"]["title"]["text"] == "Rows"
        assert horizontal_layout["xaxis"]["title"]["text"] == "Count"
        assert "range" not in horizontal_layout["xaxis"]


def test_contingency_graph_explicit_params_and_recompute_after_edit(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(client, project_id)
        payload = {
            "graph_type": "stacked",
            "show_labels": False,
            "show_expected_residuals": True,
            "style": {
                "color": "#112233",
                "background_color": "#fafafa",
                "font_family": "Georgia, serif",
                "font_size": 16,
                "title": "Counts by exposure",
                "x_axis_title": "Exposure",
                "y_axis_title": "People",
                "series_colors": ["#aa3300", "#0033aa"],
            },
        }
        response = client.post(f"/api/tables/{table['id']}/graphs/contingency", json=payload)
        assert response.status_code == 200
        result = response.json()
        assert result["params"]["graph_type"] == "stacked"
        assert result["params"]["show_labels"] is False
        assert result["params"]["show_expected_residuals"] is True
        assert result["params"]["style"]["series_colors"] == ["#aa3300", "#0033aa"]
        assert result["figure"]["layout"]["barmode"] == "stack"
        traces = result["figure"]["data"]
        assert [trace["marker"]["color"] for trace in traces] == ["#aa3300", "#0033aa"]
        assert all("text" not in trace for trace in traces)
        assert traces[0]["customdata"] == [
            ["Exposed", "14", "1.60357"],
            ["Unexposed", "14", "-1.60357"],
        ]
        assert "Expected: %{customdata[1]}" in traces[0]["hovertemplate"]
        assert "Pearson residual: %{customdata[2]}" in traces[0]["hovertemplate"]
        assert result["figure"]["layout"]["title"]["text"] == "Counts by exposure"
        assert result["figure"]["layout"]["paper_bgcolor"] == "#fafafa"
        assert result["figure"]["layout"]["xaxis"]["title"]["text"] == "Exposure"
        assert result["figure"]["layout"]["yaxis"]["title"]["text"] == "People"

        edited = client.patch(
            f"/api/tables/{table['id']}/cells",
            json={"updates": [{"row": 0, "col": 1, "value": "30"}]},
        )
        assert edited.status_code == 200
        updated = client.post(f"/api/tables/{table['id']}/graphs/contingency", json=payload).json()
        assert updated["counts"] == [[30, 10], [8, 22]]
        assert updated["figure"]["data"][0]["y"] == [30, 8]
        assert updated["figure"]["data"][0]["customdata"][0][0] == "Exposed"
        assert updated["figure"]["data"][0]["customdata"][0][1] != "14"

        percent = client.post(
            f"/api/tables/{table['id']}/graphs/contingency",
            json={"graph_type": "percent"},
        )
        assert percent.status_code == 200
        percent_result = percent.json()
        assert percent_result["params"]["graph_type"] == "percent"
        assert percent_result["params"]["orientation"] == "vertical"
        assert percent_result["params"]["percent_base"] == "row"
        assert percent_result["figure"]["layout"]["barmode"] == "stack"
        percent_yaxis = percent_result["figure"]["layout"]["yaxis"]
        assert percent_yaxis["title"]["text"] == "Percent of row"
        assert percent_yaxis["range"] == [0, 100]
        assert percent_yaxis["tickvals"] == [0, 20, 40, 60, 80, 100]
        assert percent_yaxis["ticktext"] == ["0%", "20%", "40%", "60%", "80%", "100%"]
        assert all(
            trace["insidetextfont"] == {"color": "#ffffff"}
            for trace in percent_result["figure"]["data"]
        )
        assert percent_result["figure"]["data"][0]["y"] == pytest.approx(
            [30 / 40 * 100, 8 / 30 * 100]
        )
        assert percent_result["figure"]["data"][1]["y"] == pytest.approx(
            [10 / 40 * 100, 22 / 30 * 100]
        )

        column_percent = client.post(
            f"/api/tables/{table['id']}/graphs/contingency",
            json={"graph_type": "percent", "percent_base": "column"},
        )
        assert column_percent.status_code == 200
        column_result = column_percent.json()
        assert column_result["params"]["percent_base"] == "column"
        assert column_result["figure"]["layout"]["barmode"] == "stack"
        assert column_result["figure"]["layout"]["yaxis"]["title"]["text"] == "Percent of column"
        assert column_result["figure"]["layout"]["yaxis"]["range"] == [0, 100]
        assert column_result["figure"]["layout"]["yaxis"]["ticktext"] == [
            "0%",
            "20%",
            "40%",
            "60%",
            "80%",
            "100%",
        ]
        assert column_result["figure"]["data"][0]["y"] == pytest.approx(
            [30 / 38 * 100, 8 / 38 * 100]
        )
        assert column_result["figure"]["data"][1]["y"] == pytest.approx(
            [10 / 32 * 100, 22 / 32 * 100]
        )

        horizontal_percent = client.post(
            f"/api/tables/{table['id']}/graphs/contingency",
            json={"graph_type": "percent", "orientation": "horizontal"},
        )
        assert horizontal_percent.status_code == 200
        horizontal_percent_result = horizontal_percent.json()
        assert horizontal_percent_result["params"]["orientation"] == "horizontal"
        horizontal_percent_layout = horizontal_percent_result["figure"]["layout"]
        assert horizontal_percent_layout["xaxis"]["title"]["text"] == "Percent of row"
        assert horizontal_percent_layout["xaxis"]["range"] == [0, 100]
        assert horizontal_percent_layout["yaxis"]["ticktext"] == ["Exposed", "Unexposed"]
        assert horizontal_percent_layout["yaxis"]["title"]["text"] == "Rows"
        assert horizontal_percent_result["figure"]["data"][0]["x"] == pytest.approx(
            [30 / 40 * 100, 8 / 30 * 100]
        )


def test_contingency_graph_shows_chi_square_on_figure(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(client, project_id)
        response = client.post(
            f"/api/tables/{table['id']}/graphs/contingency",
            json={"show_chi_square": True},
        )
        assert response.status_code == 200
        result = response.json()
        assert result["params"]["show_chi_square"] is True
        assert result["params"]["chi_square_yates_correction"] is False
        assert result["chi_square"]["available"] is True
        assert result["chi_square"]["df"] == 1
        assert result["chi_square"]["statistic"] == pytest.approx(9.642857142857142)
        assert result["chi_square"]["p_value"] == pytest.approx(0.00190089325044667)
        annotations = result["figure"]["layout"]["annotations"]
        assert [item["text"] for item in annotations] == [
            "Chi-square = 9.64286, df = 1, p = 0.0019"
        ]
        assert result["notes"] == []

        yates = client.post(
            f"/api/tables/{table['id']}/graphs/contingency",
            json={
                "show_chi_square": True,
                "chi_square_yates_correction": True,
            },
        ).json()
        assert yates["chi_square"]["yates_correction"] is True
        assert yates["chi_square"]["statistic"] == pytest.approx(8.102678571428571)
        assert yates["figure"]["layout"]["annotations"][0]["text"] == (
            "Chi-square (Yates-corrected) = 8.10268, df = 1, p = 0.0044"
        )

        one_row = _create_table(
            client,
            project_id,
            name="One row counts",
            rows=[["Only", "3", "4"]],
        )
        unavailable = client.post(
            f"/api/tables/{one_row['id']}/graphs/contingency",
            json={"show_chi_square": True},
        ).json()
        assert unavailable["chi_square"]["available"] is False
        assert unavailable["figure"]["layout"]["annotations"][0]["text"] == (
            "Chi-square test: not available"
        )
        assert unavailable["notes"] == [
            "Chi-square test is not available: Chi-square test requires at least two rows "
            "and two columns."
        ]


def test_contingency_graph_shows_fisher_exact_on_figure(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(client, project_id)
        response = client.post(
            f"/api/tables/{table['id']}/graphs/contingency",
            json={"show_fisher_exact": True},
        )
        assert response.status_code == 200
        result = response.json()
        assert result["params"]["show_fisher_exact"] is True
        assert result["params"]["show_chi_square"] is False
        assert result["chi_square"] is None
        assert result["fisher_exact"]["available"] is True
        assert result["fisher_exact"]["p_value"] == pytest.approx(0.004025455501528382)
        annotations = result["figure"]["layout"]["annotations"]
        assert [item["text"] for item in annotations] == ["Fisher exact (two-sided) p = 0.0040"]
        assert result["notes"] == []

        both = client.post(
            f"/api/tables/{table['id']}/graphs/contingency",
            json={"show_chi_square": True, "show_fisher_exact": True},
        )
        assert both.status_code == 200
        both_result = both.json()
        both_annotations = both_result["figure"]["layout"]["annotations"]
        assert [item["text"] for item in both_annotations] == [
            "Chi-square = 9.64286, df = 1, p = 0.0019",
            "Fisher exact (two-sided) p = 0.0040",
        ]
        assert both_result["chi_square"]["available"] is True
        assert both_result["fisher_exact"]["available"] is True
        assert both_annotations[0]["yshift"] > 0
        assert both_annotations[1]["y"] == 1.02
        assert (
            both_result["figure"]["layout"]["margin"]["t"]
            > result["figure"]["layout"]["margin"]["t"]
        )

        larger = _create_table(
            client,
            project_id,
            name="Larger counts",
            rows=[["A", "1", "2"], ["B", "3", "4"], ["C", "5", "6"]],
        )
        unavailable = client.post(
            f"/api/tables/{larger['id']}/graphs/contingency",
            json={"show_fisher_exact": True},
        )
        assert unavailable.status_code == 200
        unavailable_result = unavailable.json()
        assert unavailable_result["params"]["show_fisher_exact"] is True
        assert unavailable_result["fisher_exact"]["available"] is False
        assert unavailable_result["figure"]["layout"]["annotations"][0]["text"] == (
            "Fisher exact test: not available"
        )
        assert unavailable_result["notes"] == [
            "Fisher exact test is not available: Fisher exact test requires a 2 by 2 table."
        ]

        saved = client.put(
            f"/api/tables/{larger['id']}/graphs/contingency/settings",
            json={"show_fisher_exact": True},
        )
        assert saved.status_code == 200
        reloaded = client.get(f"/api/tables/{larger['id']}/graphs/contingency/settings").json()
        assert reloaded["params"]["show_fisher_exact"] is True
        saved_result = client.post(
            f"/api/tables/{larger['id']}/graphs/contingency",
            json=reloaded["params"],
        ).json()
        assert saved_result["params"]["show_fisher_exact"] is True
        assert saved_result["fisher_exact"]["available"] is False
        assert saved_result["figure"]["layout"]["annotations"][0]["text"] == (
            "Fisher exact test: not available"
        )
        assert saved_result["notes"] == [
            "Fisher exact test is not available: Fisher exact test requires a 2 by 2 table."
        ]


def test_contingency_graph_saved_yates_on_non_2x2_table_stays_uncorrected(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(
            client,
            project_id,
            name="Larger counts",
            rows=[["A", "1", "2"], ["B", "3", "4"], ["C", "5", "6"]],
        )
        table_id = table["id"]
        saved = client.put(
            f"/api/tables/{table_id}/graphs/contingency/settings",
            json={"show_chi_square": True, "chi_square_yates_correction": True},
        )
        assert saved.status_code == 200
        reloaded = client.get(f"/api/tables/{table_id}/graphs/contingency/settings").json()
        assert reloaded["params"]["chi_square_yates_correction"] is True

        response = client.post(
            f"/api/tables/{table_id}/graphs/contingency", json=reloaded["params"]
        )
        assert response.status_code == 200
        result = response.json()
        assert result["params"]["chi_square_yates_correction"] is True
        assert result["chi_square"]["available"] is True
        assert result["chi_square"]["yates_correction"] is True
        text = result["figure"]["layout"]["annotations"][0]["text"]
        assert text.startswith("Chi-square = ")
        assert "Yates-corrected" not in text

        uncorrected = client.post(
            f"/api/tables/{table_id}/graphs/contingency",
            json={**reloaded["params"], "chi_square_yates_correction": False},
        ).json()
        assert text == uncorrected["figure"]["layout"]["annotations"][0]["text"]


def test_contingency_graph_note_when_more_than_50_count_columns(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        columns = [{"title": "Row", "role": "label", "group": None}]
        columns.extend(
            {"title": f"Count {index}", "role": "value", "group": None} for index in range(1, 52)
        )
        table = _create_table(
            client,
            project_id,
            columns=columns,
            rows=[["A", *(["1"] * 51)]],
        )
        response = client.post(f"/api/tables/{table['id']}/graphs/contingency")
        assert response.status_code == 200
        result = response.json()
        assert len(result["figure"]["data"]) == 51
        assert all(trace["marker"]["color"] == "#2f6f9f" for trace in result["figure"]["data"])
        assert result["notes"] == [
            "This table has 51 count columns. The graph shows all of them in one bar color. "
            "Only the first 50 count columns can have their own series color."
        ]


def test_contingency_percent_default_title_survives_settings_roundtrip(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(client, project_id)
        table_id = table["id"]
        saved = client.put(
            f"/api/tables/{table_id}/graphs/contingency/settings",
            json={"graph_type": "percent", "percent_base": "column"},
        )
        assert saved.status_code == 200
        reloaded = client.get(f"/api/tables/{table_id}/graphs/contingency/settings").json()
        assert reloaded["params"]["style"]["y_axis_title"] == "Count"
        graph = client.post(
            f"/api/tables/{table_id}/graphs/contingency",
            json=reloaded["params"],
        ).json()
        assert graph["figure"]["layout"]["yaxis"]["title"]["text"] == "Percent of column"
        assert graph["figure"]["layout"]["yaxis"]["range"] == [0, 100]


def test_contingency_graph_colors_reconcile_after_column_changes(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(client, project_id)
        table_id = table["id"]
        saved = client.put(
            f"/api/tables/{table_id}/graphs/contingency/settings",
            json={"style": {"series_colors": ["#aa3300", "#0033aa", "#00aa66"]}},
        )
        assert saved.status_code == 200
        three_params = saved.json()["params"]

        two = client.post(f"/api/tables/{table_id}/graphs/contingency", json=three_params).json()
        assert [trace["marker"]["color"] for trace in two["figure"]["data"]] == [
            "#aa3300",
            "#0033aa",
        ]

        added = client.patch(
            f"/api/tables/{table_id}",
            json={
                "columns": [
                    {"title": "Row", "role": "label", "group": None},
                    {"title": "Disease", "role": "value", "group": None},
                    {"title": "No disease", "role": "value", "group": None},
                    {"title": "Other", "role": "value", "group": None},
                ]
            },
        )
        assert added.status_code == 200
        three = client.post(f"/api/tables/{table_id}/graphs/contingency", json=three_params).json()
        assert three["column_labels"] == ["Disease", "No disease", "Other"]
        assert three["counts"] == [[20, 10, 0], [8, 22, 0]]
        assert [trace["marker"]["color"] for trace in three["figure"]["data"]] == [
            "#aa3300",
            "#0033aa",
            "#00aa66",
        ]

        fewer = client.put(
            f"/api/tables/{table_id}/graphs/contingency/settings",
            json={"style": {"series_colors": ["#aa3300"]}},
        )
        assert fewer.status_code == 200
        repeated = client.post(
            f"/api/tables/{table_id}/graphs/contingency", json=fewer.json()["params"]
        ).json()
        assert [trace["marker"]["color"] for trace in repeated["figure"]["data"]] == [
            "#aa3300",
            "#aa3300",
            "#aa3300",
        ]

        removed = client.patch(
            f"/api/tables/{table_id}",
            json={
                "columns": [
                    {"title": "Row", "role": "label", "group": None},
                    {"title": "Disease", "role": "value", "group": None},
                    {"title": "No disease", "role": "value", "group": None},
                ]
            },
        )
        assert removed.status_code == 200
        narrowed = client.post(
            f"/api/tables/{table_id}/graphs/contingency", json=three_params
        ).json()
        assert narrowed["column_labels"] == ["Disease", "No disease"]
        assert [trace["marker"]["color"] for trace in narrowed["figure"]["data"]] == [
            "#aa3300",
            "#0033aa",
        ]


def test_contingency_graph_validation_wrong_kind_and_missing_table(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(client, project_id)
        for payload in (
            {"style": {"color": "red"}},
            {"style": {"series_colors": ["#112233"] * 51}},
            {"graph_type": "pie"},
            {"orientation": "diagonal"},
            {"percent_base": "diagonal"},
            {"show_expected_residuals": "maybe"},
            {"show_chi_square": "maybe"},
            {"chi_square_yates_correction": "maybe"},
            {"show_fisher_exact": "maybe"},
        ):
            response = client.post(f"/api/tables/{table['id']}/graphs/contingency", json=payload)
            assert response.status_code == 422, payload

        column = _column_table(client, project_id)
        wrong_kind = client.post(f"/api/tables/{column['id']}/graphs/contingency")
        assert wrong_kind.status_code == 422
        assert "Contingency" in wrong_kind.json()["detail"]
        assert client.post("/api/tables/9999/graphs/contingency").status_code == 404


def test_contingency_graph_export_matches_displayed_figure(app_factory, monkeypatch) -> None:
    original = contingency_service.render_graph_export
    captured: list[object] = []

    def capture(figure, export_params, *, filename_stem):
        captured.append(figure)
        return original(figure, export_params, filename_stem=filename_stem)

    monkeypatch.setattr(contingency_service, "render_graph_export", capture)
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(client, project_id, name="Dose/response: trial #2")
        params_payload = {
            "style": {
                "title": "Contingency export",
                "series_colors": ["#aa3300", "#0033aa"],
            }
        }
        displayed = client.post(
            f"/api/tables/{table['id']}/graphs/contingency", json=params_payload
        )
        assert displayed.status_code == 200
        response = client.post(
            f"/api/tables/{table['id']}/graphs/contingency/export",
            json={
                "graph": params_payload,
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
            'attachment; filename="Dose-response-trial-2-contingency.svg"'
        )
        assert response.content.startswith(b"<svg")
        assert b"Contingency export" in response.content
        assert captured == [FigurePayload.model_validate(displayed.json()["figure"])]

        column = _column_table(client, project_id)
        assert (
            client.post(f"/api/tables/{column['id']}/graphs/contingency/export").status_code == 422
        )


def _contingency_params_payload() -> dict:
    return {
        "graph_type": "percent",
        "orientation": "horizontal",
        "percent_base": "column",
        "show_labels": False,
        "show_expected_residuals": True,
        "show_chi_square": True,
        "chi_square_yates_correction": False,
        "show_fisher_exact": True,
        "style": {
            "color": "#aa3300",
            "background_color": "#fafafa",
            "font_family": "Georgia, serif",
            "font_size": 16,
            "title": "Saved contingency",
            "x_axis_title": "Exposure",
            "y_axis_title": "People",
            "point_shape": "circle",
            "point_size": 9,
            "series_colors": ["#aa3300", "#0033aa"],
        },
    }


def test_contingency_settings_roundtrip_validation_and_owner_scoping(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(client, project_id)
        table_id = table["id"]
        defaults = client.post(f"/api/tables/{table_id}/graphs/contingency").json()["params"]
        initial = client.get(f"/api/tables/{table_id}/graphs/contingency/settings")
        assert initial.status_code == 200
        assert initial.json() == {
            "table_id": table_id,
            "params": defaults,
            "saved": False,
        }

        custom = _contingency_params_payload()
        saved = client.put(f"/api/tables/{table_id}/graphs/contingency/settings", json=custom)
        assert saved.status_code == 200
        assert saved.json() == {
            "table_id": table_id,
            "params": custom,
            "saved": True,
        }
        assert (
            client.get(f"/api/tables/{table_id}/graphs/contingency/settings").json() == saved.json()
        )

        export_defaults = client.get(f"/api/tables/{table_id}/graphs/export-defaults")
        assert export_defaults.json()["saved"] is False
        client.put(f"/api/tables/{table_id}/graphs/export-defaults", json={"format": "svg"})
        edited = client.patch(
            f"/api/tables/{table_id}/cells",
            json={"updates": [{"row": 0, "col": 0, "value": "Other"}]},
        )
        assert edited.status_code == 200
        assert (
            client.get(f"/api/tables/{table_id}/graphs/contingency/settings").json() == saved.json()
        )
        assert (
            client.get(f"/api/tables/{table_id}/graphs/export-defaults").json()["params"]["format"]
            == "svg"
        )

        cleared = client.delete(f"/api/tables/{table_id}/graphs/contingency/settings")
        assert cleared.status_code == 200
        assert cleared.json() == {
            "table_id": table_id,
            "params": defaults,
            "saved": False,
        }
        assert (
            client.get(f"/api/tables/{table_id}/graphs/contingency/settings").json()
            == cleared.json()
        )
        assert (
            client.delete(f"/api/tables/{table_id}/graphs/contingency/settings").json()
            == cleared.json()
        )

        for payload in (
            {"style": {"color": "red"}},
            {"style": {"series_colors": ["#112233"] * 51}},
        ):
            response = client.put(
                f"/api/tables/{table_id}/graphs/contingency/settings", json=payload
            )
            assert response.status_code == 422, payload

        column = _column_table(client, project_id)
        assert (
            client.get(f"/api/tables/{column['id']}/graphs/contingency/settings").status_code == 422
        )
        assert (
            client.put(
                f"/api/tables/{column['id']}/graphs/contingency/settings", json=custom
            ).status_code
            == 422
        )
        assert (
            client.delete(f"/api/tables/{column['id']}/graphs/contingency/settings").status_code
            == 422
        )
        assert client.get("/api/tables/9999/graphs/contingency/settings").status_code == 404
        assert client.delete("/api/tables/9999/graphs/contingency/settings").status_code == 404

    with app_factory("multi_user") as client:
        client.post("/api/auth/register", json={"username": "alice", "password": "password123"})
        client.post("/api/auth/login", json={"username": "alice", "password": "password123"})
        project_id = _create_project(client, "Alice")
        table = _create_table(client, project_id)
        table_id = table["id"]
        assert (
            client.put(
                f"/api/tables/{table_id}/graphs/contingency/settings",
                json=_contingency_params_payload(),
            ).status_code
            == 200
        )
        assert client.post(f"/api/tables/{table_id}/graphs/contingency").status_code == 200
        client.post("/api/auth/logout")

        client.post("/api/auth/register", json={"username": "bob", "password": "password456"})
        client.post("/api/auth/login", json={"username": "bob", "password": "password456"})
        path = f"/api/tables/{table_id}/graphs/contingency"
        assert client.get(f"{path}/settings").status_code == 404
        assert client.put(f"{path}/settings", json=_contingency_params_payload()).status_code == 404
        assert client.delete(f"{path}/settings").status_code == 404
        assert client.post(path).status_code == 404
        assert client.post(f"{path}/export").status_code == 404
