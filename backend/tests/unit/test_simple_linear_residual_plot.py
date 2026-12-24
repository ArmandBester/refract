from __future__ import annotations

import json

import pytest

from app.graphs.residual_plots import build_simple_linear_residual_plot, normal_qq_points
from app.stats.simple_linear_regression import compute_simple_linear_regression
from app.stats.simple_linear_regression_models import (
    SimpleLinearRegressionInput,
    SimpleLinearRegressionParams,
)


def make_input(rows: list[list[str | None]]) -> SimpleLinearRegressionInput:
    return SimpleLinearRegressionInput(
        table_id=1,
        table_name="Test",
        kind="xy",
        columns=[
            {"title": "X", "role": "x"},
            {"title": "Y<1>", "role": "y"},
            {"title": "Y2", "role": "y"},
        ],
        rows=rows,
    )


def two_y_rows() -> list[list[str | None]]:
    rows: list[list[str | None]] = []
    for x in range(1, 7):
        y1 = 2.0 + 3.0 * x + (0.2 if x % 2 else -0.2)
        y2 = 4.0 + 2.0 * x + (0.15 if x % 2 else -0.15)
        rows.append([str(x), str(y1), str(y2)])
    return rows


def test_normal_qq_points_match_r_ppoints_rule() -> None:
    small = normal_qq_points([1.0, 2.0, 3.0, 4.0])
    assert [pair[0] for pair in small] == pytest.approx(
        [
            -1.0491313979639711,
            -0.29930691046566704,
            0.29930691046566704,
            1.0491313979639711,
        ],
        rel=1e-12,
        abs=1e-12,
    )
    assert [pair[1] for pair in small] == [1.0, 2.0, 3.0, 4.0]

    large = normal_qq_points([float(value) for value in range(12, 0, -1)])
    assert [pair[0] for pair in large] == pytest.approx(
        [
            -1.7316643961222451,
            -1.1503493803760079,
            -0.81221780149991285,
            -0.548522282698098,
            -0.31863936396437514,
            -0.10463345561407539,
            0.10463345561407526,
            0.31863936396437514,
            0.54852228269809822,
            0.81221780149991285,
            1.1503493803760079,
            1.7316643961222455,
        ],
        rel=1e-12,
        abs=1e-12,
    )
    assert [pair[1] for pair in large] == [float(value) for value in range(1, 13)]


def test_linear_residual_plot_has_x_fitted_order_and_qq_panels_per_y() -> None:
    result = compute_simple_linear_regression(
        make_input(two_y_rows()), SimpleLinearRegressionParams()
    )
    plot = build_simple_linear_residual_plot(result)
    assert plot is not None
    assert plot.layout["title"]["text"] == "Residuals: simple linear regression"
    assert [annotation["text"] for annotation in plot.layout["annotations"]] == [
        "Y&lt;1&gt;<br>residual vs X",
        "Y&lt;1&gt;<br>residual vs fitted",
        "Y&lt;1&gt;<br>residual vs order",
        "Y&lt;1&gt;<br>normal Q-Q",
        "Y2<br>residual vs X",
        "Y2<br>residual vs fitted",
        "Y2<br>residual vs order",
        "Y2<br>normal Q-Q",
    ]
    assert plot.layout["showlegend"] is True
    assert len(plot.data) == 8
    for panel_index, yr in enumerate(result.y_results):
        by_x, by_fitted, by_order, by_qq = plot.data[panel_index * 4 : panel_index * 4 + 4]
        for trace in (by_x, by_fitted, by_order, by_qq):
            assert trace["name"] == "Residuals"
            assert trace["mode"] == "markers"
            assert trace["marker"]["color"] == "#2f6f9f"
            assert trace["showlegend"] is (panel_index == 0 and trace is by_x)
        expected_y = [point.standardized_residual for point in yr.residual_points]
        assert by_x["x"] == [point.x for point in yr.residual_points]
        assert by_fitted["x"] == [point.fitted for point in yr.residual_points]
        assert by_order["x"] == [float(index) for index in range(1, 7)]
        assert by_order["y"] == expected_y
        qq = normal_qq_points([value for value in expected_y if value is not None])
        assert by_qq["x"] == [pair[0] for pair in qq]
        assert by_qq["y"] == [pair[1] for pair in qq]
        assert by_x["y"] == expected_y
        assert by_fitted["y"] == expected_y
        assert by_x["y"] == [point.standardized_residual for point in yr.influence.points]
    assert "Y&lt;1&gt;" in plot.data[0]["hovertemplate"]
    assert "Observation order" in plot.data[2]["hovertemplate"]
    assert "Theoretical normal quantile" in plot.data[3]["hovertemplate"]
    zero_lines = [shape for shape in plot.layout["shapes"] if shape["type"] == "line"]
    assert len(zero_lines) == 8
    qq_lines = [
        shape
        for shape in zero_lines
        if shape["x0"] == shape["y0"] and shape["x1"] == shape["y1"] and shape["x0"] != 0
    ]
    assert len(qq_lines) == 2
    json.dumps(plot.model_dump(), allow_nan=False)


def test_linear_residual_plot_handles_missing_regression_and_null_standardized() -> None:
    short = compute_simple_linear_regression(
        make_input([["1", "2", "3"], ["2", "4", "5"]]),
        SimpleLinearRegressionParams(),
    )
    assert short.y_results[0].residual_points == []
    assert build_simple_linear_residual_plot(short) is None

    perfect = compute_simple_linear_regression(
        make_input([[str(x), str(2.0 * x), ""] for x in range(1, 5)]),
        SimpleLinearRegressionParams(),
    )
    points = perfect.y_results[0].residual_points
    assert len(points) == 4
    assert all(point.standardized_residual is None for point in points)
    assert build_simple_linear_residual_plot(perfect) is None

    result = compute_simple_linear_regression(
        make_input(two_y_rows()), SimpleLinearRegressionParams()
    )
    first = result.y_results[0]
    partial_points = list(first.residual_points)
    partial_points[0] = partial_points[0].model_copy(update={"standardized_residual": None})
    partial_y = first.model_copy(update={"residual_points": partial_points})
    partial = result.model_copy(update={"y_results": [partial_y, result.y_results[1]]})
    plot = build_simple_linear_residual_plot(partial)
    assert plot is not None
    assert len(plot.data[0]["x"]) == len(first.residual_points) - 1
    assert plot.data[2]["x"] == [2.0, 3.0, 4.0, 5.0, 6.0]
    assert len(plot.data[3]["x"]) == len(first.residual_points) - 1
