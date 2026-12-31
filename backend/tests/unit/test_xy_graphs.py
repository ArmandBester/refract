from __future__ import annotations

import json

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from pydantic import ValidationError

from app.graphs.models import (
    GraphColumnSpec,
    GraphInputError,
    XyGraphInput,
    XyGraphParams,
    XyGraphResult,
    XyGraphStyle,
)
from app.graphs.xy import compute_xy_graph


def run_xy(
    columns: list[tuple[str, str]],
    rows: list[list[str | None]],
    **params: object,
) -> XyGraphResult:
    return compute_xy_graph(
        XyGraphInput(
            table_id=7,
            table_name="XY data",
            kind="xy",
            columns=[GraphColumnSpec(title=title, role=role) for title, role in columns],
            rows=rows,
        ),
        XyGraphParams(**params),  # type: ignore[arg-type]
    )


def test_scatter_preserves_row_order_and_echoes_defaults() -> None:
    result = run_xy(
        [("Dose", "x"), ("Response", "y")],
        [["2", "10"], ["0", "20"], ["1", "30"]],
    )
    assert result.params.graph_type == "scatter"
    assert result.params.confidence_level == 0.95
    assert result.params.style.x_axis_title == "X"
    assert result.params.style.y_axis_title == "Y"
    assert result.params.style.line_width == 2.0
    assert result.x_column_index == 0
    assert result.x_column_title == "Dose"
    assert result.notes == []
    assert len(result.series) == 1
    series = result.series[0]
    assert series.title == "Response"
    assert series.available is True
    assert series.n == 3
    trace = result.figure.data[0]
    assert trace["type"] == "scatter"
    assert trace["mode"] == "markers"
    assert trace["name"] == "Response"
    assert trace["x"] == [2.0, 0.0, 1.0]
    assert trace["y"] == [10.0, 20.0, 30.0]
    assert trace["marker"] == {"color": "#2f6f9f", "size": 9.0, "symbol": "circle"}
    assert result.figure.layout["showlegend"] is False
    assert result.figure.layout["xaxis"]["title"]["text"] == "X"
    assert result.figure.layout["yaxis"]["title"]["text"] == "Y"
    assert result.figure.layout["template"] == {}
    json.dumps(result.model_dump(), allow_nan=False)


def test_multiple_series_classify_skipped_pairs_and_legend() -> None:
    result = run_xy(
        [("X", "x"), ("A", "y"), ("B", "y"), ("Empty", "y")],
        [
            ["1", "10", "100", None],
            ["", "20", "abc", ""],
            ["abc", "30", "300", "NaN"],
            ["2", "40", "inf", "x"],
            ["3", "abc", "500", ""],
        ],
    )
    assert [trace["name"] for trace in result.figure.data] == ["A", "B"]
    assert result.figure.layout["showlegend"] is True
    assert result.figure.data[0]["x"] == [1.0, 2.0]
    assert result.figure.data[0]["y"] == [10.0, 40.0]
    assert result.figure.data[1]["x"] == [1.0, 3.0]
    assert result.figure.data[1]["y"] == [100.0, 500.0]

    a = result.series[0]
    assert (a.n, a.missing, a.non_numeric, a.available) == (2, 1, 2, True)
    assert a.note is None
    assert any("missing X or Y" in note for note in a.notes)
    assert any("non-numeric or non-finite X or Y" in note for note in a.notes)

    b = result.series[1]
    assert (b.n, b.missing, b.non_numeric, b.available) == (2, 0, 3, True)
    assert any("non-numeric or non-finite X or Y" in note for note in b.notes)

    empty = result.series[2]
    assert (empty.n, empty.missing, empty.non_numeric) == (0, 3, 2)
    assert empty.available is False
    assert empty.note == "No numeric X-Y pairs"
    assert len(empty.notes) == 2


def test_per_series_styles_apply_in_order_and_repeat() -> None:
    style = XyGraphStyle(
        point_size=12.0,
        series_styles=[
            {"color": "#aa0000", "point_shape": "square"},
            {"color": "#00aa00", "point_shape": "diamond"},
        ],
    )
    columns = [("X", "x"), ("A", "y"), ("B", "y"), ("C", "y")]
    rows = [["1", "10", "20", "30"], ["2", "11", "21", "31"]]
    scatter = run_xy(columns, rows, style=style)
    assert [item.color for item in scatter.params.style.series_styles] == [
        "#aa0000",
        "#00aa00",
    ]
    assert [item.point_shape for item in scatter.params.style.series_styles] == [
        "square",
        "diamond",
    ]
    traces = scatter.figure.data
    assert [trace["marker"]["color"] for trace in traces] == [
        "#aa0000",
        "#00aa00",
        "#aa0000",
    ]
    assert [trace["marker"]["symbol"] for trace in traces] == [
        "square",
        "diamond",
        "square",
    ]
    assert all(trace["marker"]["size"] == 12.0 for trace in traces)

    line = run_xy(columns, rows, graph_type="line", style=style)
    assert [trace["line"]["color"] for trace in line.figure.data] == [
        "#aa0000",
        "#00aa00",
        "#aa0000",
    ]
    single = run_xy(
        [("X", "x"), ("A", "y")],
        [["1", "10"], ["2", "11"]],
        style=style,
    )
    assert single.figure.data[0]["marker"] == {
        "color": "#aa0000",
        "size": 12.0,
        "symbol": "square",
    }
    json.dumps(scatter.model_dump(), allow_nan=False)


