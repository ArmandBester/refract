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

GOLDEN_DIR = Path(__file__).parent / "bubble_trend_weighted_per_category"

_CATEGORY_COLORS = {"a": "#2f6f9f", "b": "#c0504d"}


def test_bubble_trend_weighted_per_category_matches_r_golden() -> None:
    titles, rows = load_table(GOLDEN_DIR)
    expected = load_expected(GOLDEN_DIR)
    columns = [GraphColumnSpec(title=title, role="value", group=None) for title in titles]
    data = BubbleGraphInput(
        table_id=1,
        table_name="Bubble trend weighted per category golden",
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
            color_column=3,
            color_column_type="categorical",
            trend_line="linear_by_category",
            trend_line_weighted_by_size=True,
            trend_line_confidence_level=float(expected["confidence_level"]),
        ),
    )
    assert len(result.trend_line_results) == len(expected["trends"])
    expected_by_label = {item["label"]: item for item in expected["trends"]}

    xs_by_category: dict[str, list[float]] = {}
    for row in rows:
        xs_by_category.setdefault(row[3], []).append(float(row[0]))

    for trend in result.trend_line_results:
        exp = expected_by_label[trend.label]
        assert trend.label == exp["label"]
        assert trend.point_count == int(exp["point_count"])
        assert_close(trend.slope, float(exp["slope"]), label=f"{trend.label}.slope", rtol=1e-9, atol=1e-12)
        assert_close(trend.intercept, float(exp["intercept"]), label=f"{trend.label}.intercept", rtol=1e-9, atol=1e-12)
        assert_close(trend.r_squared, float(exp["r_squared"]), label=f"{trend.label}.r_squared", rtol=1e-9, atol=1e-12)
        assert_close(trend.p_value, float(exp["p_value"]), label=f"{trend.label}.p_value", rtol=1e-9, atol=1e-12)
        assert_close(trend.slope_stderr, float(exp["slope_stderr"]), label=f"{trend.label}.slope_stderr", rtol=1e-9, atol=1e-12)
        assert_close(trend.intercept_stderr, float(exp["intercept_stderr"]), label=f"{trend.label}.intercept_stderr", rtol=1e-9, atol=1e-12)
        assert_close(trend.slope_ci_lower, float(exp["slope_ci_lower"]), label=f"{trend.label}.slope_ci_lower", rtol=1e-9, atol=1e-12)
        assert_close(trend.slope_ci_upper, float(exp["slope_ci_upper"]), label=f"{trend.label}.slope_ci_upper", rtol=1e-9, atol=1e-12)
        assert_close(trend.intercept_ci_lower, float(exp["intercept_ci_lower"]), label=f"{trend.label}.intercept_ci_lower", rtol=1e-9, atol=1e-12)
        assert_close(trend.intercept_ci_upper, float(exp["intercept_ci_upper"]), label=f"{trend.label}.intercept_ci_upper", rtol=1e-9, atol=1e-12)
        assert trend.confidence_level == float(exp["confidence_level"])
        assert_close(trend.residual_sum_of_squares, float(exp["residual_sum_of_squares"]), label=f"{trend.label}.rss", rtol=1e-9, atol=1e-12)
        assert_close(trend.residual_standard_error, float(exp["residual_standard_error"]), label=f"{trend.label}.rse", rtol=1e-9, atol=1e-12)
        assert trend.residual_degrees_of_freedom == int(exp["residual_degrees_of_freedom"])

        exp_inf = exp["influence"]
        assert trend.influence.available == bool(exp_inf["available"])
        assert trend.influence.standardized_residual_threshold == exp_inf["standardized_residual_threshold"]
        assert_close(trend.influence.cooks_distance_threshold, float(exp_inf["cooks_distance_threshold"]), label=f"{trend.label}.cook_threshold", rtol=1e-9, atol=1e-12)
        assert len(trend.influence.points) == len(exp_inf["points"])
        for actual_point, expected_point in zip(trend.influence.points, exp_inf["points"], strict=True):
            assert_close(actual_point.standardized_residual, float(expected_point["standardized_residual"]), label=f"{trend.label}.std", rtol=1e-9, atol=1e-12)
            assert_close(actual_point.leverage, float(expected_point["leverage"]), label=f"{trend.label}.lev", rtol=1e-9, atol=1e-12)
            assert_close(actual_point.cooks_distance, float(expected_point["cooks_distance"]), label=f"{trend.label}.cook", rtol=1e-9, atol=1e-12)
            assert actual_point.standardized_residual_flagged == bool(expected_point["standardized_residual_flagged"])
            assert actual_point.cooks_distance_flagged == bool(expected_point["cooks_distance_flagged"])
            assert actual_point.leverage_flagged == bool(expected_point["leverage_flagged"])

    influence_plot = result.influence_plot
    assert influence_plot is not None
    assert len(influence_plot.data) == 3 * len(expected["trends"]) + 1
    color = None
    for i, trend in enumerate(result.trend_line_results):
        color = _CATEGORY_COLORS[trend.label]
        std_trace = influence_plot.data[3 * i]
        cook_trace = influence_plot.data[3 * i + 1]
        leverage_trace = influence_plot.data[3 * i + 2]
        assert std_trace["mode"] == "markers"
        assert cook_trace["mode"] == "markers"
        assert std_trace["name"] == trend.label
        assert cook_trace["name"] == trend.label
        std_xs = [x for x, point in zip(xs_by_category[trend.label], trend.influence.points, strict=True) if point.standardized_residual is not None]
        std_ys = [point.standardized_residual for point in trend.influence.points if point.standardized_residual is not None]
        cook_xs = [x for x, point in zip(xs_by_category[trend.label], trend.influence.points, strict=True) if point.cooks_distance is not None]
        cook_ys = [point.cooks_distance for point in trend.influence.points if point.cooks_distance is not None]
        assert_close_sequence(std_trace["x"], std_xs, label=f"{trend.label}.std_x", rtol=0, atol=0)
        assert_close_sequence(std_trace["y"], std_ys, label=f"{trend.label}.std_y", rtol=1e-9, atol=1e-12)
        assert_close_sequence(cook_trace["x"], cook_xs, label=f"{trend.label}.cook_x", rtol=0, atol=0)
        assert_close_sequence(cook_trace["y"], cook_ys, label=f"{trend.label}.cook_y", rtol=1e-9, atol=1e-12)
        assert std_trace["marker"]["color"] == [
            "#b23a48" if point.standardized_residual_flagged else color
            for point in trend.influence.points
            if point.standardized_residual is not None
        ]
        assert cook_trace["marker"]["color"] == [
            "#b23a48" if point.cooks_distance_flagged else color
            for point in trend.influence.points
            if point.cooks_distance is not None
        ]

    assert "shapes" in influence_plot.layout
    assert len(influence_plot.layout["shapes"]) == 5
    cook_threshold_shapes = [
        shape for shape in influence_plot.layout["shapes"]
        if shape.get("y0") == result.trend_line_results[0].influence.cooks_distance_threshold
    ]
    assert len(cook_threshold_shapes) == 1