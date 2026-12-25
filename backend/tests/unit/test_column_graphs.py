from __future__ import annotations

import json
import math

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from pydantic import ValidationError

from app.graphs.column import compute_column_graph as pure_compute_column_graph
from app.graphs.models import (
    ColumnGraphInput,
    ColumnGraphParams,
    ColumnGraphResult,
    GraphInputError,
    GraphStyle,
)
from app.stats.descriptive import DescriptiveInput, DescriptiveParams, compute_descriptive
from app.stats.descriptive_models import ColumnStats
from tests.unit.graph_analysis_support import build_column_graph as compute_column_graph
from tests.unit.graph_analysis_support import sample_descriptive


def run_graph(
    titles: list[str], rows: list[list[str | None]], **params: object
) -> ColumnGraphResult:
    resolved = ColumnGraphParams(**params)  # type: ignore[arg-type]
    return compute_column_graph(
        ColumnGraphInput(
            table_id=4,
            table_name="Graph data",
            kind="column",
            column_titles=titles,
            rows=rows,
        ),
        resolved,
    )


def run_values(values: list[float | None | str], **params: object) -> ColumnGraphResult:
    rows: list[list[str | None]] = []
    for value in values:
        if value is None or isinstance(value, str):
            rows.append([value])
        else:
            rows.append([str(value)])
    return run_graph(["Col"], rows, **params)


def descriptive(values: list[float], *, frequency_bins: int = 1) -> ColumnStats:
    rows = [[str(value)] for value in values]
    result = compute_descriptive(
        DescriptiveInput(
            table_id=1,
            table_name="T",
            kind="column",
            column_titles=["Col"],
            rows=rows,
        ),
        DescriptiveParams(confidence_level=0.95, frequency_bins=frequency_bins, alpha=0.05),
    )
    return result.columns[0]


def test_dot_ignores_missing_and_non_numeric_and_echoes_params() -> None:
    result = compute_column_graph(
        ColumnGraphInput(
            table_id=9,
            table_name="Dot",
            kind="column",
            column_titles=["Control", "Empty"],
            rows=[["2", None], [None, ""], ["3.5", "abc"], ["abc", None], ["4", None]],
        ),
        ColumnGraphParams(graph_type="dot"),
    )
    assert result.params.graph_type == "dot"
    assert result.params.style.color == "#2f6f9f"
    assert result.figure.layout["xaxis"]["ticktext"] == ["Control", "Empty"]
    trace = result.figure.data[0]
    assert trace["type"] == "scatter"
    assert trace["mode"] == "markers"
    assert trace["x"] == [0.0, 0.0, 0.0]
    assert trace["y"] == [2.0, 3.5, 4.0]
    assert trace["marker"]["symbol"] == "circle"
    control = result.columns[0]
    assert control.available is True
    assert control.n == 3
    assert control.missing == 1
    assert control.non_numeric == 1
    assert any("non-numeric" in note for note in control.notes)
    empty = result.columns[1]
    assert empty.available is False
    assert empty.note == "No numeric values"
    assert empty.non_numeric == 1
    json.dumps(result.model_dump(), allow_nan=False)


def test_bar_mean_sd_sem_ci_and_labels_match_descriptive() -> None:
    values = [2.0, 4.0, 4.0, 4.0, 5.0, 5.0, 7.0, 9.0]
    stats = descriptive(values)
    rows = [[str(value)] for value in values]

    for error_bar, expected_error in (
        ("sd", stats.sd),
        ("sem", stats.sem),
        ("ci", (stats.ci_upper - stats.ci_lower) / 2),
    ):
        result = run_graph(
            ["Col"],
            rows,
            graph_type="bar",
            bar_statistic="mean",
            error_bar=error_bar,
            show_labels=True,
        )
        trace = result.figure.data[0]
        assert trace["type"] == "bar"
        assert trace["x"] == [0.0]
        assert trace["y"] == [pytest.approx(stats.mean)]
        assert trace["error_y"]["array"] == [pytest.approx(expected_error)]
        assert trace["text"] == [f"mean = {stats.mean:.6g}, n = 8"]
        assert trace["textposition"] == "outside"
        assert trace["cliponaxis"] is False

    no_error = run_graph(["Col"], rows, graph_type="bar", error_bar="none", show_labels=False)
    trace = no_error.figure.data[0]
    assert "error_y" not in trace
    assert "text" not in trace