def test_line_breaks_on_internal_gaps_and_trims_edges() -> None:
    rows: list[list[str | None]] = [
        ["", "5"],
        ["1", "10"],
        ["", "20"],
        ["3", "30"],
        ["4", ""],
    ]
    scatter = run_xy([("X", "x"), ("Y", "y")], rows, graph_type="scatter")
    assert scatter.figure.data[0]["x"] == [1.0, 3.0]
    assert scatter.figure.data[0]["y"] == [10.0, 30.0]

    line = run_xy([("X", "x"), ("Y", "y")], rows, graph_type="line")
    trace = line.figure.data[0]
    assert trace["mode"] == "lines+markers"
    assert trace["x"] == [1.0, None, 3.0]
    assert trace["y"] == [10.0, None, 30.0]
    assert trace["line"] == {"color": "#2f6f9f", "width": 2.0}
    json.dumps(line.model_dump(), allow_nan=False)


def test_unavailable_series_reports_table_note_without_traces() -> None:
    result = run_xy(
        [("X", "x"), ("Y", "y")],
        [[None, "1"], ["abc", "2"], ["", ""]],
        graph_type="line",
    )
    assert result.series[0].available is False
    assert result.series[0].note == "No numeric X-Y pairs"
    assert result.figure.data == []
    assert result.notes == ["No series could be plotted for this graph."]


def test_style_is_applied_and_user_text_is_escaped() -> None:
    style = XyGraphStyle(
        color="#ff0000",
        background_color="#000000",
        font_family="Georgia, serif",
        font_size=16.0,
        title="<b>Title</b>",
        x_axis_title="X & Y",
        y_axis_title="<Z>",
        point_shape="diamond",
        point_size=11.0,
        line_width=3.5,
    )
    result = run_xy(
        [("<x>", "x"), ("<script>alert(1)</script>", "y")],
        [["1", "2"], ["3", "4"]],
        graph_type="line",
        style=style,
    )
    layout = result.figure.layout
    assert layout["title"]["text"] == "&lt;b&gt;Title&lt;/b&gt;"
    assert layout["paper_bgcolor"] == "#000000"
    assert layout["plot_bgcolor"] == "#000000"
    assert layout["font"] == {"family": "Georgia, serif", "size": 16.0}
    assert layout["xaxis"]["title"]["text"] == "X &amp; Y"
    assert layout["yaxis"]["title"]["text"] == "&lt;Z&gt;"
    trace = result.figure.data[0]
    assert trace["name"] == "<script>alert(1)</script>"
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in trace["hovertemplate"]
    assert trace["marker"] == {"color": "#ff0000", "size": 11.0, "symbol": "diamond"}
    assert trace["line"] == {"color": "#ff0000", "width": 3.5}
    json.dumps(result.model_dump(), allow_nan=False)


def test_regression_graph_has_fitted_line_bands_and_influence_plots() -> None:
    result = run_xy(
        [("X", "x"), ("Y", "y")],
        [["1", "2"], ["2", "4"], ["3", "5"], ["4", "7"], ["5", "8"]],
        graph_type="regression",
        confidence_level=0.9,
    )
    assert result.params.confidence_level == 0.9
    assert result.series[0].available is True
    names = [trace.get("name") for trace in result.figure.data]
    assert names == [
        None,
        "90% prediction band",
        None,
        "90% confidence band",
        "Fitted line",
        "Y",
        "Standardized residuals",
        "Cook's distance",
    ]
    assert len(result.figure.data[4]["x"]) == 100
    layout = result.figure.layout
    assert layout["showlegend"] is True
    assert layout["yaxis2"]["title"]["text"] == "Standardized residual"
    assert layout["yaxis3"]["title"]["text"] == "Cook's distance"
    assert layout["xaxis3"]["title"]["text"] == "X"
    assert layout["yaxis"]["title"]["text"] == "Y"
    assert layout["template"] == {}
    shapes = layout["shapes"]
    assert [shape["y0"] for shape in shapes if shape["yref"] == "y2"] == [
        0.0,
        2.0,
        -2.0,
    ]
    cook_shapes = [shape for shape in shapes if shape["yref"] == "y3"]
    assert len(cook_shapes) == 1
    assert cook_shapes[0]["y0"] == pytest.approx(0.8811016, rel=1e-6)
    assert result.notes and "Influence diagnostics:" in result.notes[0]
    json.dumps(result.model_dump(), allow_nan=False)


