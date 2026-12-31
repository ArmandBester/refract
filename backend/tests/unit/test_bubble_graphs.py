from __future__ import annotations

import json

import pytest
from pydantic import ValidationError
from scipy import stats
from scipy.stats import linregress

from app.graphs.bubble import compute_bubble_graph
from app.graphs.bubble_models import BubbleGraphInput, BubbleGraphParams, BubbleGraphStyle
from app.graphs.models import GraphColumnSpec, GraphInputError


def _input(rows=None, columns=None, kind="multiple_variables"):
    if columns is None:
        columns = [
            GraphColumnSpec(title="X", role="value", group=None),
            GraphColumnSpec(title="Y", role="value", group=None),
            GraphColumnSpec(title="Size", role="value", group=None),
            GraphColumnSpec(title="Color", role="value", group=None),
        ]
    if rows is None:
        rows = [
            ["1", "2", "3", "4"],
            ["2", "4", "6", "5"],
            ["3", "6", "9", "6"],
            ["4", "8", "12", "7"],
        ]
    return BubbleGraphInput(
        table_id=1,
        table_name="Bubble table",
        kind=kind,
        columns=columns,
        rows=rows,
    )


def test_bubble_graph_draws_markers() -> None:
    data = _input()
    params = BubbleGraphParams(
        x_column=0,
        y_column=1,
        size_column=2,
        color_column=3,
        style=BubbleGraphStyle(
            color="#aa3300",
            title="<Bubble>",
            x_axis_title="X axis",
            y_axis_title="Y axis",
            point_shape="diamond",
        ),
    )
    result = compute_bubble_graph(data, params)
    assert result.params == params
    assert result.x_column_title == "X"
    assert result.y_column_title == "Y"
    assert len(result.figure.data) == 2
    trace = result.figure.data[0]
    assert trace["mode"] == "markers"
    assert trace["x"] == [1.0, 2.0, 3.0, 4.0]
    assert trace["y"] == [2.0, 4.0, 6.0, 8.0]
    assert trace["marker"]["symbol"] == "diamond"
    assert trace["marker"]["opacity"] == 0.7
    assert trace["marker"]["line"] == {"width": 0.5, "color": "#ffffff"}
    assert trace["marker"]["size"] == pytest.approx([27.0, 36.5269, 43.8372, 50.0], abs=1e-3)
    assert result.figure.layout["title"]["text"] == "&lt;Bubble&gt;"
    assert result.figure.layout["xaxis"]["title"]["text"] == "X axis"
    assert result.figure.layout["yaxis"]["title"]["text"] == "Y axis"
    assert result.figure.layout["xaxis"]["type"] == "linear"
    assert result.figure.layout["yaxis"]["type"] == "linear"
    assert "shapes" not in result.figure.layout
    legend = result.figure.data[1]
    assert legend["mode"] == "markers+text"
    assert legend["xaxis"] == "x2"
    assert legend["yaxis"] == "y2"
    assert legend["text"] == ["3", "9", "12"]
    assert legend["marker"]["size"] == pytest.approx([27.0, 43.8372, 50.0], abs=1e-3)
    assert legend["marker"]["opacity"] == 0.7
    assert legend["marker"]["line"] == {"width": 0.5, "color": "#ffffff"}
    assert result.figure.layout["xaxis2"]["visible"] is False
    assert result.figure.layout["yaxis2"]["visible"] is False
    assert result.figure.layout["annotations"][0]["text"] == "Size"
    json.dumps(result.model_dump(), allow_nan=False)


def test_bubble_graph_skips_missing_and_reports_notes() -> None:
    rows = [
        ["1", "2", "3", "4"],
        [None, "4", "6", "5"],
        ["3", "bad", "9", "6"],
        ["4", "8", "-1", "7"],
    ]
    data = _input(rows=rows)
    result = compute_bubble_graph(data, BubbleGraphParams(x_column=0, y_column=1, size_column=2))
    assert len(result.figure.data) == 2
    assert len(result.figure.data[0]["x"]) == 1
    assert any("missing" in note.lower() for note in result.notes)
    assert any("non-numeric" in note.lower() for note in result.notes)
    assert any("negative size" in note.lower() for note in result.notes)


def test_bubble_graph_categorical_color() -> None:
    rows = [
        ["1", "2", "3", "red"],
        ["2", "4", "6", "blue"],
        ["3", "6", "9", "red"],
    ]
    data = _input(rows=rows)
    result = compute_bubble_graph(
        data,
        BubbleGraphParams(
            x_column=0,
            y_column=1,
            color_column=3,
            style=BubbleGraphStyle(point_shape="square"),
        ),
    )
    assert len(result.figure.data) == 2
    assert result.figure.layout["showlegend"] is True
    traces = {trace["name"]: trace for trace in result.figure.data}
    assert set(traces) == {"red", "blue"}
    assert traces["red"]["x"] == [1.0, 3.0]
    assert traces["blue"]["x"] == [2.0]
    assert traces["red"]["marker"]["color"] == "#2f6f9f"
    assert traces["blue"]["marker"]["color"] == "#c0504d"
    assert traces["red"]["marker"]["symbol"] == "square"
    assert traces["blue"]["marker"]["symbol"] == "square"
    assert "colorscale" not in traces["red"]["marker"]


def test_bubble_graph_custom_category_order_and_colors() -> None:
    rows = [
        ["1", "2", "3", "blue"],
        ["2", "4", "6", "red"],
        ["3", "6", "9", "green"],
    ]
    data = _input(rows=rows)
    result = compute_bubble_graph(
        data,
        BubbleGraphParams(
            x_column=0,
            y_column=1,
            color_column=3,
            category_order=["red", "green", "missing"],
            category_colors={"green": "#112233", "missing": "#445566"},
        ),
    )
    traces = result.figure.data
    assert [trace["name"] for trace in traces] == ["red", "green", "blue"]
    by_name = {trace["name"]: trace for trace in traces}
    assert by_name["red"]["marker"]["color"] == "#2f6f9f"
    assert by_name["green"]["marker"]["color"] == "#112233"
    assert by_name["blue"]["marker"]["color"] == "#7f9db9"
    assert result.figure.layout["showlegend"] is True


def test_bubble_graph_explicit_color_column_type() -> None:
    numeric_rows = [
        ["1", "2", "3", "10"],
        ["2", "4", "6", "20"],
        ["3", "6", "9", "30"],
    ]
    numeric_data = _input(rows=numeric_rows)
    categorical = compute_bubble_graph(
        numeric_data,
        BubbleGraphParams(
            x_column=0,
            y_column=1,
            color_column=3,
            color_column_type="categorical",
        ),
    )
    assert categorical.figure.layout["showlegend"] is True
    assert [trace["name"] for trace in categorical.figure.data] == ["10", "20", "30"]
    assert "colorscale" not in categorical.figure.data[0]["marker"]

    text_rows = [
        ["1", "2", "3", "red"],
        ["2", "4", "6", "blue"],
        ["3", "6", "9", "red"],
    ]
    text_data = _input(rows=text_rows)
    numeric = compute_bubble_graph(
        text_data,
        BubbleGraphParams(
            x_column=0,
            y_column=1,
            color_column=3,
            color_column_type="numeric",
        ),
    )
    assert numeric.figure.data == []
    assert any("non-numeric" in note for note in numeric.notes)
    assert any("No rows could be plotted" in note for note in numeric.notes)