def test_qq_plot_uses_descriptive_points_and_normal_reference_line() -> None:
    values = [1.0, 2.0, 2.0, 4.0, 5.0, 7.0]
    stats = descriptive(values)
    rows = [[str(value)] for value in values]
    result = run_graph(
        ["Col"],
        rows,
        graph_type="qq",
        style=GraphStyle(color="#123456", point_shape="square", point_size=11.0),
    )
    assert result.params.graph_type == "qq"
    assert result.columns[0].available is True
    marker_trace = next(trace for trace in result.figure.data if trace.get("mode") == "markers")
    assert marker_trace["x"] == pytest.approx(
        [point.theoretical for point in stats.qq], rel=1e-12, abs=1e-12
    )
    assert marker_trace["y"] == pytest.approx(
        [point.sample for point in stats.qq], rel=1e-12, abs=1e-12
    )
    assert marker_trace["marker"]["color"] == "#123456"
    assert marker_trace["marker"]["symbol"] == "square"
    assert marker_trace["marker"]["size"] == 11.0

    reference_trace = next(trace for trace in result.figure.data if trace.get("mode") == "lines")
    expected_x = [stats.qq[0].theoretical, stats.qq[-1].theoretical]
    expected_y = [stats.mean + stats.sd * x for x in expected_x]  # type: ignore[operator]
    assert reference_trace["x"] == pytest.approx(expected_x, rel=1e-12, abs=1e-12)
    assert reference_trace["y"] == pytest.approx(expected_y, rel=1e-12, abs=1e-12)
    assert reference_trace["line"]["dash"] == "dash"
    assert result.figure.layout["showlegend"] is True
    json.dumps(result.model_dump(), allow_nan=False)


def test_qq_plot_unavailable_cases() -> None:
    single = run_values([1.0], graph_type="qq")
    assert single.columns[0].available is False
    assert single.columns[0].note == "QQ plot requires at least 2 numeric values"

    constant = run_values([2.0, 2.0, 2.0], graph_type="qq")
    assert constant.columns[0].available is False
    assert constant.columns[0].note == "QQ plot requires variable data"

    empty = run_values([None], graph_type="qq")
    assert empty.columns[0].available is False
    assert empty.columns[0].note == "No numeric values"
    assert empty.figure.data == []
    assert "No columns could be plotted for this graph." in empty.notes


def test_histogram_uses_backend_frequency_bins_and_handles_constant_data() -> None:
    values = [1.0, 2.0, 2.5, 4.0, 5.0, 7.0]
    rows = [[str(value)] for value in values]
    stats = descriptive(values, frequency_bins=3)
    result = run_graph(
        ["Col"],
        rows,
        graph_type="histogram",
        frequency_bins=3,
        style=GraphStyle(color="#aa3300"),
    )
    assert result.params.graph_type == "histogram"
    assert result.params.frequency_bins == 3
    assert result.columns[0].available is True
    trace = result.figure.data[0]
    assert trace["type"] == "bar"
    assert trace["x"] == pytest.approx(
        [(item.lower + item.upper) / 2.0 for item in stats.frequency]
    )
    assert trace["width"] == pytest.approx([item.upper - item.lower for item in stats.frequency])
    assert trace["y"] == [item.count for item in stats.frequency]
    assert trace["marker"]["color"] == "rgba(170,51,0,0.55)"
    assert trace["marker"]["line"]["color"] == "#aa3300"

    constant = run_values([4.0, 4.0, 4.0], graph_type="histogram")
    assert constant.columns[0].available is True
    assert any("single bin" in note for note in constant.columns[0].notes)
    constant_trace = constant.figure.data[0]
    assert constant_trace["x"] == [4.0]
    assert constant_trace["width"] == [1.0]
    assert constant_trace["y"] == [3]

    empty = run_values([None], graph_type="histogram")
    assert empty.columns[0].available is False
    assert empty.columns[0].note == "No numeric values"
    assert empty.figure.data == []
    json.dumps(result.model_dump(), allow_nan=False)


def test_column_graph_frequency_bins_are_explicit_and_validated() -> None:
    assert ColumnGraphParams().frequency_bins == 10
    with pytest.raises(ValidationError):
        ColumnGraphParams(frequency_bins=0)
    with pytest.raises(ValidationError):
        ColumnGraphParams(frequency_bins=201)