def test_regression_graph_requires_one_y_and_available_fit() -> None:
    with pytest.raises(GraphInputError, match="exactly one Y column"):
        run_xy(
            [("X", "x"), ("Y1", "y"), ("Y2", "y")],
            [["1", "2", "3"], ["2", "4", "5"]],
            graph_type="regression",
        )
    too_few = run_xy(
        [("X", "x"), ("Y", "y")],
        [["1", "2"], ["2", "4"]],
        graph_type="regression",
    )
    assert too_few.series[0].available is False
    assert too_few.series[0].note == "At least three paired observations are required."
    assert too_few.figure.data == []
    assert too_few.notes == ["No series could be plotted for this graph."]
    zero_x = run_xy(
        [("X", "x"), ("Y", "y")],
        [["1", "2"], ["1", "4"], ["1", "5"]],
        graph_type="regression",
    )
    assert zero_x.series[0].available is False
    assert zero_x.series[0].note == "X has zero variance; regression is undefined."


def test_nonlinear_graph_draws_fitted_curve_and_reports_safe_failures() -> None:
    result = run_xy(
        [("X", "x"), ("Y", "y")],
        [["1", "4.2"], ["2", "5.9"], ["3", "7.5"], ["4", "9.4"], ["5", "11.0"]],
        graph_type="nonlinear",
        equation="linear",
        confidence_level=0.9,
    )
    assert result.params.equation == "linear"
    assert result.series[0].available is True
    traces = result.figure.data
    assert len(traces) == 7
    assert traces[1]["name"] == "90% prediction band"
    assert traces[1]["fill"] == "tonexty"
    assert traces[1]["fillcolor"] == "rgba(47,111,159,0.12)"
    assert traces[3]["name"] == "90% confidence band"
    assert traces[3]["fill"] == "tonexty"
    assert traces[4]["name"] == "Fitted straight line"
    assert traces[5]["name"] == "Y"
    assert traces[6]["name"] == "Standardized residuals"
    curve = traces[4]
    assert curve["mode"] == "lines"
    assert len(curve["x"]) == 100
    assert curve["x"][0] == 1.0
    assert curve["x"][-1] == 5.0
    assert curve["line"] == {"color": "#2f6f9f", "width": 2.0}
    assert result.figure.layout["showlegend"] is True
    assert result.figure.layout["template"] == {}
    assert result.figure.layout["yaxis2"]["title"]["text"] == "Standardized residual"
    assert result.figure.layout["xaxis2"]["title"]["text"] == "X"
    residual_trace = traces[6]
    assert residual_trace["mode"] == "markers"
    assert residual_trace["x"] == [1.0, 2.0, 3.0, 4.0, 5.0]
    assert len(residual_trace["y"]) == 5
    json.dumps(result.model_dump(), allow_nan=False)

    constrained = run_xy(
        [("X", "x"), ("Y", "y")],
        [["1", "4.2"], ["2", "5.9"], ["3", "7.5"], ["4", "9.4"], ["5", "11.0"]],
        graph_type="nonlinear",
        equation="linear",
        fixed_values={"Intercept": 2.5},
        bounds={"Slope": {"lower": 1.0, "upper": 2.0}},
        initial_values={"Slope": 1.5},
    )
    assert constrained.series[0].available is True
    assert constrained.params.fixed_values == {"Intercept": 2.5}
    assert [trace.get("name") for trace in constrained.figure.data] == [
        None,
        "95% prediction band",
        None,
        "95% confidence band",
        "Fitted straight line",
        "Y",
        "Standardized residuals",
    ]

    too_few = run_xy(
        [("X", "x"), ("Y", "y")],
        [["1", "2"], ["2", "4"]],
        graph_type="nonlinear",
        equation="linear",
    )
    assert too_few.series[0].available is False
    assert too_few.series[0].note is not None
    assert "At least 3 paired observations" in too_few.series[0].note
    assert too_few.figure.data == []
    assert too_few.notes == ["No series could be plotted for this graph."]

    with pytest.raises(GraphInputError, match="exactly one Y column"):
        run_xy(
            [("X", "x"), ("Y1", "y"), ("Y2", "y")],
            [["1", "2", "3"], ["2", "4", "5"]],
            graph_type="nonlinear",
            equation="linear",
        )
    with pytest.raises(ValidationError, match="require an equation"):
        XyGraphParams(graph_type="nonlinear")


def test_nonlinear_graph_draws_interpolated_points_and_error_bars() -> None:
    rows = [["1", "4.2"], ["2", "5.9"], ["3", "7.5"], ["4", "9.4"], ["5", "11.0"]]
    result = run_xy(
        [("X", "x"), ("Y", "y")],
        rows,
        graph_type="nonlinear",
        equation="linear",
        interpolation_y=[7.0],
    )
    assert result.params.interpolation_y == [7.0]
    names = [trace.get("name") for trace in result.figure.data]
    assert names == [
        None,
        "95% prediction band",
        None,
        "95% confidence band",
        "Fitted straight line",
        "Y",
        "Interpolated Y = 7",
        "Standardized residuals",
    ]
    trace = result.figure.data[6]
    assert trace["mode"] == "markers"
    assert trace["marker"] == {"color": "#2f6f9f", "size": 9.0, "symbol": "x"}
    assert trace["y"] == [7.0]
    assert len(trace["x"]) == 1
    assert trace["error_x"]["symmetric"] is False
    assert trace["error_x"]["color"] == "#2f6f9f"
    assert trace["error_x"]["array"][0] > 0.0
    assert trace["error_x"]["arrayminus"][0] > 0.0
    assert trace["x"][0] - trace["error_x"]["arrayminus"][0] < trace["x"][0]
    assert trace["x"][0] + trace["error_x"]["array"][0] > trace["x"][0]
    json.dumps(result.model_dump(), allow_nan=False)