def test_bubble_graph_numeric_color_uses_colorscale() -> None:
    data = _input()
    result = compute_bubble_graph(data, BubbleGraphParams(x_column=0, y_column=1, color_column=3))
    marker = result.figure.data[0]["marker"]
    assert marker["colorscale"][0][1] == "#440154"
    assert marker["colorscale"][-1][1] == "#fde725"
    assert marker["colorbar"]["title"]["text"] == "Color"
    assert marker["showscale"] is True
    assert "cmin" not in marker
    assert "cmax" not in marker


def test_bubble_graph_color_scale_options() -> None:
    data = _input()
    params = BubbleGraphParams(
        x_column=0,
        y_column=1,
        color_column=3,
        color_palette="plasma",
        color_min=-2.0,
        color_max=10.0,
        colorbar_title="<Signal>",
    )
    result = compute_bubble_graph(data, params)
    marker = result.figure.data[0]["marker"]
    assert result.params == params
    assert marker["colorscale"][0][1] == "#0d0887"
    assert marker["colorscale"][-1][1] == "#f0f921"
    assert marker["cmin"] == -2.0
    assert marker["cmax"] == 10.0
    assert marker["colorbar"]["title"]["text"] == "&lt;Signal&gt;"


def test_bubble_graph_color_midpoint_sets_cmid() -> None:
    data = _input()
    params = BubbleGraphParams(
        x_column=0,
        y_column=1,
        color_column=3,
        color_palette="rdbu",
        color_min=-2.0,
        color_max=10.0,
        color_midpoint=4.0,
    )
    result = compute_bubble_graph(data, params)
    marker = result.figure.data[0]["marker"]
    assert marker["cmid"] == 4.0
    assert marker["colorscale"][0][1] != marker["colorscale"][-1][1]


def test_bubble_graph_color_midpoint_ignored_for_non_numeric_color() -> None:
    data = _input()
    params = BubbleGraphParams(
        x_column=0,
        y_column=1,
        color_column=3,
        color_column_type="categorical",
        color_midpoint=4.0,
    )
    result = compute_bubble_graph(data, params)
    assert any("Color midpoint applies only" in note for note in result.notes)


def test_bubble_graph_validation() -> None:
    with pytest.raises(GraphInputError, match="Multiple variables"):
        compute_bubble_graph(_input(kind="column"), BubbleGraphParams())
    with pytest.raises(GraphInputError, match="out of range"):
        compute_bubble_graph(_input(), BubbleGraphParams(x_column=99, y_column=1))
    with pytest.raises(ValidationError):
        BubbleGraphParams(x_column=0, y_column=0)
    with pytest.raises(ValidationError, match="Set both color_min and color_max"):
        BubbleGraphParams(color_min=0)
    with pytest.raises(ValidationError, match="minimum must be less than maximum"):
        BubbleGraphParams(color_min=5, color_max=5)
    with pytest.raises(ValidationError):
        BubbleGraphParams(color_palette="rainbow")
    with pytest.raises(ValidationError, match="Color midpoint must be a finite number"):
        BubbleGraphParams(color_midpoint=float("inf"))
    with pytest.raises(ValidationError, match="Color midpoint must be between"):
        BubbleGraphParams(color_min=0, color_max=10, color_midpoint=10)
    with pytest.raises(ValidationError):
        BubbleGraphParams(trend_line_confidence_level=0.0)
    with pytest.raises(ValidationError):
        BubbleGraphParams(trend_line_confidence_level=1.0)
    with pytest.raises(ValidationError):
        BubbleGraphParams(trend_line_confidence_level=float("nan"))
    with pytest.raises(ValidationError):
        BubbleGraphParams(color_column_type="text")
    with pytest.raises(ValidationError):
        BubbleGraphParams(colorbar_title="x" * 201)
    with pytest.raises(ValidationError, match="Minimum bubble size must be less"):
        BubbleGraphParams(bubble_min_size=20, bubble_max_size=20)
    with pytest.raises(ValidationError, match="Category order entries must not be blank"):
        BubbleGraphParams(category_order=["red", ""])
    with pytest.raises(ValidationError, match="Category order entries must be unique"):
        BubbleGraphParams(category_order=["red", "red"])
    with pytest.raises(ValidationError, match="Category color names must not be blank"):
        BubbleGraphParams(category_colors={"": "#112233"})
    with pytest.raises(ValidationError):
        BubbleGraphParams(category_colors={"red": "red"})
    with pytest.raises(ValidationError, match="positive on a log scale"):
        BubbleGraphParams(y_axis_scale="log", y_reference_lines=[0])
    with pytest.raises(ValidationError, match="must be unique"):
        BubbleGraphParams(x_reference_lines=[1, 1])
    with pytest.raises(ValidationError, match="must be finite numbers"):
        BubbleGraphParams(x_reference_lines=[float("nan")])
    with pytest.raises(ValidationError, match="Set both X axis range values"):
        BubbleGraphParams(x_axis_min=0)
    with pytest.raises(ValidationError, match="Set both Y axis range values"):
        BubbleGraphParams(y_axis_max=5)
    with pytest.raises(ValidationError, match="X axis minimum must be less"):
        BubbleGraphParams(x_axis_min=2, x_axis_max=1)
    with pytest.raises(ValidationError, match="Y axis range values must be finite"):
        BubbleGraphParams(y_axis_min=float("nan"), y_axis_max=1)
    with pytest.raises(ValidationError, match="positive on a log scale"):
        BubbleGraphParams(x_axis_scale="log", x_axis_min=0, x_axis_max=10)
    with pytest.raises(ValidationError):
        BubbleGraphParams(bubble_opacity=1.1)
    with pytest.raises(ValidationError):
        BubbleGraphParams(bubble_outline_color="white")
    with pytest.raises(ValidationError):
        BubbleGraphParams(bubble_outline_width=10.5)
    with pytest.raises(ValidationError):
        BubbleGraphParams(bubble_min_size=-1)
    with pytest.raises(ValidationError):
        BubbleGraphParams(bubble_max_size=201)
    with pytest.raises(ValidationError, match="Set both size_range_min"):
        BubbleGraphParams(size_range_max=10)
    with pytest.raises(ValidationError, match="zero or greater"):
        BubbleGraphParams(size_range_min=-1, size_range_max=10)
    with pytest.raises(ValidationError, match="Size range minimum must be less"):
        BubbleGraphParams(size_range_min=5, size_range_max=5)
    with pytest.raises(ValidationError):
        BubbleGraphParams(label_overlap_mode="dodge")
    with pytest.raises(ValidationError):
        BubbleGraphParams(size_legend_position="middle")
    with pytest.raises(ValidationError, match="require label_column"):
        BubbleGraphParams(label_source="column")
    with pytest.raises(ValidationError, match="only used when"):
        BubbleGraphParams(label_column=2)
    with pytest.raises(ValidationError, match="must be distinct"):
        BubbleGraphParams(label_source="column", label_column=0)
    with pytest.raises(GraphInputError, match="Label column index 99 is out of range"):
        compute_bubble_graph(
            _input(),
            BubbleGraphParams(label_source="column", label_column=99),
        )


def test_bubble_graph_empty_result() -> None:
    rows = [["bad", "2", "3", "4"], ["1", None, "3", "4"]]
    data = _input(rows=rows)
    result = compute_bubble_graph(data, BubbleGraphParams(x_column=0, y_column=1))
    assert result.figure.data == []
    assert any("No rows could be plotted" in note for note in result.notes)


def test_bubble_graph_no_size_column() -> None:
    data = _input()
    result = compute_bubble_graph(data, BubbleGraphParams(x_column=0, y_column=1))
    assert len(result.figure.data[0]["x"]) == 4
    assert len(result.figure.data[0]["marker"]["size"]) == 4
    assert "customdata" not in result.figure.data[0]
    assert len(result.figure.data) == 1
    assert "xaxis2" not in result.figure.layout


