from __future__ import annotations

import json

from app.graphs.residual_plots import (
    build_comparison_residual_plot,
    build_fit_residual_plot,
    build_global_comparison_residual_plot,
)
from app.stats.nonlinear_model_comparison import compute_nonlinear_model_comparison
from app.stats.nonlinear_model_comparison_global import (
    compute_global_nonlinear_model_comparison,
)
from app.stats.nonlinear_model_comparison_global_models import (
    GlobalNonlinearModelComparisonParams,
    GlobalNonlinearModelSpec,
)
from app.stats.nonlinear_model_comparison_models import (
    NonlinearModelComparisonParams,
    NonlinearModelSpec,
)
from app.stats.nonlinear_regression import compute_nonlinear_regression
from app.stats.nonlinear_regression_models import (
    NonlinearRegressionInput,
    NonlinearRegressionParams,
)


def make_input(
    y_titles: list[str],
    rows: list[list[str | None]],
    *,
    x_title: str = "X",
) -> NonlinearRegressionInput:
    return NonlinearRegressionInput(
        table_id=1,
        table_name="Test",
        kind="xy",
        columns=[{"title": x_title, "role": "x"}]
        + [{"title": title, "role": "y"} for title in y_titles],
        rows=rows,
    )


def two_y_rows(count: int = 7) -> list[list[str | None]]:
    rows: list[list[str | None]] = []
    for x in range(1, count + 1):
        y1 = 2.0 + 3.0 * x + (0.2 if x % 2 else -0.2)
        y2 = 4.0 + 2.0 * x + (0.15 if x % 2 else -0.15)
        rows.append([str(x), str(y1), str(y2)])
    return rows


def test_fit_residual_plot_uses_standardized_residuals_for_separate_fits() -> None:
    result = compute_nonlinear_regression(
        make_input(["Y<1>", "Y2"], two_y_rows()),
        NonlinearRegressionParams(equation="linear"),
    )
    plot = build_fit_residual_plot(result)
    assert plot is not None
    assert plot.layout["title"]["text"] == "Residuals: straight line"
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
    assert plot.layout["xaxis"]["title"]["text"] == "X"
    assert plot.layout["xaxis2"]["title"]["text"] == "Fitted value"
    assert plot.layout["xaxis3"]["title"]["text"] == "Observation<br>order"
    assert plot.layout["xaxis4"]["title"]["text"] == "Theoretical<br>normal quantile"
    assert plot.layout["xaxis5"]["title"]["text"] == "X"
    assert plot.layout["yaxis"]["title"]["text"] == "Standardized residual"
    assert plot.layout["yaxis3"]["title"]["text"] == "Standardized residual"
    assert plot.layout["yaxis5"]["title"]["text"] == "Standardized residual"
    assert plot.layout["yaxis7"]["title"]["text"] == "Standardized residual"
    for right_axis in ("yaxis2", "yaxis4", "yaxis6", "yaxis8"):
        assert "title" not in plot.layout[right_axis]
        assert plot.layout[right_axis]["showticklabels"] is False
    assert plot.layout["showlegend"] is True
    assert len(plot.data) == 8
    for panel_index, yr in enumerate(result.y_results):
        by_x, by_fitted, by_order, by_qq = plot.data[panel_index * 4 : panel_index * 4 + 4]
        for trace in (by_x, by_fitted, by_order, by_qq):
            assert trace["name"] == "Residuals"
            assert trace["mode"] == "markers"
            assert trace["marker"]["color"] == "#2f6f9f"
        assert by_x["showlegend"] is (panel_index == 0)
        assert by_fitted["showlegend"] is False
        assert by_order["showlegend"] is False
        assert by_qq["showlegend"] is False
        assert by_x["x"] == [point.x for point in yr.fit.residual_points]
        assert by_fitted["x"] == [point.fitted for point in yr.fit.residual_points]
        assert by_order["x"] == [float(index) for index in range(1, 8)]
        expected_y = [point.standardized_residual for point in yr.fit.residual_points]
        assert by_x["y"] == expected_y
        assert by_fitted["y"] == expected_y
        assert by_order["y"] == expected_y
        assert by_qq["y"] == sorted(expected_y)
    assert "Y&lt;1&gt;" in plot.data[0]["hovertemplate"]
    json.dumps(plot.model_dump(), allow_nan=False)


def test_fit_residual_plot_uses_global_fit_y_results() -> None:
    result = compute_nonlinear_regression(
        make_input(["Y1", "Y2"], two_y_rows()),
        NonlinearRegressionParams(equation="linear", shared_parameters=["Slope"]),
    )
    plot = build_fit_residual_plot(result)
    assert plot is not None
    assert plot.layout["title"]["text"] == "Residuals: straight line"
    assert len(plot.data) == 8
    assert plot.data[0]["x"] == [point.x for point in result.global_y_results[0].residual_points]
    assert plot.data[1]["x"] == [
        point.fitted for point in result.global_y_results[0].residual_points
    ]
    json.dumps(plot.model_dump(), allow_nan=False)

    failed = compute_nonlinear_regression(
        make_input(["Y"], [["1", "2"], ["2", "4"]]),
        NonlinearRegressionParams(equation="linear"),
    )
    assert build_fit_residual_plot(failed) is None


