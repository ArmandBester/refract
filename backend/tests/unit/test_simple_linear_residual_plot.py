from __future__ import annotations

import json

from app.graphs.residual_plots import build_simple_linear_residual_plot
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


def test_linear_residual_plot_uses_standardized_residuals_per_y_column() -> None:
    result = compute_simple_linear_regression(
        make_input(two_y_rows()), SimpleLinearRegressionParams()
    )
    plot = build_simple_linear_residual_plot(result)
    assert plot is not None
    assert plot.layout["title"]["text"] == "Residuals: simple linear regression"
    assert [annotation["text"] for annotation in plot.layout["annotations"]] == [
        "Y&lt;1&gt;<br>residual vs X",
        "Y&lt;1&gt;<br>residual vs fitted",
        "Y2<br>residual vs X",
        "Y2<br>residual vs fitted",
    ]
    assert plot.layout["showlegend"] is True
    assert len(plot.data) == 4
    for panel_index, yr in enumerate(result.y_results):
        left = plot.data[panel_index * 2]
        right = plot.data[panel_index * 2 + 1]
        assert left["name"] == "Residuals"
        assert right["name"] == "Residuals"
        assert left["mode"] == "markers"
        assert right["mode"] == "markers"
        assert left["marker"]["color"] == "#2f6f9f"
        assert left["showlegend"] is (panel_index == 0)
        assert right["showlegend"] is False
        assert left["x"] == [point.x for point in yr.residual_points]
        assert right["x"] == [point.fitted for point in yr.residual_points]
        assert left["y"] == [point.standardized_residual for point in yr.residual_points]
        assert right["y"] == left["y"]
        assert left["y"] == [point.standardized_residual for point in yr.influence.points]
    assert "Y&lt;1&gt;" in plot.data[0]["hovertemplate"]
    assert "Y&lt;1&gt;" in plot.data[1]["hovertemplate"]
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
