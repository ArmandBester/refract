from __future__ import annotations

import json

from app.graphs.nonlinear_fit_plots import (
    build_global_comparison_plot,
    build_global_fit_plot,
    build_model_comparison_plot,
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


def test_global_fit_plot_draws_points_band_and_curve_per_y() -> None:
    result = compute_nonlinear_regression(
        make_input(["Y<1>", "Y2"], two_y_rows()),
        NonlinearRegressionParams(
            equation="linear",
            shared_parameters=["Slope"],
            confidence_level=0.9,
        ),
    )
    plot = build_global_fit_plot(result)
    assert plot is not None
    assert plot.layout["title"]["text"] == "Global nonlinear fit: straight line"
    assert plot.layout["yaxis"]["title"]["text"] == "Y&lt;1&gt;"
    assert plot.layout["yaxis2"]["title"]["text"] == "Y2"
    assert plot.layout["xaxis2"]["title"]["text"] == "X"
    assert plot.layout["showlegend"] is True
    assert len(plot.data) == 12
    names = [trace.get("name") for trace in plot.data]
    assert names == [
        "Observed points",
        None,
        "90% prediction band",
        None,
        "90% confidence band",
        "Fitted curve: straight line",
        "Observed points",
        None,
        "90% prediction band",
        None,
        "90% confidence band",
        "Fitted curve: straight line",
    ]
    assert plot.data[0]["showlegend"] is True
    assert plot.data[6]["showlegend"] is False
    assert plot.data[1]["showlegend"] is False
    assert plot.data[2]["fill"] == "tonexty"
    assert plot.data[4]["fill"] == "tonexty"
    assert plot.data[5]["line"]["color"] == "#2f6f9f"
    assert "&lt;1&gt;" in plot.data[0]["hovertemplate"]
    assert len(plot.data[0]["x"]) == 7
    assert len(plot.data[5]["x"]) == 100
    json.dumps(plot.model_dump(), allow_nan=False)

    separate = compute_nonlinear_regression(
        make_input(["Y"], two_y_rows()),
        NonlinearRegressionParams(equation="linear"),
    )
    assert build_global_fit_plot(separate) is None

    failed = compute_nonlinear_regression(
        make_input(["Y"], [["1", "2"], ["2", "4"]]),
        NonlinearRegressionParams(equation="linear"),
    )
    assert build_global_fit_plot(failed) is None


def test_model_comparison_plot_draws_both_models_and_skips_failed_model() -> None:
    rows = two_y_rows()
    data = make_input(["Y1", "Y2"], rows)
    result = compute_nonlinear_model_comparison(
        data,
        NonlinearModelComparisonParams(
            model_a=NonlinearModelSpec(equation="linear", fixed_values={"Intercept": 0.0}),
            model_b=NonlinearModelSpec(equation="linear"),
            nested="a_in_b",
        ),
    )
    plot = build_model_comparison_plot(result)
    assert plot is not None
    assert plot.layout["title"]["text"] == "Nonlinear model comparison"
    assert len(plot.data) == 6
    assert [trace["name"] for trace in plot.data] == [
        "Observed points",
        "Model A: straight line",
        "Model B: straight line",
        "Observed points",
        "Model A: straight line",
        "Model B: straight line",
    ]
    assert plot.data[1]["line"]["color"] == "#2f6f9f"
    assert plot.data[2]["line"]["color"] == "#b23a48"
    assert plot.data[0]["showlegend"] is True
    assert plot.data[3]["showlegend"] is False
    assert plot.data[3]["yaxis"] == "y2"
    assert plot.layout["yaxis2"]["title"]["text"] == "Y2"
    assert plot.layout["xaxis2"]["title"]["text"] == "X"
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
    partial_plot = build_model_comparison_plot(partial)
    assert partial_plot is not None
    assert [trace.get("name") for trace in partial_plot.data] == [
        "Observed points",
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
    assert build_model_comparison_plot(both_failed) is None


def test_global_comparison_plot_draws_shared_models_per_y() -> None:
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
    plot = build_global_comparison_plot(result)
    assert plot is not None
    assert plot.layout["title"]["text"] == "Global nonlinear model comparison"
    assert len(plot.data) == 6
    assert [trace.get("name") for trace in plot.data] == [
        "Observed points",
        "Model A: straight line",
        "Model B: straight line",
        "Observed points",
        "Model A: straight line",
        "Model B: straight line",
    ]
    assert plot.layout["yaxis"]["title"]["text"] == "Y1"
    assert plot.layout["yaxis2"]["title"]["text"] == "Y2"
    assert plot.layout["xaxis2"]["title"]["text"] == "X"
    json.dumps(plot.model_dump(), allow_nan=False)

    failed = compute_global_nonlinear_model_comparison(
        make_input(["Y1", "Y2"], [["1", "2", ""], ["2", "3", ""]]),
        GlobalNonlinearModelComparisonParams(
            model_a=GlobalNonlinearModelSpec(equation="linear", shared_parameters=["Slope"]),
            model_b=GlobalNonlinearModelSpec(equation="linear", shared_parameters=[]),
            nested="none",
        ),
    )
    assert build_global_comparison_plot(failed) is None