def test_bubble_graph_size_legend_can_be_hidden() -> None:
    data = _input()
    result = compute_bubble_graph(
        data,
        BubbleGraphParams(x_column=0, y_column=1, size_column=2, show_size_legend=False),
    )
    assert len(result.figure.data) == 1
    assert "legend2" not in result.figure.layout


def test_bubble_graph_size_legend_reference_values() -> None:
    rows = [
        ["1", "2", "1", "4"],
        ["2", "4", "5", "5"],
        ["3", "6", "5", "6"],
        ["4", "8", "10", "7"],
    ]
    data = _input(rows=rows)
    result = compute_bubble_graph(data, BubbleGraphParams(x_column=0, y_column=1, size_column=2))
    legend = result.figure.data[1]
    assert legend["text"] == ["1", "5", "10"]
    assert legend["marker"]["size"] == pytest.approx([18.5465, 36.5269, 50.0], abs=1e-3)


def test_bubble_graph_skips_zero_size_with_note() -> None:
    rows = [
        ["1", "2", "0", "4"],
        ["2", "4", "3", "5"],
        ["3", "6", "0", "6"],
        ["4", "8", "6", "7"],
    ]
    data = _input(rows=rows)
    result = compute_bubble_graph(data, BubbleGraphParams(x_column=0, y_column=1, size_column=2))
    trace = result.figure.data[0]
    assert trace["x"] == [2.0, 4.0]
    assert trace["marker"]["size"] == pytest.approx([36.5269, 50.0], abs=1e-3)
    assert any("2 row(s) were skipped because of zero size values" in note for note in result.notes)


def test_bubble_graph_log_axes_and_reference_lines() -> None:
    data = _input()
    result = compute_bubble_graph(
        data,
        BubbleGraphParams(
            x_column=0,
            y_column=1,
            x_axis_scale="log",
            y_axis_scale="log",
            x_reference_lines=[2.5],
            y_reference_lines=[4.0],
        ),
    )
    layout = result.figure.layout
    assert layout["xaxis"]["type"] == "log"
    assert layout["yaxis"]["type"] == "log"
    shapes = layout["shapes"]
    assert len(shapes) == 2
    assert shapes[0]["xref"] == "x"
    assert shapes[0]["x0"] == 2.5
    assert shapes[0]["x1"] == 2.5
    assert shapes[0]["line"]["dash"] == "dash"
    assert shapes[1]["yref"] == "y"
    assert shapes[1]["y0"] == 4.0
    assert shapes[1]["y1"] == 4.0
    assert [item["text"] for item in layout["annotations"]] == ["2.5", "4"]


def test_bubble_graph_axis_ranges() -> None:
    data = _input()
    result = compute_bubble_graph(
        data,
        BubbleGraphParams(
            x_column=0,
            y_column=1,
            x_axis_min=-1.0,
            x_axis_max=10.0,
            y_axis_min=0.0,
            y_axis_max=5.0,
        ),
    )
    layout = result.figure.layout
    assert layout["xaxis"]["range"] == [-1.0, 10.0]
    assert layout["yaxis"]["range"] == [0.0, 5.0]
    defaults = compute_bubble_graph(data, BubbleGraphParams(x_column=0, y_column=1)).figure.layout
    assert "range" not in defaults["xaxis"]
    assert "range" not in defaults["yaxis"]


def test_bubble_graph_log_axes_skip_nonpositive_rows() -> None:
    rows = [
        ["0", "2", "3", "4"],
        ["1", "0", "3", "4"],
        ["2", "4", "3", "4"],
    ]
    data = _input(rows=rows)
    result = compute_bubble_graph(
        data,
        BubbleGraphParams(x_column=0, y_column=1, x_axis_scale="log", y_axis_scale="log"),
    )
    assert result.figure.data[0]["x"] == [2.0]
    assert result.figure.data[0]["y"] == [4.0]
    assert any("log axes require positive values" in note for note in result.notes)


def test_bubble_graph_bubble_opacity_and_outline() -> None:
    data = _input()
    result = compute_bubble_graph(
        data,
        BubbleGraphParams(
            x_column=0,
            y_column=1,
            size_column=2,
            bubble_opacity=0.35,
            bubble_outline_color="#112233",
            bubble_outline_width=2.5,
        ),
    )
    trace = result.figure.data[0]
    legend = result.figure.data[1]
    assert trace["marker"]["opacity"] == 0.35
    assert trace["marker"]["line"] == {"width": 2.5, "color": "#112233"}
    assert legend["marker"]["opacity"] == 0.35
    assert legend["marker"]["line"] == {"width": 2.5, "color": "#112233"}


def test_bubble_graph_custom_size_scale() -> None:
    rows = [
        ["1", "2", "1", "4"],
        ["2", "4", "4", "5"],
        ["3", "6", "9", "6"],
        ["4", "8", "16", "7"],
        ["5", "10", "49", "8"],
    ]
    data = _input(rows=rows)
    result = compute_bubble_graph(
        data,
        BubbleGraphParams(
            x_column=0,
            y_column=1,
            size_column=2,
            bubble_min_size=10.0,
            bubble_max_size=30.0,
            size_range_min=0.0,
            size_range_max=36.0,
        ),
    )
    trace = result.figure.data[0]
    assert trace["marker"]["size"] == pytest.approx(
        [13.3333, 16.6667, 20.0, 23.3333, 30.0], abs=1e-3
    )


def test_bubble_graph_size_legend_with_numeric_color() -> None:
    data = _input()
    result = compute_bubble_graph(
        data,
        BubbleGraphParams(x_column=0, y_column=1, size_column=2, color_column=3),
    )
    trace = result.figure.data[0]
    assert trace["marker"]["showscale"] is True
    assert "x" not in trace["marker"]["colorbar"]
    legend = result.figure.data[1]
    assert legend["xaxis"] == "x2"
    assert result.figure.layout["xaxis"]["domain"] == [0.18, 1.0]
    assert result.figure.layout["xaxis2"]["domain"] == [0.0, 0.16]
    assert result.figure.layout["yaxis2"]["domain"] == [0.62, 0.95]


def test_bubble_graph_size_legend_corner_positions() -> None:
    data = _input()
    bottom_right = compute_bubble_graph(
        data,
        BubbleGraphParams(
            x_column=0,
            y_column=1,
            size_column=2,
            size_legend_position="bottom_right",
        ),
    ).figure.layout
    assert bottom_right["xaxis"]["domain"] == [0.0, 0.82]
    assert bottom_right["xaxis2"]["domain"] == [0.84, 1.0]
    assert bottom_right["yaxis2"]["domain"] == [0.05, 0.38]
    bottom_left = compute_bubble_graph(
        data,
        BubbleGraphParams(
            x_column=0,
            y_column=1,
            size_column=2,
            size_legend_position="bottom_left",
        ),
    ).figure.layout
    assert bottom_left["xaxis"]["domain"] == [0.18, 1.0]
    assert bottom_left["xaxis2"]["domain"] == [0.0, 0.16]
    assert bottom_left["yaxis2"]["domain"] == [0.05, 0.38]


def test_bubble_graph_size_legend_right_corner_with_colorbar_moves_left() -> None:
    data = _input()
    result = compute_bubble_graph(
        data,
        BubbleGraphParams(
            x_column=0,
            y_column=1,
            size_column=2,
            color_column=3,
            size_legend_position="bottom_right",
        ),
    )
    layout = result.figure.layout
    assert layout["xaxis"]["domain"] == [0.18, 1.0]
    assert layout["xaxis2"]["domain"] == [0.0, 0.16]
    assert layout["yaxis2"]["domain"] == [0.05, 0.38]
    assert any("Size legend moved to the left margin" in note for note in result.notes)


