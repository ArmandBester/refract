from __future__ import annotations

from pathlib import Path

from app.graphs.bubble import compute_bubble_graph
from app.graphs.bubble_models import BubbleGraphInput, BubbleGraphParams
from app.graphs.models import GraphColumnSpec
from tests.golden.golden_checks import (
    assert_close,
    assert_close_sequence,
    load_expected,
    load_table,
)

GOLDEN_DIR = Path(__file__).parent / "bubble_trend_weighted_std_outlier"


def test_bubble_trend_weighted_std_outlier_matches_r_golden() -> None:
    titles, rows = load_table(GOLDEN_DIR)
    expected = load_expected(GOLDEN_DIR)
    columns = [GraphColumnSpec(title=title, role="value", group=None) for title in titles]
    data = BubbleGraphInput(
        table_id=1,
        table_name="Bubble trend weighted outlier golden",
        kind="multiple_variables",
        columns=columns,
        rows=rows,
    )
    result = compute_bubble_graph(
        data,
        BubbleGraphParams(
            x_column=0,
            y_column=1,
            size_column=2,
            trend_line="linear",
            trend_line_weighted_by_size=True,
            trend_line_confidence_level=float(expected["confidence_level"]),
        ),
    )
    assert len(result.trend_line_results) == 1
    trend = result.trend_line_results[0]
    assert trend.label == "all"
    assert trend.point_count == int(expected["point_count"])
    assert_close(trend.slope, float(expected["slope"]), label="slope", rtol=1e-9, atol=1e-12)
    assert_close(
        trend.intercept, float(expected["intercept"]), label="intercept", rtol=1e-9, atol=1e-12
    )
    assert_close(
        trend.r_squared, float(expected["r_squared"]), label="r_squared", rtol=1e-9, atol=1e-12
    )
    assert_close(trend.p_value, float(expected["p_value"]), label="p_value", rtol=1e-9, atol=1e-12)
    assert_close(
        trend.slope_stderr,
        float(expected["slope_stderr"]),
        label="slope_stderr",
        rtol=1e-9,
        atol=1e-12,
    )
    assert_close(
        trend.intercept_stderr,
        float(expected["intercept_stderr"]),
        label="intercept_stderr",
        rtol=1e-9,
        atol=1e-12,
    )
    assert_close(
        trend.slope_ci_lower,
        float(expected["slope_ci_lower"]),
        label="slope_ci_lower",
        rtol=1e-9,
        atol=1e-12,
    )
    assert_close(
        trend.slope_ci_upper,
        float(expected["slope_ci_upper"]),
        label="slope_ci_upper",
        rtol=1e-9,
        atol=1e-12,
    )
    assert_close(
        trend.intercept_ci_lower,
        float(expected["intercept_ci_lower"]),
        label="intercept_ci_lower",
        rtol=1e-9,
        atol=1e-12,
    )
    assert_close(
        trend.intercept_ci_upper,
        float(expected["intercept_ci_upper"]),
        label="intercept_ci_upper",
        rtol=1e-9,
        atol=1e-12,
    )
    assert trend.confidence_level == float(expected["confidence_level"])
    assert_close(
        trend.residual_sum_of_squares,
        float(expected["residual_sum_of_squares"]),
        label="residual_sum_of_squares",
        rtol=1e-9,
        atol=1e-12,
    )
    assert_close(
        trend.residual_standard_error,
        float(expected["residual_standard_error"]),
        label="residual_standard_error",
        rtol=1e-9,
        atol=1e-12,
    )
    assert trend.residual_degrees_of_freedom == int(expected["residual_degrees_of_freedom"])

    expected_influence = expected["influence"]
    assert trend.influence.available == bool(expected_influence["available"])
    assert (
        trend.influence.standardized_residual_threshold
        == expected_influence["standardized_residual_threshold"]
    )
    assert_close(
        trend.influence.cooks_distance_threshold,
        float(expected_influence["cooks_distance_threshold"]),
        label="influence.cooks_distance_threshold",
        rtol=1e-9,
        atol=1e-12,
    )
    assert_close(
        trend.influence.leverage_threshold,
        float(expected_influence["leverage_threshold"]),
        label="influence.leverage_threshold",
        rtol=1e-9,
        atol=1e-12,
    )
    assert len(trend.influence.points) == len(expected_influence["points"])
    for actual_point, expected_point in zip(
        trend.influence.points, expected_influence["points"], strict=True
    ):
        assert_close(
            actual_point.standardized_residual,
            float(expected_point["standardized_residual"]),
            label="influence.standardized_residual",
            rtol=1e-9,
            atol=1e-12,
        )
        assert_close(
            actual_point.leverage,
            float(expected_point["leverage"]),
            label="influence.leverage",
            rtol=1e-9,
            atol=1e-12,
        )
        assert_close(
            actual_point.cooks_distance,
            float(expected_point["cooks_distance"]),
            label="influence.cooks_distance",
            rtol=1e-9,
            atol=1e-12,
        )
        assert actual_point.standardized_residual_flagged == bool(
            expected_point["standardized_residual_flagged"]
        )
        assert actual_point.cooks_distance_flagged == bool(expected_point["cooks_distance_flagged"])
        assert actual_point.leverage_flagged == bool(expected_point["leverage_flagged"])

    xs = [float(row[0]) for row in rows]
    influence_plot = result.influence_plot
    assert influence_plot is not None
    assert len(influence_plot.data) == 3
    assert influence_plot.data[0]["mode"] == "markers"
    assert influence_plot.data[1]["mode"] == "markers"
    std_xs = [
        x
        for x, point in zip(xs, trend.influence.points, strict=True)
        if point.standardized_residual is not None
    ]
    std_ys = [
        point.standardized_residual
        for point in trend.influence.points
        if point.standardized_residual is not None
    ]
    cook_xs = [
        x
        for x, point in zip(xs, trend.influence.points, strict=True)
        if point.cooks_distance is not None
    ]
    cook_ys = [
        point.cooks_distance for point in trend.influence.points if point.cooks_distance is not None
    ]
    assert_close_sequence(
        influence_plot.data[0]["x"], std_xs, label="influence_plot_std_x", rtol=0, atol=0
    )
    assert_close_sequence(
        influence_plot.data[0]["y"], std_ys, label="influence_plot_std_y", rtol=1e-9, atol=1e-12
    )
    assert_close_sequence(
        influence_plot.data[1]["x"], cook_xs, label="influence_plot_cook_x", rtol=0, atol=0
    )
    assert_close_sequence(
        influence_plot.data[1]["y"], cook_ys, label="influence_plot_cook_y", rtol=1e-9, atol=1e-12
    )
    std_colors = influence_plot.data[0]["marker"]["color"]
    cook_colors = influence_plot.data[1]["marker"]["color"]
    assert std_colors == [
        "#b23a48" if point.standardized_residual_flagged else "#333333"
        for point in trend.influence.points
        if point.standardized_residual is not None
    ]
    assert cook_colors == [
        "#b23a48" if point.cooks_distance_flagged else "#333333"
        for point in trend.influence.points
        if point.cooks_distance is not None
    ]
    assert "shapes" in influence_plot.layout
    assert len(influence_plot.layout["shapes"]) == 5
    cook_threshold_shapes = [
        shape
        for shape in influence_plot.layout["shapes"]
        if shape.get("y0") == trend.influence.cooks_distance_threshold
    ]
    assert len(cook_threshold_shapes) == 1

    confidence_band_trace = next(
        (
            trace
            for trace in result.figure.data
            if trace.get("name", "").endswith("confidence band")
        ),
        None,
    )
    assert confidence_band_trace is not None, "confidence band trace missing"
    expected_band = expected["confidence_band"]
    assert_close_sequence(
        confidence_band_trace["x"],
        expected_band["x"],
        label="confidence_band_x",
        rtol=1e-9,
        atol=1e-12,
    )
    assert_close_sequence(
        confidence_band_trace["y"],
        expected_band["y"],
        label="confidence_band_y",
        rtol=1e-9,
        atol=1e-12,
    )

    prediction_band_trace = next(
        (
            trace
            for trace in result.figure.data
            if trace.get("name", "").endswith("prediction band")
        ),
        None,
    )
    assert prediction_band_trace is not None, "prediction band trace missing"
    expected_prediction_band = expected["prediction_band"]
    assert_close_sequence(
        prediction_band_trace["x"],
        expected_prediction_band["x"],
        label="prediction_band_x",
        rtol=1e-9,
        atol=1e-12,
    )
    assert_close_sequence(
        prediction_band_trace["y"],
        expected_prediction_band["y"],
        label="prediction_band_y",
        rtol=1e-9,
        atol=1e-12,
    )