def test_nonlinear_graph_applies_weighting_and_reports_excluded_rows() -> None:
    rows = [[str(x), str(10.0 - 1.5 * x)] for x in range(6)]
    result = run_xy(
        [("X", "x"), ("Y", "y")],
        rows,
        graph_type="nonlinear",
        equation="linear",
        weight_by="inverse_x_squared",
    )
    assert result.params.weight_by == "inverse_x_squared"
    assert result.series[0].available is True
    assert any("excluded" in note for note in result.series[0].notes)
    assert "95% prediction band" not in [trace.get("name") for trace in result.figure.data]
    curve = result.figure.data[2]
    assert curve["x"][0] == 1.0
    residual_trace = result.figure.data[4]
    assert residual_trace["x"] == [1.0, 2.0, 3.0, 4.0, 5.0]
    json.dumps(result.model_dump(), allow_nan=False)


CUSTOM_LINE = {"expression": "a + b * X", "parameters": ["a", "b"]}


def _custom_rows() -> list[list[str | None]]:
    return [[str(x), f"{2.0 + 1.5 * x + (0.08 if x % 2 else -0.08):.5f}"] for x in range(1, 8)]


def test_nonlinear_custom_graph_draws_curve_and_echoes_equation() -> None:
    result = run_xy(
        [("X", "x"), ("Y", "y")],
        _custom_rows(),
        graph_type="nonlinear",
        equation="custom",
        custom_equation=CUSTOM_LINE,
        initial_values={"a": 0.0, "b": 1.0},
        confidence_level=0.9,
    )
    assert result.params.equation == "custom"
    assert result.params.custom_equation is not None
    assert result.params.custom_equation.expression == "a + b * X"
    assert result.params.custom_equation.parameters == ["a", "b"]
    assert result.series[0].available is True
    traces = result.figure.data
    assert [trace.get("name") for trace in traces] == [
        None,
        "90% prediction band",
        None,
        "90% confidence band",
        "Fitted user-defined equation",
        "Y",
        "Standardized residuals",
    ]
    curve = traces[4]
    assert curve["mode"] == "lines"
    assert len(curve["x"]) == 100
    assert curve["x"][0] == 1.0
    assert curve["x"][-1] == 7.0
    assert curve["y"][0] == pytest.approx(3.5, abs=0.1)
    assert traces[6]["x"] == [1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0]
    json.dumps(result.model_dump(), allow_nan=False)


def test_nonlinear_custom_graph_supports_fixed_bounds_and_weighting() -> None:
    rows = _custom_rows()
    fixed = run_xy(
        [("X", "x"), ("Y", "y")],
        rows,
        graph_type="nonlinear",
        equation="custom",
        custom_equation=CUSTOM_LINE,
        initial_values={"a": 0.0},
        fixed_values={"b": 1.5},
    )
    assert fixed.series[0].available is True
    assert fixed.params.fixed_values == {"b": 1.5}
    assert fixed.figure.data[4]["name"] == "Fitted user-defined equation"

    bounded = run_xy(
        [("X", "x"), ("Y", "y")],
        rows,
        graph_type="nonlinear",
        equation="custom",
        custom_equation=CUSTOM_LINE,
        initial_values={"a": 0.0, "b": 1.0},
        bounds={"b": {"lower": 1.0, "upper": 1.6}},
    )
    assert bounded.series[0].available is True
    assert bounded.params.bounds is not None
    assert bounded.params.bounds["b"].lower == 1.0
    assert bounded.params.bounds["b"].upper == 1.6

    weighted = run_xy(
        [("X", "x"), ("Y", "y")],
        rows,
        graph_type="nonlinear",
        equation="custom",
        custom_equation=CUSTOM_LINE,
        initial_values={"a": 0.0, "b": 1.0},
        weight_by="inverse_y_squared",
    )
    assert weighted.series[0].available is True
    assert weighted.params.weight_by == "inverse_y_squared"
    assert "95% prediction band" not in [trace.get("name") for trace in weighted.figure.data]
    assert weighted.figure.data[2]["name"] == "Fitted user-defined equation"