def test_bubble_graph_top_size_legend_clears_categorical_color_legend() -> None:
    data = _input(
        rows=[
            ["1", "2", "3", "red"],
            ["2", "4", "6", "blue"],
            ["3", "6", "9", "green"],
        ]
    )
    top = compute_bubble_graph(
        data,
        BubbleGraphParams(
            x_column=0,
            y_column=1,
            size_column=2,
            color_column=3,
            size_legend_position="top_right",
        ),
    ).figure.layout
    assert top["showlegend"] is True
    assert top["xaxis2"]["domain"] == [0.84, 1.0]
    assert top["yaxis2"]["domain"] == pytest.approx([0.47, 0.80])
    bottom = compute_bubble_graph(
        data,
        BubbleGraphParams(
            x_column=0,
            y_column=1,
            size_column=2,
            color_column=3,
            size_legend_position="bottom_left",
        ),
    ).figure.layout
    assert bottom["showlegend"] is True
    assert bottom["yaxis2"]["domain"] == [0.05, 0.38]


def test_bubble_graph_labels_from_column() -> None:
    columns = [
        GraphColumnSpec(title="X", role="value", group=None),
        GraphColumnSpec(title="Y", role="value", group=None),
        GraphColumnSpec(title="Size", role="value", group=None),
        GraphColumnSpec(title="Color", role="value", group=None),
        GraphColumnSpec(title="Label", role="value", group=None),
    ]
    rows = [
        ["1", "2", "3", "4", "<A>"],
        ["2", "4", "6", "5", ""],
        ["3", "6", "9", "6", "C"],
    ]
    data = _input(rows=rows, columns=columns)
    result = compute_bubble_graph(
        data,
        BubbleGraphParams(
            x_column=0,
            y_column=1,
            size_column=2,
            color_column=3,
            label_source="column",
            label_column=4,
            label_position="right",
        ),
    )
    trace = result.figure.data[0]
    assert trace["mode"] == "markers+text"
    assert trace["text"] == ["&lt;A&gt;", "", "C"]
    assert trace["textposition"] == "middle right"
    assert trace["textfont"] == {"size": 14.0}
    assert trace["cliponaxis"] is False
    assert any("1 bubble(s) have no label" in note for note in result.notes)


def test_bubble_graph_stagger_labels_cycle_positions() -> None:
    columns = [
        GraphColumnSpec(title="X", role="value", group=None),
        GraphColumnSpec(title="Y", role="value", group=None),
        GraphColumnSpec(title="Color", role="value", group=None),
        GraphColumnSpec(title="Label", role="value", group=None),
    ]
    rows = [
        ["1", "2", "red", "A"],
        ["2", "4", "blue", "B"],
        ["3", "6", "red", "C"],
    ]
    data = _input(rows=rows, columns=columns)
    result = compute_bubble_graph(
        data,
        BubbleGraphParams(
            x_column=0,
            y_column=1,
            color_column=2,
            label_source="column",
            label_column=3,
            label_position="right",
            label_overlap_mode="stagger",
        ),
    )
    traces = {trace["name"]: trace for trace in result.figure.data}
    assert traces["red"]["textposition"] == ["middle right", "middle left"]
    assert traces["blue"]["textposition"] == "bottom center"


def test_bubble_graph_stagger_labels_on_single_trace() -> None:
    data = _input(rows=[["1", "2", "3", "4"], ["2", "4", "6", "5"], ["3", "6", "9", "6"]])
    result = compute_bubble_graph(
        data,
        BubbleGraphParams(
            x_column=0,
            y_column=1,
            label_source="row",
            label_overlap_mode="stagger",
        ),
    )
    trace = result.figure.data[0]
    assert trace["textposition"] == ["top center", "middle right", "bottom center"]


def test_bubble_graph_hide_overlap_mode_hides_labels() -> None:
    columns = [
        GraphColumnSpec(title="X", role="value", group=None),
        GraphColumnSpec(title="Y", role="value", group=None),
        GraphColumnSpec(title="Label", role="value", group=None),
    ]
    rows = [["1", "2", "A"], ["2", "4", ""]]
    data = _input(rows=rows, columns=columns)
    result = compute_bubble_graph(
        data,
        BubbleGraphParams(
            x_column=0,
            y_column=1,
            label_source="column",
            label_column=2,
            label_overlap_mode="hide",
        ),
    )
    trace = result.figure.data[0]
    assert trace["mode"] == "markers"
    assert "text" not in trace
    assert not any("have no label" in note for note in result.notes)


def test_bubble_graph_labels_follow_categorical_color_traces() -> None:
    columns = [
        GraphColumnSpec(title="X", role="value", group=None),
        GraphColumnSpec(title="Y", role="value", group=None),
        GraphColumnSpec(title="Color", role="value", group=None),
        GraphColumnSpec(title="Label", role="value", group=None),
    ]
    rows = [
        ["1", "2", "red", "A"],
        ["2", "4", "blue", "B"],
        ["3", "6", "red", "C"],
    ]
    data = _input(rows=rows, columns=columns)
    result = compute_bubble_graph(
        data,
        BubbleGraphParams(
            x_column=0,
            y_column=1,
            color_column=2,
            label_source="column",
            label_column=3,
        ),
    )
    traces = {trace["name"]: trace for trace in result.figure.data}
    assert traces["red"]["mode"] == "markers+text"
    assert traces["red"]["text"] == ["A", "C"]
    assert traces["blue"]["text"] == ["B"]
    assert traces["red"]["textposition"] == "top center"


def test_bubble_graph_row_and_case_labels_keep_source_row_numbers() -> None:
    rows = [
        ["1", "2", "3", "4"],
        [None, "4", "6", "5"],
        ["3", "6", "9", "6"],
    ]
    data = _input(rows=rows)
    row_result = compute_bubble_graph(
        data, BubbleGraphParams(x_column=0, y_column=1, label_source="row")
    )
    assert row_result.figure.data[0]["text"] == ["1", "3"]
    case_result = compute_bubble_graph(
        data, BubbleGraphParams(x_column=0, y_column=1, label_source="case")
    )
    assert case_result.figure.data[0]["text"] == ["Case 1", "Case 3"]


def test_bubble_graph_hover_details_numeric() -> None:
    data = _input()
    result = compute_bubble_graph(
        data, BubbleGraphParams(x_column=0, y_column=1, size_column=2, color_column=3)
    )
    trace = result.figure.data[0]
    assert "Size:" in trace["hovertemplate"]
    assert "Color:" in trace["hovertemplate"]
    assert trace["customdata"][0] == [3.0, 4.0]


def test_bubble_graph_hover_details_categorical() -> None:
    rows = [
        ["1", "2", "3", "red"],
        ["2", "4", "6", "blue"],
    ]
    data = _input(rows=rows)
    result = compute_bubble_graph(
        data, BubbleGraphParams(x_column=0, y_column=1, size_column=2, color_column=3)
    )
    trace = result.figure.data[0]
    assert "Color: %{customdata[1]}" in trace["hovertemplate"]
    assert trace["customdata"][0] == [3.0, "red"]


def test_bubble_graph_trend_line_off_by_default() -> None:
    result = compute_bubble_graph(_input(), BubbleGraphParams(x_column=0, y_column=1))
    assert len(result.figure.data) == 1
    assert "shapes" not in result.figure.layout
    assert "annotations" not in result.figure.layout