def test_bar_median_labels_and_error_bar_validation() -> None:
    result = run_graph(
        ["Col"],
        [["1"], ["2"], ["10"]],
        graph_type="bar",
        bar_statistic="median",
        error_bar="none",
    )
    trace = result.figure.data[0]
    assert trace["y"] == [pytest.approx(2.0)]
    assert trace["text"] == ["median = 2, n = 3"]

    with pytest.raises(ValidationError, match="Error bars are only available"):
        ColumnGraphParams(graph_type="bar", bar_statistic="median", error_bar="sd")


def test_bar_error_unavailable_still_draws_bar_and_empty_columns_note() -> None:
    single = run_values([5.0], graph_type="bar", error_bar="sd")
    trace = single.figure.data[0]
    assert trace["y"] == [5.0]
    assert "error_y" not in trace
    assert single.columns[0].available is True
    assert any("Error bar could not be computed" in note for note in single.columns[0].notes)

    empty = run_values([None, ""], graph_type="bar")
    assert empty.columns[0].available is False
    assert empty.columns[0].note == "No numeric values"
    assert empty.figure.data == []
    assert "No columns could be plotted for this graph." in empty.notes


def test_box_uses_precomputed_quantiles_and_tukey_whiskers() -> None:
    values = [1.0, 2.0, 3.0, 4.0, 5.0]
    stats = descriptive(values)
    result = run_values(values, graph_type="box")
    assert result.columns[0].available is True
    polygon = result.figure.data[0]
    assert polygon["fill"] == "toself"
    assert polygon["y"] == [stats.q1, stats.q1, stats.q3, stats.q3, stats.q1]
    median_trace = result.figure.data[1]
    assert median_trace["y"] == [stats.median, stats.median]
    assert len(result.figure.data) == 2
    shapes = result.figure.layout["shapes"]
    # Both whiskers extend beyond the box, each with a vertical line and a cap.
    assert len(shapes) == 4
    vertical_y = sorted(
        (min(shape["y0"], shape["y1"]), max(shape["y0"], shape["y1"]))
        for shape in shapes
        if shape["x0"] == shape["x1"]
    )
    assert vertical_y == sorted([(1.0, stats.q1), (stats.q3, 5.0)])
    caps = sorted(shape["y0"] for shape in shapes if shape["x0"] != shape["x1"])
    assert caps == [1.0, 5.0]

    outlier_result = run_values([1.0, 2.0, 3.0, 4.0, 100.0], graph_type="box")
    outlier_traces = [
        trace for trace in outlier_result.figure.data if trace.get("mode") == "markers"
    ]
    assert len(outlier_traces) == 1
    assert outlier_traces[0]["y"] == [100.0]
    assert outlier_result.columns[0].available is True


def test_box_constant_and_unavailable_columns() -> None:
    constant = run_values([4.0, 4.0, 4.0], graph_type="box")
    assert constant.columns[0].available is True
    assert constant.figure.data[0]["y"] == [4.0, 4.0, 4.0, 4.0, 4.0]
    assert len(constant.figure.data) == 2
    assert "shapes" not in constant.figure.layout

    empty = run_values([None], graph_type="box")
    assert empty.columns[0].available is False
    assert empty.columns[0].note == "No numeric values"


def test_violin_density_is_precomputed_in_python() -> None:
    values = [1.0, 1.5, 2.0, 2.2, 3.0, 4.0, 4.1, 5.0]
    stats = descriptive(values)
    result = run_values(values, graph_type="violin")
    assert result.columns[0].available is True
    polygon = result.figure.data[0]
    assert polygon["fill"] == "toself"
    assert len(polygon["x"]) == 2 * 65 + 1
    assert len(polygon["y"]) == 2 * 65 + 1
    assert all(math.isfinite(float(value)) for value in polygon["x"])
    assert all(math.isfinite(float(value)) for value in polygon["y"])
    assert min(polygon["x"]) >= -0.35 - 1e-12
    assert max(polygon["x"]) <= 0.35 + 1e-12
    assert min(polygon["y"]) == pytest.approx(1.0)
    assert max(polygon["y"]) == pytest.approx(5.0)

    median_trace = result.figure.data[1]
    assert median_trace["y"][0] == pytest.approx(stats.median)
    assert median_trace["y"][1] == pytest.approx(stats.median)

    repeated = run_values(values, graph_type="violin")
    assert repeated.figure.model_dump() == result.figure.model_dump()
    json.dumps(result.model_dump(), allow_nan=False)