def test_comparison_residual_plot_overlays_both_models_and_skips_failed_model() -> None:
    rows = two_y_rows()
    result = compute_nonlinear_model_comparison(
        make_input(["Y1", "Y2"], rows),
        NonlinearModelComparisonParams(
            model_a=NonlinearModelSpec(equation="linear", fixed_values={"Intercept": 0.0}),
            model_b=NonlinearModelSpec(equation="linear"),
            nested="a_in_b",
        ),
    )
    plot = build_comparison_residual_plot(result)
    assert plot is not None
    assert plot.layout["title"]["text"] == "Nonlinear model comparison residuals"
    assert len(plot.data) == 16
    first_panel = plot.data[:8]
    assert [trace["name"] for trace in first_panel] == [
        "Model A: straight line",
        "Model B: straight line",
        "Model A: straight line",
        "Model B: straight line",
        "Model A: straight line",
        "Model B: straight line",
        "Model A: straight line",
        "Model B: straight line",
    ]
    assert [trace["marker"]["color"] for trace in first_panel] == [
        "#2f6f9f",
        "#b23a48",
        "#2f6f9f",
        "#b23a48",
        "#2f6f9f",
        "#b23a48",
        "#2f6f9f",
        "#b23a48",
    ]
    assert first_panel[0]["showlegend"] is True
    assert first_panel[1]["showlegend"] is True
    assert all(trace["showlegend"] is False for trace in first_panel[2:])
    yr = result.y_results[0]
    assert first_panel[0]["x"] == [point.x for point in yr.model_a.residual_points]
    assert first_panel[2]["x"] == [point.fitted for point in yr.model_a.residual_points]
    assert first_panel[1]["y"] == [
        point.standardized_residual for point in yr.model_b.residual_points
    ]
    assert first_panel[4]["x"] == [float(index) for index in range(1, 8)]
    assert first_panel[7]["y"] == sorted(
        point.standardized_residual for point in yr.model_b.residual_points
    )
    json.dumps(plot.model_dump(), allow_nan=False)

    partial = compute_nonlinear_model_comparison(
        make_input(["Y"], rows),
        NonlinearModelComparisonParams(
            model_a=NonlinearModelSpec(equation="linear", fixed_values={"Intercept": 0.0}),
            model_b=NonlinearModelSpec(
                equation="linear",
                bounds={"Slope": {"lower": 100.0, "upper": 200.0}},
            ),
            nested="none",
        ),
    )
    partial_plot = build_comparison_residual_plot(partial)
    assert partial_plot is not None
    assert [trace["name"] for trace in partial_plot.data] == [
        "Model A: straight line",
        "Model A: straight line",
        "Model A: straight line",
        "Model A: straight line",
    ]

    both_failed = compute_nonlinear_model_comparison(
        make_input(["Y"], [["1", "2"], ["2", "4"]]),
        NonlinearModelComparisonParams(
            model_a=NonlinearModelSpec(equation="linear"),
            model_b=NonlinearModelSpec(equation="linear"),
            nested="none",
        ),
    )
    assert build_comparison_residual_plot(both_failed) is None


def test_global_comparison_residual_plot_overlays_both_models_per_y() -> None:
    result = compute_global_nonlinear_model_comparison(
        make_input(["Y1", "Y2"], two_y_rows()),
        GlobalNonlinearModelComparisonParams(
            model_a=GlobalNonlinearModelSpec(
                equation="linear",
                shared_parameters=["Slope"],
                fixed_values={"Intercept": 0.0},
            ),
            model_b=GlobalNonlinearModelSpec(equation="linear", shared_parameters=["Slope"]),
            nested="a_in_b",
        ),
    )
    plot = build_global_comparison_residual_plot(result)
    assert plot is not None
    assert plot.layout["title"]["text"] == "Global nonlinear model comparison residuals"
    assert len(plot.data) == 16
    assert [annotation["text"] for annotation in plot.layout["annotations"]] == [
        "Y1<br>residual vs X",
        "Y1<br>residual vs fitted",
        "Y1<br>residual vs order",
        "Y1<br>normal Q-Q",
        "Y2<br>residual vs X",
        "Y2<br>residual vs fitted",
        "Y2<br>residual vs order",
        "Y2<br>normal Q-Q",
    ]
    assert plot.layout["xaxis"]["title"]["text"] == "X"
    assert plot.layout["xaxis2"]["title"]["text"] == "Fitted value"
    assert plot.layout["xaxis3"]["title"]["text"] == "Observation<br>order"
    assert plot.layout["xaxis4"]["title"]["text"] == "Theoretical<br>normal quantile"
    assert plot.data[0]["name"] == "Model A: straight line"
    assert plot.data[1]["name"] == "Model B: straight line"
    assert plot.data[0]["marker"]["color"] == "#2f6f9f"
    assert plot.data[1]["marker"]["color"] == "#b23a48"
    assert plot.data[4]["x"] == [float(index) for index in range(1, 8)]
    assert plot.data[7]["y"] == sorted(
        point.standardized_residual for point in result.model_b.y_results[0].residual_points
    )
    json.dumps(plot.model_dump(), allow_nan=False)

    failed = compute_global_nonlinear_model_comparison(
        make_input(["Y1", "Y2"], [["1", "2", ""], ["2", "3", ""]]),
        GlobalNonlinearModelComparisonParams(
            model_a=GlobalNonlinearModelSpec(equation="linear", shared_parameters=["Slope"]),
            model_b=GlobalNonlinearModelSpec(equation="linear", shared_parameters=["Slope"]),
            nested="none",
        ),
    )
    assert build_global_comparison_residual_plot(failed) is None