def test_bubble_graph_trend_line_draws_fit_and_annotation() -> None:
    data = _input(rows=[["1", "1"], ["2", "2"], ["3", "2"]])
    result = compute_bubble_graph(
        data, BubbleGraphParams(x_column=0, y_column=1, trend_line="linear")
    )
    assert result.params.trend_line == "linear"
    line = next(
        trace for trace in result.figure.data if trace.get("mode") == "lines" and not trace.get("fill")
    )
    assert line["mode"] == "lines"
    assert line["x"][0] == pytest.approx(1.0)
    assert line["x"][-1] == pytest.approx(3.0)
    assert line["y"][0] == pytest.approx(2.0 / 3.0 + 0.5)
    assert line["y"][-1] == pytest.approx(2.0 / 3.0 + 1.5)
    assert line["hoverinfo"] == "skip"
    assert line["showlegend"] is False
    annotation = result.figure.layout["annotations"][0]
    assert annotation["text"] == "y = 0.5x + 0.666667<br>R² = 0.75"
    assert annotation["xref"] == "paper"
    assert annotation["x"] == 0.02
    assert annotation["y"] == 0.98
    bubble_trace = next(
        trace for trace in result.figure.data if trace.get("mode") == "markers"
    )
    assert bubble_trace["mode"] == "markers"


def test_bubble_graph_trend_line_matches_scipy() -> None:
    xs = [1.0, 2.0, 2.5, 4.0, 5.5, 7.0]
    ys = [2.1, 3.9, 4.2, 6.8, 8.1, 10.5]
    rows = [[str(x), str(y)] for x, y in zip(xs, ys, strict=True)]
    result = compute_bubble_graph(
        _input(rows=rows), BubbleGraphParams(x_column=0, y_column=1, trend_line="linear")
    )
    fit = linregress(xs, ys)
    expected = f"y = {fit.slope:.6g}x + {fit.intercept:.6g}<br>R² = {fit.rvalue**2:.6g}"
    assert result.figure.layout["annotations"][0]["text"] == expected
    line = next(
        trace for trace in result.figure.data if trace.get("mode") == "lines" and not trace.get("fill")
    )
    assert line["y"][0] == pytest.approx(fit.intercept + fit.slope * min(xs))
    assert line["y"][-1] == pytest.approx(fit.intercept + fit.slope * max(xs))


def test_bubble_graph_trend_line_negative_intercept_text() -> None:
    data = _input(rows=[["1", "1"], ["2", "3"], ["3", "5"]])
    result = compute_bubble_graph(
        data, BubbleGraphParams(x_column=0, y_column=1, trend_line="linear")
    )
    assert result.figure.layout["annotations"][0]["text"] == "y = 2x - 1<br>R² = 1"


def test_bubble_graph_trend_line_constant_y_omits_r_squared() -> None:
    data = _input(rows=[["1", "5"], ["2", "5"], ["3", "5"]])
    result = compute_bubble_graph(
        data, BubbleGraphParams(x_column=0, y_column=1, trend_line="linear")
    )
    annotation = result.figure.layout["annotations"][0]
    assert annotation["text"] == "y = 0x + 5"
    assert any("R² is not defined" in note for note in result.notes)
    _trend_line = next(
        trace for trace in result.figure.data if trace.get("mode") == "lines" and not trace.get("fill")
    )
    assert all(value == 5.0 for value in _trend_line["y"])


def test_bubble_graph_trend_line_result_global() -> None:
    xs = [1.0, 2.0, 2.5, 4.0, 5.5, 7.0]
    ys = [2.1, 3.9, 4.2, 6.8, 8.1, 10.5]
    rows = [[str(x), str(y)] for x, y in zip(xs, ys, strict=True)]
    result = compute_bubble_graph(
        _input(rows=rows), BubbleGraphParams(x_column=0, y_column=1, trend_line="linear")
    )
    fit = linregress(xs, ys)
    assert len(result.trend_line_results) == 1
    trend = result.trend_line_results[0]
    assert trend.label == "all"
    assert trend.slope == pytest.approx(fit.slope)
    assert trend.intercept == pytest.approx(fit.intercept)
    assert trend.r_squared == pytest.approx(fit.rvalue ** 2)
    assert trend.point_count == len(xs)


def test_bubble_graph_trend_influence_plot_none_when_off() -> None:
    result = compute_bubble_graph(_input(), BubbleGraphParams(x_column=0, y_column=1))
    assert result.influence_plot is None


def test_bubble_graph_trend_influence_plot_matches_global_trend() -> None:
    xs = [1.0, 2.0, 2.5, 4.0, 5.5, 7.0]
    ys = [2.1, 3.9, 4.2, 6.8, 8.1, 10.5]
    rows = [[str(x), str(y)] for x, y in zip(xs, ys, strict=True)]
    result = compute_bubble_graph(
        _input(rows=rows), BubbleGraphParams(x_column=0, y_column=1, trend_line="linear")
    )
    assert result.influence_plot is not None
    plot = result.influence_plot
    assert len(plot.data) == 4
    trend = result.trend_line_results[0]
    std_trace = plot.data[0]
    cook_trace = plot.data[1]
    leverage_trace = plot.data[2]
    assert std_trace["name"] == "all"
    assert cook_trace["name"] == "all"
    assert len(std_trace["x"]) == trend.point_count
    assert len(cook_trace["x"]) == trend.point_count
    assert std_trace["x"] == pytest.approx(xs)
    assert std_trace["y"] == pytest.approx(
        [point.standardized_residual for point in trend.influence.points]
    )
    assert cook_trace["y"] == pytest.approx(
        [point.cooks_distance for point in trend.influence.points]
    )
    assert len(leverage_trace["x"]) == trend.point_count
    assert leverage_trace["y"] == pytest.approx(
        [point.leverage for point in trend.influence.points]
    )
    assert "shapes" in plot.layout
    assert len(plot.layout["shapes"]) >= 4


def test_bubble_graph_trend_influence_plot_per_category() -> None:
    rows = [
        ["1", "2.1", "a"],
        ["2", "3.9", "a"],
        ["3", "6.2", "a"],
        ["4", "7.8", "b"],
        ["5", "10.1", "b"],
        ["6", "12.3", "b"],
    ]
    result = compute_bubble_graph(
        _input(rows=rows),
        BubbleGraphParams(
            x_column=0,
            y_column=1,
            color_column=2,
            color_column_type="categorical",
            trend_line="linear_by_category",
        ),
    )
    assert result.influence_plot is not None
    plot = result.influence_plot
    assert len(plot.data) == 7
    names = [trace["name"] for trace in plot.data]
    assert names.count("a") == 3
    assert names.count("b") == 3
    assert all(len(trace["x"]) == 3 for trace in plot.data if trace["name"] != "Flagged")


def test_bubble_graph_trend_line_result_per_category() -> None:
    rows = [
        ["1", "2", "3", "red"],
        ["2", "4", "6", "red"],
        ["3", "6", "9", "blue"],
        ["4", "8", "12", "blue"],
    ]
    result = compute_bubble_graph(
        _input(rows=rows),
        BubbleGraphParams(
            x_column=0,
            y_column=1,
            color_column=3,
            color_column_type="categorical",
            trend_line="linear_by_category",
        ),
    )
    assert [trend.label for trend in result.trend_line_results] == ["red", "blue"]


def test_bubble_graph_trend_line_result_empty_when_off() -> None:
    data = _input()
    result = compute_bubble_graph(data, BubbleGraphParams(x_column=0, y_column=1))
    assert result.trend_line_results == []