def test_violin_unavailable_cases() -> None:
    single = run_values([1.0], graph_type="violin")
    assert single.columns[0].available is False
    assert single.columns[0].note == "Violin requires at least 2 numeric values"

    constant = run_values([2.0, 2.0, 2.0], graph_type="violin")
    assert constant.columns[0].available is False
    assert constant.columns[0].note == "Violin density requires variable data"

    empty = run_values([None], graph_type="violin")
    assert empty.columns[0].available is False
    assert empty.columns[0].note == "No numeric values"


def test_style_is_applied_and_user_text_is_escaped() -> None:
    style = GraphStyle(
        color="#ff0000",
        background_color="#000000",
        title="<b>Title</b>",
        x_axis_title="X & Y",
        y_axis_title="<Z>",
        font_size=18.0,
        point_shape="diamond",
        point_size=12.0,
    )
    result = run_graph(
        ["<script>alert(1)</script>"],
        [["1"], ["2"]],
        graph_type="dot",
        style=style,
    )
    layout = result.figure.layout
    assert layout["title"]["text"] == "&lt;b&gt;Title&lt;/b&gt;"
    assert layout["paper_bgcolor"] == "#000000"
    assert layout["plot_bgcolor"] == "#000000"
    assert layout["font"]["size"] == 18.0
    assert layout["xaxis"]["title"]["text"] == "X &amp; Y"
    assert layout["yaxis"]["title"]["text"] == "&lt;Z&gt;"
    assert layout["xaxis"]["ticktext"] == ["&lt;script&gt;alert(1)&lt;/script&gt;"]
    marker = result.figure.data[0]["marker"]
    assert marker["color"] == "#ff0000"
    assert marker["symbol"] == "diamond"
    assert marker["size"] == 12.0


def test_invalid_params_and_non_column_input() -> None:
    for payload in (
        {"color": "red"},
        {"background_color": "#12345"},
    ):
        with pytest.raises(ValidationError):
            GraphStyle(**payload)  # type: ignore[arg-type]
    for params in (
        {"confidence_level": 1.5},
        {"confidence_level": 0.0},
        {"frequency_bins": 0},
        {"frequency_bins": 201},
        {"style": {"font_size": 0}},
        {"style": {"point_size": 100}},
    ):
        with pytest.raises(ValidationError):
            ColumnGraphParams(**params)  # type: ignore[arg-type]

    with pytest.raises(GraphInputError, match="Column tables"):
        pure_compute_column_graph(
            ColumnGraphInput(
                table_id=1,
                table_name="XY",
                kind="xy",
                column_titles=["X"],
                rows=[["1"]],
            ),
            ColumnGraphParams(),
            descriptive=sample_descriptive(),
        )
    with pytest.raises(GraphInputError, match="no columns"):
        pure_compute_column_graph(
            ColumnGraphInput(
                table_id=1,
                table_name="Empty",
                kind="column",
                column_titles=[],
                rows=[],
            ),
            ColumnGraphParams(),
            descriptive=sample_descriptive(),
        )


def test_extreme_finite_values_are_json_safe_for_every_graph_type() -> None:
    rows = [["1e308"], ["-1e308"], ["0"], ["1e307"]]
    for graph_type in ("dot", "bar", "box", "violin", "qq", "histogram"):
        result = run_graph(["Extreme"], rows, graph_type=graph_type)
        json.dumps(result.model_dump(), allow_nan=False)
        json.dumps(result.figure.model_dump(), allow_nan=False)


@settings(max_examples=20, deadline=None)
@given(
    values=st.lists(
        st.floats(min_value=-1e6, max_value=1e6, allow_nan=False, allow_infinity=False),
        min_size=1,
        max_size=20,
    )
)
def test_graph_outputs_are_json_safe_and_bounded(values: list[float]) -> None:
    rows = [[str(value)] for value in values]
    for graph_type in ("dot", "bar", "box", "violin", "qq", "histogram"):
        result = run_graph(["Col"], rows, graph_type=graph_type)
        json.dumps(result.model_dump(), allow_nan=False)
        if graph_type == "bar" and result.columns[0].available:
            trace = result.figure.data[0]
            assert min(values) - 1e-9 <= trace["y"][0] <= max(values) + 1e-9
            if "error_y" in trace:
                assert trace["error_y"]["array"][0] >= 0
        if graph_type == "violin" and result.columns[0].available:
            xs = result.figure.data[0]["x"]
            assert min(xs) >= -0.35 - 1e-9
            assert max(xs) <= 0.35 + 1e-9