def test_nonlinear_custom_graph_supports_shared_parameters() -> None:
    rows = [
        [
            str(x),
            f"{2.0 + 1.5 * x + (0.08 if x % 2 else -0.08):.5f}",
            f"{4.0 + 1.5 * x + (-0.06 if x % 2 else 0.06):.5f}",
        ]
        for x in range(1, 8)
    ]
    result = run_xy(
        [("X", "x"), ("Y1", "y"), ("Y2", "y")],
        rows,
        graph_type="nonlinear",
        equation="custom",
        custom_equation=CUSTOM_LINE,
        initial_values={"a": 0.0, "b": 1.0},
        shared_parameters=["b"],
    )
    assert result.params.shared_parameters == ["b"]
    assert [series.available for series in result.series] == [True, True]
    assert [trace.get("name") for trace in result.figure.data] == [
        None,
        "95% prediction band: Y1",
        None,
        "95% confidence band: Y1",
        "Fitted Y1: user-defined equation",
        "Y1",
        None,
        "95% prediction band: Y2",
        None,
        "95% confidence band: Y2",
        "Fitted Y2: user-defined equation",
        "Y2",
        "Y1: standardized residuals",
        "Y2: standardized residuals",
    ]
    json.dumps(result.model_dump(), allow_nan=False)

    with pytest.raises(GraphInputError, match="at least two Y columns"):
        run_xy(
            [("X", "x"), ("Y", "y")],
            _custom_rows(),
            graph_type="nonlinear",
            equation="custom",
            custom_equation=CUSTOM_LINE,
            initial_values={"a": 0.0, "b": 1.0},
            shared_parameters=["b"],
        )


def test_nonlinear_custom_graph_reports_evaluation_failure() -> None:
    result = run_xy(
        [("X", "x"), ("Y", "y")],
        [["1", "2"], ["2", "4"], ["3", "6"]],
        graph_type="nonlinear",
        equation="custom",
        custom_equation={"expression": "sqrt(-X) + a", "parameters": ["a"]},
        initial_values={"a": 1.0},
    )
    assert result.series[0].available is False
    assert result.series[0].note is not None
    assert "could not be evaluated" in result.series[0].note
    assert result.figure.data == []
    assert result.notes == ["No series could be plotted for this graph."]


def test_nonlinear_custom_graph_accepts_interpolation_y() -> None:
    params = XyGraphParams(
        graph_type="nonlinear",
        equation="custom",
        custom_equation=CUSTOM_LINE,
        initial_values={"a": 0.0, "b": 1.0},
        interpolation_y=[7.0],
    )
    assert params.interpolation_y == [7.0]


def test_nonlinear_custom_graph_validates_options() -> None:
    valid = XyGraphParams(
        graph_type="nonlinear",
        equation="custom",
        custom_equation=CUSTOM_LINE,
        initial_values={"b": 1.0},
        fixed_values={"a": 2.0},
    )
    assert valid.custom_equation is not None
    for params in (
        {"graph_type": "nonlinear", "equation": "custom", "initial_values": {"a": 0.0, "b": 1.0}},
        {
            "graph_type": "nonlinear",
            "equation": "custom",
            "custom_equation": CUSTOM_LINE,
        },
        {
            "graph_type": "nonlinear",
            "equation": "linear",
            "custom_equation": CUSTOM_LINE,
        },
        {
            "graph_type": "line",
            "equation": "custom",
            "custom_equation": CUSTOM_LINE,
            "initial_values": {"a": 0.0, "b": 1.0},
        },
        {
            "graph_type": "nonlinear",
            "equation": "custom",
            "custom_equation": {"expression": "a + gamma(X)", "parameters": ["a"]},
            "initial_values": {"a": 1.0},
        },
    ):
        with pytest.raises(ValidationError):
            XyGraphParams(**params)  # type: ignore[arg-type]


def test_global_nonlinear_graph_draws_interpolations_with_series_style() -> None:
    style = XyGraphStyle(
        series_styles=[
            {"color": "#aa0000", "point_shape": "square"},
            {"color": "#00aa00", "point_shape": "diamond"},
        ]
    )
    result = run_xy(
        [("X", "x"), ("Y1", "y"), ("Y2", "y")],
        [
            ["1", "5", "8"],
            ["2", "8", "11"],
            ["3", "11", "14"],
            ["4", "14", ""],
            ["5", "17", "20"],
        ],
        graph_type="nonlinear",
        equation="linear",
        shared_parameters=["Slope"],
        interpolation_y=[10.0],
        style=style,
    )
    assert result.params.interpolation_y == [10.0]
    assert [trace.get("name") for trace in result.figure.data] == [
        None,
        "95% prediction band: Y1",
        None,
        "95% confidence band: Y1",
        "Fitted Y1: straight line",
        "Y1",
        "Interpolated Y1: Y = 10",
        None,
        "95% prediction band: Y2",
        None,
        "95% confidence band: Y2",
        "Fitted Y2: straight line",
        "Y2",
        "Interpolated Y2: Y = 10",
        "Y1: standardized residuals",
        "Y2: standardized residuals",
    ]
    first = result.figure.data[6]
    second = result.figure.data[13]
    assert first["marker"] == {"color": "#aa0000", "size": 9.0, "symbol": "x"}
    assert second["marker"] == {"color": "#00aa00", "size": 9.0, "symbol": "x"}
    assert first["error_x"]["color"] == "#aa0000"
    assert second["error_x"]["color"] == "#00aa00"
    assert first["y"] == [10.0]
    assert second["y"] == [10.0]
    json.dumps(result.model_dump(), allow_nan=False)