def test_bubble_graph_trend_line_needs_varying_x() -> None:
    no_line = compute_bubble_graph(
        _input(rows=[["2", "1"], ["2", "3"]]),
        BubbleGraphParams(x_column=0, y_column=1, trend_line="linear"),
    )
    assert len(no_line.figure.data) == 1
    assert "annotations" not in no_line.figure.layout
    assert any("different X values" in note for note in no_line.notes)
    single = compute_bubble_graph(
        _input(rows=[["1", "2"]]),
        BubbleGraphParams(x_column=0, y_column=1, trend_line="linear"),
    )
    assert len(single.figure.data) == 1
    assert any("different X values" in note for note in single.notes)


def test_bubble_graph_trend_line_skips_overflowing_fit() -> None:
    data = _input(rows=[["1.5e308", "1e308"], ["1.7e308", "1e307"]])
    result = compute_bubble_graph(
        data, BubbleGraphParams(x_column=0, y_column=1, trend_line="linear")
    )
    assert len(result.figure.data) == 1
    assert "annotations" not in result.figure.layout
    assert any("could not be computed" in note for note in result.notes)
    json.dumps(result.model_dump(), allow_nan=False)


def test_bubble_graph_trend_line_on_log_axes() -> None:
    data = _input(rows=[["1", "2"], ["10", "20"], ["100", "30"]])
    result = compute_bubble_graph(
        data,
        BubbleGraphParams(
            x_column=0,
            y_column=1,
            trend_line="linear",
            x_axis_scale="log",
            y_axis_scale="log",
        ),
    )
    line = next(
        trace for trace in result.figure.data if trace.get("mode") == "lines" and not trace.get("fill")
    )
    assert line["mode"] == "lines"
    assert line["x"][0] == pytest.approx(1.0)
    assert line["x"][-1] == pytest.approx(100.0)
    assert all(value > 0 for value in line["y"])
    assert "R² =" in result.figure.layout["annotations"][0]["text"]


def test_bubble_graph_trend_line_by_category_draws_one_line_per_category() -> None:
    columns = [
        GraphColumnSpec(title="X", role="value", group=None),
        GraphColumnSpec(title="Y", role="value", group=None),
        GraphColumnSpec(title="Color", role="value", group=None),
    ]
    rows = [
        ["1", "1", "red"],
        ["2", "2", "red"],
        ["3", "2", "red"],
        ["1", "3", "blue"],
        ["2", "4", "blue"],
        ["3", "4", "blue"],
    ]
    data = _input(rows=rows, columns=columns)
    result = compute_bubble_graph(
        data,
        BubbleGraphParams(
            x_column=0,
            y_column=1,
            color_column=2,
            trend_line="linear_by_category",
        ),
    )
    trend_lines = [
        trace
        for trace in result.figure.data
        if trace.get("mode") == "lines" and not trace.get("fill")
    ]
    assert len(trend_lines) == 2
    assert {trace["name"] for trace in trend_lines} == {
        "red trend line",
        "blue trend line",
    }
    assert result.figure.layout["annotations"] is not None
    assert len(result.figure.layout["annotations"]) == 2


def test_bubble_graph_trend_line_by_category_requires_categorical_color() -> None:
    data = _input(rows=[["1", "1"], ["2", "2"]])
    result = compute_bubble_graph(
        data,
        BubbleGraphParams(x_column=0, y_column=1, trend_line="linear_by_category"),
    )
    assert any(
        "Per-category trend lines require a categorical color column" in note
        for note in result.notes
    )


def test_bubble_graph_trend_line_by_category_reports_small_category() -> None:
    columns = [
        GraphColumnSpec(title="X", role="value", group=None),
        GraphColumnSpec(title="Y", role="value", group=None),
        GraphColumnSpec(title="Color", role="value", group=None),
    ]
    rows = [
        ["1", "1", "red"],
        ["1", "3", "blue"],
        ["2", "4", "blue"],
    ]
    data = _input(rows=rows, columns=columns)
    result = compute_bubble_graph(
        data,
        BubbleGraphParams(
            x_column=0,
            y_column=1,
            color_column=2,
            trend_line="linear_by_category",
        ),
    )
    assert any("red:" in note and "needs at least two" in note for note in result.notes)
    trend_lines = [
        trace
        for trace in result.figure.data
        if trace.get("mode") == "lines" and not trace.get("fill")
    ]
    assert len(trend_lines) == 1


def test_bubble_graph_asymmetric_error_bars() -> None:
    columns = [
        GraphColumnSpec(title="X", role="value", group=None),
        GraphColumnSpec(title="Y", role="value", group=None),
        GraphColumnSpec(title="X lower", role="value", group=None),
        GraphColumnSpec(title="X upper", role="value", group=None),
    ]
    rows = [["1", "2", "0.5", "1.5"], ["2", "4", "1", "2"]]
    data = _input(rows=rows, columns=columns)
    result = compute_bubble_graph(
        data,
        BubbleGraphParams(
            x_column=0,
            y_column=1,
            x_error_lower_column=2,
            x_error_upper_column=3,
        ),
    )
    trace = result.figure.data[0]
    assert trace["error_x"]["symmetric"] is False
    assert trace["error_x"]["array"] == [1.5, 2.0]
    assert trace["error_x"]["arrayminus"] == [0.5, 1.0]


def test_bubble_graph_error_bars() -> None:
    result = compute_bubble_graph(
        _input(),
        BubbleGraphParams(x_column=0, y_column=1, x_error_column=2, y_error_column=3),
    )
    trace = result.figure.data[0]
    assert trace["error_x"]["array"] == [3.0, 6.0, 9.0, 12.0]
    assert trace["error_y"]["array"] == [4.0, 5.0, 6.0, 7.0]
    assert trace["error_x"]["visible"] is True
    assert trace["error_y"]["visible"] is True


def test_bubble_graph_negative_error_skips_row() -> None:
    rows = [
        ["1", "2", "-1", "4"],
        ["2", "4", "3", "5"],
    ]
    data = _input(rows=rows)
    result = compute_bubble_graph(data, BubbleGraphParams(x_column=0, y_column=1, x_error_column=2))
    trace = result.figure.data[0]
    assert trace["x"] == [2.0]
    assert trace["y"] == [4.0]
    assert any("negative X error" in note for note in result.notes)


def test_bubble_graph_error_column_validation() -> None:
    with pytest.raises(ValidationError, match="must be distinct"):
        BubbleGraphParams(x_column=0, y_column=1, x_error_column=0)
    with pytest.raises(GraphInputError, match="X error column index 99 is out of range"):
        compute_bubble_graph(
            _input(),
            BubbleGraphParams(x_column=0, y_column=1, x_error_column=99),
        )


def test_bubble_graph_log_error_bar_reaches_zero() -> None:
    columns = [
        GraphColumnSpec(title="X", role="value", group=None),
        GraphColumnSpec(title="Y", role="value", group=None),
        GraphColumnSpec(title="X error", role="value", group=None),
    ]
    rows = [["2", "5", "3"], ["4", "6", "1"]]
    data = _input(rows=rows, columns=columns)
    result = compute_bubble_graph(
        data,
        BubbleGraphParams(
            x_column=0,
            y_column=1,
            x_error_column=2,
            x_axis_scale="log",
        ),
    )
    trace = result.figure.data[0]
    assert trace["error_x"]["array"] == [3.0, 1.0]
    assert any("reach zero or below" in note for note in result.notes)
    assert any("log X axis" in note for note in result.notes)


