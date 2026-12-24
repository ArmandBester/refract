from __future__ import annotations

import json

from app.graphs.residual_plots import build_multiple_linear_residual_plot, normal_qq_points
from app.stats.multiple_linear_regression import compute_multiple_linear_regression
from app.stats.multiple_linear_regression_models import (
    MultipleLinearRegressionInput,
    MultipleLinearRegressionParams,
)


def make_input(rows: list[list[str | None]]) -> MultipleLinearRegressionInput:
    return MultipleLinearRegressionInput(
        table_id=1,
        table_name="Test",
        kind="xy",
        columns=[
            {"title": "X1", "role": "x"},
            {"title": "X2", "role": "x"},
            {"title": "Y<1>", "role": "y"},
            {"title": "Y2", "role": "y"},
        ],
        rows=rows,
    )


def two_y_rows() -> list[list[str | None]]:
    rows: list[list[str | None]] = []
    for x1 in range(1, 9):
        x2 = (x1 * 3) % 5 + 1
        y1 = 2.0 + 1.5 * x1 - 0.5 * x2 + (0.2 if x1 % 2 else -0.2)
        y2 = 5.0 - 0.3 * x1 + 2.0 * x2 + (0.15 if x1 % 2 else -0.15)
        rows.append([str(x1), str(x2), str(y1), str(y2)])
    return rows


def test_mlr_residual_plot_has_leverage_fitted_order_and_qq_panels_per_y() -> None:
    result = compute_multiple_linear_regression(
        make_input(two_y_rows()), MultipleLinearRegressionParams()
    )
    plot = build_multiple_linear_residual_plot(result)
    assert plot is not None
    assert plot.layout["title"]["text"] == "Residuals: multiple linear regression"
    assert [annotation["text"] for annotation in plot.layout["annotations"]] == [
        "Y&lt;1&gt;<br>residual vs leverage",
        "Y&lt;1&gt;<br>residual vs fitted",
        "Y&lt;1&gt;<br>residual vs order",
        "Y&lt;1&gt;<br>normal Q-Q",
        "Y2<br>residual vs leverage",
        "Y2<br>residual vs fitted",
        "Y2<br>residual vs order",
        "Y2<br>normal Q-Q",
    ]
    assert plot.layout["showlegend"] is True
    assert len(plot.data) == 8
    for panel_index, yr in enumerate(result.y_results):
        by_leverage, by_fitted, by_order, by_qq = plot.data[panel_index * 4 : panel_index * 4 + 4]
        for trace in (by_leverage, by_fitted, by_order, by_qq):
            assert trace["name"] == "Residuals"
            assert trace["mode"] == "markers"
            assert trace["marker"]["color"] == "#2f6f9f"
            assert trace["showlegend"] is (panel_index == 0 and trace is by_leverage)
        expected_y = [point.standardized_residual for point in yr.residual_points]
        assert by_leverage["x"] == [point.leverage for point in yr.residual_points]
        assert by_fitted["x"] == [point.fitted for point in yr.residual_points]
        assert by_order["x"] == [float(index) for index in range(1, 9)]
        assert by_order["y"] == expected_y
        qq = normal_qq_points([value for value in expected_y if value is not None])
        assert by_qq["x"] == [pair[0] for pair in qq]
        assert by_qq["y"] == [pair[1] for pair in qq]
        assert by_leverage["y"] == expected_y
        assert by_fitted["y"] == expected_y
    assert "Y&lt;1&gt;" in plot.data[0]["hovertemplate"]
    assert "Leverage: %{x}" in plot.data[0]["hovertemplate"]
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


def test_mlr_residual_plot_handles_missing_fit_and_null_standardized() -> None:
    short = compute_multiple_linear_regression(
        make_input(
            [
                ["1", "2", "3", "4"],
                ["2", "1", "5", "6"],
                ["3", "4", "7", "8"],
            ]
        ),
        MultipleLinearRegressionParams(),
    )
    assert short.y_results[0].residual_points == []
    assert build_multiple_linear_residual_plot(short) is None

    constant_rows: list[list[str | None]] = []
    for x1 in range(1, 9):
        x2 = (x1 * 3) % 5 + 1
        constant_rows.append([str(x1), str(x2), "5", ""])
    constant = compute_multiple_linear_regression(
        make_input(constant_rows), MultipleLinearRegressionParams()
    )
    assert constant.y_results[0].regression.available is True
    points = constant.y_results[0].residual_points
    assert len(points) == 8
    assert all(point.standardized_residual is None for point in points)
    assert build_multiple_linear_residual_plot(constant) is None

    result = compute_multiple_linear_regression(
        make_input(two_y_rows()), MultipleLinearRegressionParams()
    )
    first = result.y_results[0]
    partial_points = list(first.residual_points)
    partial_points[0] = partial_points[0].model_copy(update={"standardized_residual": None})
    partial_y = first.model_copy(update={"residual_points": partial_points})
    partial = result.model_copy(update={"y_results": [partial_y, result.y_results[1]]})
    plot = build_multiple_linear_residual_plot(partial)
    assert plot is not None
    assert len(plot.data[0]["x"]) == len(first.residual_points) - 1
    assert plot.data[2]["x"] == [2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0]
    assert len(plot.data[3]["x"]) == len(first.residual_points) - 1