def test_global_nonlinear_graph_draws_curve_and_points_for_each_y() -> None:
    result = run_xy(
        [("X", "x"), ("Y1", "y"), ("Y2", "y")],
        [
            ["1", "5", "8"],
            ["2", "8", "11"],
            ["3", "11", "14"],
            ["4", "14", ""],
            ["5", "17", "20"],
        ],
        graph_type="nonlinear",
        equation="linear",
        shared_parameters=["Slope"],
    )
    assert result.params.shared_parameters == ["Slope"]
    assert [
        (series.title, series.n, series.missing, series.non_numeric) for series in result.series
    ] == [
        ("Y1", 5, 0, 0),
        ("Y2", 4, 1, 0),
    ]
    assert [series.available for series in result.series] == [True, True]
    assert [trace.get("name") for trace in result.figure.data] == [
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
    (
        y1_prediction_lower,
        y1_prediction_upper,
        y1_lower,
        y1_upper,
        y1_curve,
        y1_points,
        y2_prediction_lower,
        y2_prediction_upper,
        y2_lower,
        y2_upper,
        y2_curve,
        y2_points,
        y1_residuals,
        y2_residuals,
    ) = result.figure.data
    assert y1_curve["mode"] == "lines"
    assert y2_curve["mode"] == "lines"
    assert len(y1_curve["x"]) == 100
    assert len(y2_curve["x"]) == 100
    assert y1_curve["x"][0] == 1.0
    assert y1_curve["x"][-1] == 5.0
    assert y1_curve["line"] == {"color": "#2f6f9f", "width": 2.0}
    assert all(
        low <= fit <= high
        for low, fit, high in zip(y1_lower["y"], y1_curve["y"], y1_upper["y"], strict=True)
    )
    assert all(
        low <= fit <= high
        for low, fit, high in zip(y2_lower["y"], y2_curve["y"], y2_upper["y"], strict=True)
    )
    assert all(
        pred_low <= low <= fit <= high <= pred_high
        for pred_low, low, fit, high, pred_high in zip(
            y1_prediction_lower["y"],
            y1_lower["y"],
            y1_curve["y"],
            y1_upper["y"],
            y1_prediction_upper["y"],
            strict=True,
        )
    )
    assert all(
        pred_low <= low <= fit <= high <= pred_high
        for pred_low, low, fit, high, pred_high in zip(
            y2_prediction_lower["y"],
            y2_lower["y"],
            y2_curve["y"],
            y2_upper["y"],
            y2_prediction_upper["y"],
            strict=True,
        )
    )
    assert y1_points["x"] == [1.0, 2.0, 3.0, 4.0, 5.0]
    assert y1_points["y"] == [5.0, 8.0, 11.0, 14.0, 17.0]
    assert y2_points["x"] == [1.0, 2.0, 3.0, 5.0]
    assert y2_points["y"] == [8.0, 11.0, 14.0, 20.0]
    assert y1_points["mode"] == "markers"
    assert y2_points["mode"] == "markers"
    assert y1_residuals["x"] == [1.0, 2.0, 3.0, 4.0, 5.0]
    assert y2_residuals["x"] == [1.0, 2.0, 3.0, 5.0]
    assert len(y1_residuals["y"]) == 5
    assert len(y2_residuals["y"]) == 4
    assert result.figure.layout["showlegend"] is True
    assert result.figure.layout["template"] == {}
    assert result.figure.layout["yaxis2"]["title"]["text"] == "Standardized residual: Y1"
    assert result.figure.layout["yaxis3"]["title"]["text"] == "Standardized residual: Y2"
    assert result.figure.layout["xaxis3"]["title"]["text"] == "X"
    json.dumps(result.model_dump(), allow_nan=False)

    failed = run_xy(
        [("X", "x"), ("Y1", "y"), ("Y2", "y")],
        [["1", "2", ""], ["2", "3", ""], ["3", "4", ""]],
        graph_type="nonlinear",
        equation="linear",
        shared_parameters=["Slope"],
    )
    assert [series.available for series in failed.series] == [False, False]
    assert all(
        series.note and "at least one valid X-Y pair" in series.note for series in failed.series
    )
    assert failed.figure.data == []
    assert failed.notes == ["No series could be plotted for this graph."]

    active = run_xy(
        [("X", "x"), ("Y1", "y"), ("Y2", "y")],
        [["1", "5", "8"], ["2", "8", "11"], ["3", "11", "14"]],
        graph_type="nonlinear",
        equation="linear",
        shared_parameters=["Slope"],
        initial_values={"Intercept": 2.0, "Slope": 11.0},
        bounds={"Slope": {"lower": 10.0}},
    )
    assert active.series[0].available is True
    assert active.notes
    assert "lower bound" in " ".join(active.notes)

    with pytest.raises(GraphInputError, match="at least two Y columns"):
        run_xy(
            [("X", "x"), ("Y", "y")],
            [["1", "2"], ["2", "5"], ["3", "8"]],
            graph_type="nonlinear",
            equation="linear",
            shared_parameters=["Slope"],
        )


def test_global_nonlinear_graph_uses_per_series_styles() -> None:
    style = XyGraphStyle(
        series_styles=[
            {"color": "#aa0000", "point_shape": "square"},
            {"color": "#00aa00", "point_shape": "diamond"},
        ]
    )
    result = run_xy(
        [("X", "x"), ("Y1", "y"), ("Y2", "y")],
        [
            ["1", "5", "8"],
            ["2", "8", "11"],
            ["3", "11", "14"],
            ["4", "14", ""],
            ["5", "17", "20"],
        ],
        graph_type="nonlinear",
        equation="linear",
        shared_parameters=["Slope"],
        style=style,
    )
    traces = result.figure.data
    assert traces[1]["fillcolor"] == "rgba(170,0,0,0.12)"
    assert traces[3]["fillcolor"] == "rgba(170,0,0,0.28)"
    assert traces[4]["line"] == {"color": "#aa0000", "width": 2.0}
    assert traces[5]["marker"] == {
        "color": "#aa0000",
        "size": 9.0,
        "symbol": "square",
    }
    assert traces[12]["marker"] == {
        "color": "#aa0000",
        "size": 9.0,
        "symbol": "square",
    }
    assert traces[7]["fillcolor"] == "rgba(0,170,0,0.12)"
    assert traces[9]["fillcolor"] == "rgba(0,170,0,0.28)"
    assert traces[10]["line"]["color"] == "#00aa00"
    assert traces[11]["marker"]["symbol"] == "diamond"
    assert traces[13]["marker"]["color"] == "#00aa00"
    assert traces[13]["marker"]["symbol"] == "diamond"
    json.dumps(result.model_dump(), allow_nan=False)


def test_invalid_inputs_and_params_are_rejected() -> None:
    with pytest.raises(GraphInputError, match="XY graphs are supported for XY tables"):
        compute_xy_graph(
            XyGraphInput(
                table_id=1,
                table_name="Column",
                kind="column",
                columns=[GraphColumnSpec(title="X", role="x")],
                rows=[],
            ),
            XyGraphParams(),
        )
    with pytest.raises(GraphInputError, match="no columns"):
        compute_xy_graph(
            XyGraphInput(
                table_id=1,
                table_name="XY",
                kind="xy",
                columns=[],
                rows=[],
            ),
            XyGraphParams(),
        )
    with pytest.raises(GraphInputError, match="only allow x and y"):
        compute_xy_graph(
            XyGraphInput(
                table_id=1,
                table_name="XY",
                kind="xy",
                columns=[GraphColumnSpec(title="Bad", role="value")],
                rows=[],
            ),
            XyGraphParams(),
        )
    with pytest.raises(GraphInputError, match="has 0"):
        run_xy([("Y", "y")], [["1"]])
    with pytest.raises(GraphInputError, match="has 2"):
        run_xy([("X1", "x"), ("X2", "x"), ("Y", "y")], [["1", "2", "3"]])
    with pytest.raises(GraphInputError, match="at least one Y column"):
        run_xy([("X", "x")], [["1"]])

    for params in (
        {"graph_type": "bar"},
        {"confidence_level": 1.0},
        {"style": {"line_width": 0.1}},
        {"style": {"color": "red"}},
        {"style": {"point_size": 100}},
        {"style": {"series_styles": [{"color": "red", "point_shape": "circle"}]}},
        {"style": {"series_styles": [{"color": "#aa0000", "point_shape": "star"}]}},
        {"style": {"series_styles": [{"color": "#aa0000", "point_shape": "circle"}] * 51}},
        {"graph_type": "nonlinear", "equation": "linear", "fixed_values": {"Bad": 1.0}},
        {
            "graph_type": "nonlinear",
            "equation": "linear",
            "bounds": {"Slope": {"lower": 2.0, "upper": 1.0}},
        },
        {"graph_type": "line", "fixed_values": {"Slope": 1.0}},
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
        {"graph_type": "line", "shared_parameters": ["Slope"]},
        {"graph_type": "line", "weight_by": "inverse_y"},
        {"graph_type": "nonlinear", "equation": "linear", "weight_by": "bad"},
        {"graph_type": "line", "interpolation_y": [1.0]},
        {"graph_type": "nonlinear", "equation": "linear", "interpolation_y": [1.0] * 21},
        {"graph_type": "nonlinear", "equation": "linear", "interpolation_y": ["a"]},
    ):
        with pytest.raises(ValidationError):
            XyGraphParams(**params)  # type: ignore[arg-type]


def test_extreme_finite_values_are_json_safe() -> None:
    rows = [["1e308", "1e307"], ["-1e308", "-1e307"], ["0", "0"]]
    for graph_type in ("scatter", "line"):
        result = run_xy([("X", "x"), ("Y", "y")], rows, graph_type=graph_type)
        trace = result.figure.data[0]
        assert all(value is None or abs(value) <= 1e308 for value in [*trace["x"], *trace["y"]])
        json.dumps(result.model_dump(), allow_nan=False)
        json.dumps(result.figure.model_dump(), allow_nan=False)


@settings(max_examples=20, deadline=None)
@given(
    points=st.lists(
        st.tuples(
            st.floats(min_value=-1e6, max_value=1e6, allow_nan=False, allow_infinity=False),
            st.floats(min_value=-1e6, max_value=1e6, allow_nan=False, allow_infinity=False),
        ),
        min_size=1,
        max_size=20,
    )
)
def test_xy_outputs_are_json_safe_and_keep_row_order(points: list[tuple[float, float]]) -> None:
    rows = [[str(x), str(y)] for x, y in points]
    for graph_type in ("scatter", "line"):
        result = run_xy([("X", "x"), ("Y", "y")], rows, graph_type=graph_type)
        json.dumps(result.model_dump(), allow_nan=False)
        trace = result.figure.data[0]
        assert trace["x"] == pytest.approx([x for x, _ in points])
        assert trace["y"] == pytest.approx([y for _, y in points])


def test_xy_regression_refit_multiple_rounds(monkeypatch) -> None:
    import app.graphs.xy_figures as xy_figures
    from app.stats.simple_linear_regression_models import (
        InfluenceDiagnostics,
        InfluencePoint,
    )

    real_compute = xy_figures.compute_influence_diagnostics
    call_count = {"n": 0}

    def fake_compute(fit, xs, reg_note):
        call_count["n"] += 1
        if call_count["n"] == 1:
            return real_compute(fit, xs, reg_note)
        if call_count["n"] == 2:
            n = len(xs)
            return InfluenceDiagnostics(
                available=True,
                points=[
                    InfluencePoint(
                        standardized_residual=3.0 if i == 1 else 0.1,
                        leverage=0.2,
                        cooks_distance=1.0 if i == 1 else 0.1,
                        standardized_residual_flagged=(i == 1),
                        cooks_distance_flagged=False,
                        leverage_flagged=False,
                    )
                    for i in range(1, n + 1)
                ],
                standardized_residual_threshold=2.0,
                cooks_distance_threshold=1.0,
                leverage_threshold=0.5,
                note="fake",
            )
        n = len(xs)
        return InfluenceDiagnostics(
            available=True,
            points=[
                InfluencePoint(
                    standardized_residual=0.1,
                    leverage=0.2,
                    cooks_distance=0.1,
                    standardized_residual_flagged=False,
                    cooks_distance_flagged=False,
                    leverage_flagged=False,
                )
                for _ in range(n)
            ],
            standardized_residual_threshold=2.0,
            cooks_distance_threshold=1.0,
            leverage_threshold=0.5,
            note="fake",
        )

    monkeypatch.setattr(
        xy_figures, "compute_influence_diagnostics", fake_compute
    )

    rows = [["1", "2"], ["2", "4"], ["3", "5"], ["4", "7"], ["5", "8"], ["6", "100"]]
    result = run_xy(
        [("X", "x"), ("Y", "y")],
        rows,
        graph_type="regression",
        refit_omitting_flagged=True,
        refit_max_rounds=2,
    )
    assert any("completed in 2 round" in note for note in result.notes)
    assert any("Refit omitting flagged points" in note for note in result.notes)


def test_xy_regression_refit_round_cap(monkeypatch) -> None:
    import app.graphs.xy_figures as xy_figures
    from app.stats.simple_linear_regression_models import (
        InfluenceDiagnostics,
        InfluencePoint,
    )

    real_compute = xy_figures.compute_influence_diagnostics
    call_count = {"n": 0}

    def fake_compute(fit, xs, reg_note):
        call_count["n"] += 1
        if call_count["n"] == 1:
            return real_compute(fit, xs, reg_note)
        n = len(xs)
        return InfluenceDiagnostics(
            available=True,
            points=[
                InfluencePoint(
                    standardized_residual=3.0 if i == 1 else 0.1,
                    leverage=0.2,
                    cooks_distance=1.0 if i == 1 else 0.1,
                    standardized_residual_flagged=(i == 1),
                    cooks_distance_flagged=False,
                    leverage_flagged=False,
                )
                for i in range(1, n + 1)
            ],
            standardized_residual_threshold=2.0,
            cooks_distance_threshold=1.0,
            leverage_threshold=0.5,
            note="fake",
        )

    monkeypatch.setattr(
        xy_figures, "compute_influence_diagnostics", fake_compute
    )

    rows = [["1", "2"], ["2", "4"], ["3", "5"], ["4", "7"], ["5", "8"], ["6", "100"]]
    result = run_xy(
        [("X", "x"), ("Y", "y")],
        rows,
        graph_type="regression",
        refit_omitting_flagged=True,
        refit_max_rounds=1,
    )
    assert any("reaching the round cap of 1" in note for note in result.notes)