def test_bubble_graph_categorical_error_bars_use_category_color() -> None:
    columns = [
        GraphColumnSpec(title="X", role="value", group=None),
        GraphColumnSpec(title="Y", role="value", group=None),
        GraphColumnSpec(title="Color", role="value", group=None),
        GraphColumnSpec(title="X error", role="value", group=None),
        GraphColumnSpec(title="Y error", role="value", group=None),
    ]
    rows = [
        ["1", "2", "red", "1", "2"],
        ["2", "4", "blue", "3", "4"],
    ]
    data = _input(rows=rows, columns=columns)
    result = compute_bubble_graph(
        data,
        BubbleGraphParams(
            x_column=0,
            y_column=1,
            color_column=2,
            x_error_column=3,
            y_error_column=4,
        ),
    )
    traces = {trace["name"]: trace for trace in result.figure.data}
    assert traces["red"]["error_x"]["color"] == "#2f6f9f"
    assert traces["red"]["error_y"]["color"] == "#2f6f9f"
    assert traces["blue"]["error_x"]["color"] == "#c0504d"
    assert traces["blue"]["error_y"]["color"] == "#c0504d"


def test_bubble_graph_trend_line_result_statistics() -> None:
    xs = [1.0, 2.0, 2.5, 4.0, 5.5, 7.0]
    ys = [2.1, 3.9, 4.2, 6.8, 8.1, 10.5]
    rows = [[str(x), str(y)] for x, y in zip(xs, ys, strict=True)]
    result = compute_bubble_graph(
        _input(rows=rows), BubbleGraphParams(x_column=0, y_column=1, trend_line="linear")
    )
    fit = linregress(xs, ys)
    trend = result.trend_line_results[0]
    assert trend.slope == pytest.approx(fit.slope)
    assert trend.intercept == pytest.approx(fit.intercept)
    assert trend.r_squared == pytest.approx(fit.rvalue ** 2)
    assert trend.p_value == pytest.approx(fit.pvalue)
    assert trend.slope_stderr == pytest.approx(fit.stderr)
    assert trend.intercept_stderr == pytest.approx(fit.intercept_stderr)
    assert trend.confidence_level == 0.95
    t_critical = stats.t.ppf(0.975, len(xs) - 2)
    assert trend.slope_ci_lower == pytest.approx(fit.slope - t_critical * fit.stderr)
    assert trend.slope_ci_upper == pytest.approx(fit.slope + t_critical * fit.stderr)
    assert trend.intercept_ci_lower == pytest.approx(fit.intercept - t_critical * fit.intercept_stderr)
    assert trend.intercept_ci_upper == pytest.approx(fit.intercept + t_critical * fit.intercept_stderr)
    assert trend.point_count == len(xs)
    json.dumps(result.model_dump(), allow_nan=False)


def test_bubble_graph_trend_line_result_constant_y_statistics() -> None:
    data = _input(rows=[["1", "5"], ["2", "5"], ["3", "5"]])
    result = compute_bubble_graph(
        data, BubbleGraphParams(x_column=0, y_column=1, trend_line="linear")
    )
    trend = result.trend_line_results[0]
    assert trend.r_squared is None
    assert trend.p_value is None
    assert trend.slope_stderr is None
    assert trend.intercept_stderr is None
    assert trend.slope_ci_lower is None
    assert trend.slope_ci_upper is None
    assert trend.intercept_ci_lower is None
    assert trend.intercept_ci_upper is None
    assert trend.point_count == 3
    json.dumps(result.model_dump(), allow_nan=False)


def test_bubble_graph_trend_line_confidence_level() -> None:
    xs = [1.0, 2.0, 2.5, 4.0, 5.5, 7.0]
    ys = [2.1, 3.9, 4.2, 6.8, 8.1, 10.5]
    rows = [[str(x), str(y)] for x, y in zip(xs, ys, strict=True)]
    result = compute_bubble_graph(
        _input(rows=rows),
        BubbleGraphParams(
            x_column=0,
            y_column=1,
            trend_line="linear",
            trend_line_confidence_level=0.99,
        ),
    )
    fit = linregress(xs, ys)
    trend = result.trend_line_results[0]
    assert trend.confidence_level == 0.99
    t_critical = stats.t.ppf(0.995, len(xs) - 2)
    assert trend.slope_ci_lower == pytest.approx(fit.slope - t_critical * fit.stderr)
    assert trend.slope_ci_upper == pytest.approx(fit.slope + t_critical * fit.stderr)


def test_bubble_graph_trend_line_per_category_confidence_level() -> None:
    rows = [
        ["1", "2", "3", "red"],
        ["2", "4", "6", "red"],
        ["3", "6", "9", "blue"],
        ["4", "8", "12", "blue"],
    ]
    result = compute_bubble_graph(
        _input(rows=rows),
        BubbleGraphParams(
            x_column=0,
            y_column=1,
            color_column=3,
            color_column_type="categorical",
            trend_line="linear_by_category",
            trend_line_confidence_level=0.99,
        ),
    )
    assert [trend.label for trend in result.trend_line_results] == ["red", "blue"]
    for trend in result.trend_line_results:
        assert trend.confidence_level == 0.99


def test_bubble_graph_trend_influence_plot_log_x_axis_type() -> None:
    rows = [["1", "2"], ["2", "4"], ["3", "5"], ["4", "8"], ["5", "11"]]
    result = compute_bubble_graph(
        _input(rows=rows),
        BubbleGraphParams(
            x_column=0,
            y_column=1,
            trend_line="linear",
            x_axis_scale="log",
        ),
    )
    assert result.influence_plot is not None
    plot = result.influence_plot
    assert plot.layout["xaxis"]["type"] == "log"


def test_bubble_graph_trend_influence_threshold_flagging() -> None:
    rows = [["1", "2"], ["2", "4"], ["3", "6"], ["4", "8"], ["5", "30"]]
    result = compute_bubble_graph(
        _input(rows=rows),
        BubbleGraphParams(x_column=0, y_column=1, trend_line="linear"),
    )
    assert len(result.trend_line_results) == 1
    trend = result.trend_line_results[0]
    assert any(
        point.standardized_residual_flagged or point.cooks_distance_flagged
        for point in trend.influence.points
    )


def test_bubble_graph_trend_influence_residual_threshold_echoed() -> None:
    xs = [1.0, 2.0, 2.5, 4.0, 5.5, 7.0]
    ys = [2.1, 3.9, 4.2, 6.8, 8.1, 10.5]
    rows = [[str(x), str(y)] for x, y in zip(xs, ys, strict=True)]
    result = compute_bubble_graph(
        _input(rows=rows),
        BubbleGraphParams(
            x_column=0,
            y_column=1,
            trend_line="linear",
            trend_line_standardized_residual_threshold=3.0,
        ),
    )
    trend = result.trend_line_results[0]
    assert trend.influence.standardized_residual_threshold == 3.0
    assert "> 3" in (trend.influence.note or "")


def test_bubble_graph_trend_influence_plot_residual_threshold_lines() -> None:
    xs = [1.0, 2.0, 2.5, 4.0, 5.5, 7.0]
    ys = [2.1, 3.9, 4.2, 6.8, 8.1, 10.5]
    rows = [[str(x), str(y)] for x, y in zip(xs, ys, strict=True)]
    result = compute_bubble_graph(
        _input(rows=rows),
        BubbleGraphParams(
            x_column=0,
            y_column=1,
            trend_line="linear",
            trend_line_standardized_residual_threshold=3.0,
        ),
    )
    plot = result.influence_plot
    assert plot is not None
    y_values = [shape.get("y0") for shape in plot.layout["shapes"]]
    assert 3.0 in y_values
    assert -3.0 in y_values


def test_bubble_graph_trend_line_refit_omitting_flagged() -> None:
    rows = [[str(x), str(y)] for x, y in zip(
        [1.0, 2.0, 3.0, 4.0, 5.0], [2.0, 4.0, 6.0, 8.0, 30.0], strict=True
    )]
    result = compute_bubble_graph(
        _input(rows=rows),
        BubbleGraphParams(
            x_column=0,
            y_column=1,
            trend_line="linear",
            trend_line_refit_omitting_flagged=True,
        ),
    )
    labels = [trend.label for trend in result.trend_line_results]
    assert any("flagged omitted" in label for label in labels)
    assert len(result.trend_line_refit_comparisons) == 1
    comparison = result.trend_line_refit_comparisons[0]
    assert comparison.refit.point_count < comparison.original.point_count
    assert any(
        "Refit omitting flagged points" in note
        for trend in result.trend_line_results
        for note in [trend.influence.note or ""]
    ) or any("Refit omitting flagged points" in n for n in result.notes)
    assert result.influence_plot is not None


def test_bubble_graph_trend_line_refit_no_flagged_points_note() -> None:
    rows = [["1", "2"], ["2", "4"], ["3", "6"], ["4", "8"], ["5", "10"]]
    result = compute_bubble_graph(
        _input(rows=rows),
        BubbleGraphParams(
            x_column=0,
            y_column=1,
            trend_line="linear",
            trend_line_refit_omitting_flagged=True,
        ),
    )
    assert any("No points are flagged; refit omitted." in note for note in result.notes)


def test_bubble_graph_trend_line_refit_unavailable_influence_note() -> None:
    rows = [["1", "2"], ["2", "4"]]
    result = compute_bubble_graph(
        _input(rows=rows),
        BubbleGraphParams(
            x_column=0,
            y_column=1,
            trend_line="linear",
            trend_line_refit_omitting_flagged=True,
        ),
    )
    assert any(
        "Refit not possible: influence diagnostics are unavailable." in note
        for note in result.notes
    )


def test_bubble_graph_trend_line_refit_unavailable_trend_note() -> None:
    rows = [["1", "2"]]
    result = compute_bubble_graph(
        _input(rows=rows),
        BubbleGraphParams(
            x_column=0,
            y_column=1,
            trend_line="linear",
            trend_line_refit_omitting_flagged=True,
        ),
    )
    assert any(
        "Refit not possible: trend line is unavailable." in note
        for note in result.notes
    )


def test_bubble_trend_refit_fewer_than_two_points_note() -> None:
    from app.graphs.bubble_models import (
        BubbleTrendInfluenceDiagnostics,
        BubbleTrendInfluencePoint,
    )
    from app.graphs.bubble_trend import _attempt_refit

    influence = BubbleTrendInfluenceDiagnostics(
        available=True,
        points=[
            BubbleTrendInfluencePoint(leverage=0.2, leverage_flagged=True),
            BubbleTrendInfluencePoint(leverage=0.2, leverage_flagged=True),
            BubbleTrendInfluencePoint(leverage=0.2, leverage_flagged=False),
        ],
        standardized_residual_threshold=2.0,
        cooks_distance_threshold=1.0,
        leverage_threshold=0.5,
    )
    outcome = _attempt_refit(
        [1.0, 2.0, 3.0],
        [2.0, 4.0, 6.0],
        None,
        influence,
        x_log=False,
        y_log=False,
        font_size=12.0,
        confidence_level=0.95,
        standardized_residual_threshold=2.0,
        label="all (flagged omitted)",
    )
    assert any(
        "fewer than two points remain" in note for note in outcome.notes
    )


def test_bubble_trend_refit_iterative_multi_round(monkeypatch) -> None:
    from app.graphs import bubble_trend
    from app.graphs.bubble_models import (
        BubbleTrendInfluenceDiagnostics,
        BubbleTrendInfluencePoint,
        BubbleTrendLineResult,
    )

    def make_result(flagged_local_index: int | None, n: int) -> BubbleTrendLineResult:
        points = [
            BubbleTrendInfluencePoint(leverage=0.2, leverage_flagged=(i == flagged_local_index))
            for i in range(1, n + 1)
        ]
        influence = BubbleTrendInfluenceDiagnostics(
            available=True,
            points=points,
            standardized_residual_threshold=2.0,
            cooks_distance_threshold=1.0,
            leverage_threshold=0.5,
        )
        return BubbleTrendLineResult(
            label="all (flagged omitted)",
            slope=1.0,
            intercept=0.0,
            point_count=n,
            influence=influence,
        )

    calls = {"n": 0}

    def fake_linear_trend_line(*args, **kwargs):
        calls["n"] += 1
        if calls["n"] == 1:
            # After round 1, point 2 of the remaining set is still flagged.
            return (None, None, [], make_result(2, 4), None, None)
        # Round 2 clears all flags.
        return (None, None, [], make_result(None, 3), None, None)

    monkeypatch.setattr(bubble_trend, "linear_trend_line", fake_linear_trend_line)

    influence0 = BubbleTrendInfluenceDiagnostics(
        available=True,
        points=[
            BubbleTrendInfluencePoint(leverage=0.2, leverage_flagged=(i == 3))
            for i in range(1, 6)
        ],
        standardized_residual_threshold=2.0,
        cooks_distance_threshold=1.0,
        leverage_threshold=0.5,
    )
    outcome = bubble_trend._attempt_refit(
        [1.0, 2.0, 3.0, 4.0, 5.0],
        [2.0, 4.0, 6.0, 8.0, 10.0],
        None,
        influence0,
        x_log=False,
        y_log=False,
        font_size=12.0,
        confidence_level=0.95,
        standardized_residual_threshold=2.0,
        label="all (flagged omitted)",
        max_rounds=5,
    )
    assert any("completed in 2 round" in note for note in outcome.notes)
    assert outcome.omitted_indices == [2, 3]
    assert outcome.result is not None


def test_bubble_trend_refit_round_cap_exhaustion(monkeypatch) -> None:
    from app.graphs import bubble_trend
    from app.graphs.bubble_models import (
        BubbleTrendInfluenceDiagnostics,
        BubbleTrendInfluencePoint,
        BubbleTrendLineResult,
    )

    def make_result(flagged_local_index: int | None, n: int) -> BubbleTrendLineResult:
        points = [
            BubbleTrendInfluencePoint(leverage=0.2, leverage_flagged=(i == flagged_local_index))
            for i in range(1, n + 1)
        ]
        influence = BubbleTrendInfluenceDiagnostics(
            available=True,
            points=points,
            standardized_residual_threshold=2.0,
            cooks_distance_threshold=1.0,
            leverage_threshold=0.5,
        )
        return BubbleTrendLineResult(
            label="all (flagged omitted)",
            slope=1.0,
            intercept=0.0,
            point_count=n,
            influence=influence,
        )

    def fake_linear_trend_line(*args, **kwargs):
        # One round leaves a flagged point behind.
        return (None, None, [], make_result(1, 4), None, None)

    monkeypatch.setattr(bubble_trend, "linear_trend_line", fake_linear_trend_line)

    influence0 = BubbleTrendInfluenceDiagnostics(
        available=True,
        points=[
            BubbleTrendInfluencePoint(leverage=0.2, leverage_flagged=(i == 3))
            for i in range(1, 6)
        ],
        standardized_residual_threshold=2.0,
        cooks_distance_threshold=1.0,
        leverage_threshold=0.5,
    )
    outcome = bubble_trend._attempt_refit(
        [1.0, 2.0, 3.0, 4.0, 5.0],
        [2.0, 4.0, 6.0, 8.0, 10.0],
        None,
        influence0,
        x_log=False,
        y_log=False,
        font_size=12.0,
        confidence_level=0.95,
        standardized_residual_threshold=2.0,
        label="all (flagged omitted)",
        max_rounds=1,
    )
    assert any("reaching the round cap of 1" in note for note in outcome.notes)
