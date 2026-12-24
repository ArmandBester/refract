import csv
import json
import math
from pathlib import Path

from app.graphs.nonlinear_fit_plots import build_model_comparison_plot
from app.graphs.nonlinear_residual_plots import build_comparison_residual_plot
from app.stats.nonlinear_model_comparison import compute_nonlinear_model_comparison
from app.stats.nonlinear_model_comparison_models import (
    NonlinearModelComparisonParams,
    NonlinearModelComparisonResult,
)
from app.stats.nonlinear_regression_models import (
    NonlinearRegressionColumn,
    NonlinearRegressionInput,
)

GOLDEN_DIR = Path(__file__).resolve().parents[1] / "golden" / "nonlinear_model_comparison"


def _load_input(filename: str) -> NonlinearRegressionInput:
    with (GOLDEN_DIR / filename).open(newline="", encoding="utf-8") as handle:
        reader = csv.reader(handle)
        header = next(reader)
        rows = [[cell if cell != "" else None for cell in row] for row in reader]
    return NonlinearRegressionInput(
        table_id=1,
        table_name="golden",
        kind="xy",
        columns=[
            NonlinearRegressionColumn(title=title, role="x" if title == "X" else "y")
            for title in header
        ],
        rows=rows,
    )


def _assert_close(
    actual: float | None,
    expected: float | None,
    *,
    label: str,
    atol: float = 1e-6,
    rtol: float = 1e-4,
) -> None:
    if expected is None:
        assert actual is None, f"{label}: expected None, got {actual!r}"
        return
    assert actual is not None, f"{label}: expected {expected!r}, got None"
    assert math.isclose(actual, expected, rel_tol=rtol, abs_tol=atol), (
        f"{label}: expected {expected!r}, got {actual!r}"
    )


def _assert_points(got_points, want_points, label: str) -> None:
    assert len(got_points) == len(want_points), label
    for got_point, want_point in zip(got_points, want_points, strict=True):
        _assert_close(got_point.x, want_point["x"], label=f"{label}.x")
        _assert_close(got_point.y, want_point["y"], label=f"{label}.y")


def _assert_model(got, want) -> None:
    assert got.available is want["available"]
    assert got.equation == want["equation"]
    assert got.equation_label == want["equation_label"]
    assert got.formula == want["formula"]
    assert got.n == want["n"]
    assert got.parameter_count == want["parameter_count"]
    assert got.fitted_parameter_count == want["fitted_parameter_count"]
    assert got.residual_degrees_of_freedom == want["residual_degrees_of_freedom"]
    assert got.initial_values == want["initial_values"]
    assert len(got.parameters) == len(want["parameters"])
    for got_param, want_param in zip(got.parameters, want["parameters"], strict=True):
        assert got_param.name == want_param["name"]
        assert got_param.fixed is want_param["fixed"]
        for field in ("estimate", "standard_error", "ci_lower", "ci_upper"):
            _assert_close(
                getattr(got_param, field),
                want_param[field],
                label=f"{got_param.name}.{field}",
                atol=1e-5,
            )
        for field in ("t", "p_value"):
            _assert_close(
                getattr(got_param, field),
                want_param[field],
                label=f"{got_param.name}.{field}",
                atol=2e-4,
                rtol=1e-3,
            )
    _assert_close(got.rss, want["rss"], label="rss", atol=1e-8)
    _assert_close(got.r_squared, want["r_squared"], label="r_squared")
    _assert_close(got.adjusted_r_squared, want["adjusted_r_squared"], label="adjusted_r_squared")
    _assert_close(
        got.residual_standard_error,
        want["residual_standard_error"],
        label="residual_standard_error",
    )
    _assert_close(got.aic, want["aic"], label="aic", atol=1e-5, rtol=1e-5)
    _assert_close(got.aicc, want["aicc"], label="aicc", atol=1e-5, rtol=1e-5)
    if want["aicc"] is None:
        assert got.note is not None
    else:
        assert got.note is None or "AICc" not in got.note
    _assert_points(got.curve, want["curve"], "curve")
    _assert_residual_points(got.residual_points, want["residual_points"], "residual_points")


def _assert_residual_points(got_points, want_points, label: str) -> None:
    assert len(got_points) == len(want_points), label
    for index, (got_point, want_point) in enumerate(
        zip(got_points, want_points, strict=True)
    ):
        _assert_close(got_point.x, want_point["x"], label=f"{label}.x[{index}]")
        _assert_close(
            got_point.fitted,
            want_point["fitted"],
            label=f"{label}.fitted[{index}]",
            atol=1e-5,
        )
        _assert_close(
            got_point.residual,
            want_point["residual"],
            label=f"{label}.residual[{index}]",
            atol=1e-5,
        )
        _assert_close(
            got_point.standardized_residual,
            want_point["standardized_residual"],
            label=f"{label}.standardized_residual[{index}]",
            atol=1e-3,
        )


def test_nonlinear_model_comparison_golden_against_r_nls() -> None:
    expected = json.loads((GOLDEN_DIR / "expected.json").read_text(encoding="utf-8"))
    assert len(expected["cases"]) == 7
    inputs: dict[str, NonlinearRegressionInput] = {}
    for case in expected["cases"]:
        params = NonlinearModelComparisonParams(**case["params"])
        assert params.model_dump(mode="json") == case["params"]
        if case["input"] not in inputs:
            inputs[case["input"]] = _load_input(case["input"])
        result: NonlinearModelComparisonResult = compute_nonlinear_model_comparison(
            inputs[case["input"]], params
        )
        assert result.x_column_title == "X"
        assert len(result.y_results) == len(case["y_results"])
        for got, want in zip(result.y_results, case["y_results"], strict=True):
            assert got.column_index == want["column_index"]
            assert got.title == want["title"]
            assert got.n_pairs == want["n_pairs"]
            assert got.missing_pairs == want["missing_pairs"]
            assert got.non_numeric_pairs == want["non_numeric_pairs"]
            assert got.weighted_out_pairs == want["weighted_out_pairs"]
            assert got.x_title == want["x_title"]
            _assert_points(got.observations, want["observations"], "observations")
            _assert_model(got.model_a, want["model_a"])
            _assert_model(got.model_b, want["model_b"])

            want_compare = want["aicc_comparison"]
            assert got.aicc_comparison.available is want_compare["available"]
            for field in (
                "delta_aicc_a",
                "delta_aicc_b",
                "akaike_weight_a",
                "akaike_weight_b",
            ):
                _assert_close(
                    getattr(got.aicc_comparison, field),
                    want_compare[field],
                    label=field,
                    atol=1e-5,
                    rtol=1e-5,
                )
            assert got.aicc_comparison.preferred == want_compare["preferred"]
            if not want_compare["available"]:
                assert got.aicc_comparison.note is not None

            want_f = want["extra_sum_of_squares_f"]
            assert got.extra_sum_of_squares_f.available is want_f["available"]
            _assert_close(
                got.extra_sum_of_squares_f.f,
                want_f["f"],
                label="f",
                atol=1e-5,
                rtol=1e-4,
            )
            assert got.extra_sum_of_squares_f.df_numerator == want_f["df_numerator"]
            assert got.extra_sum_of_squares_f.df_denominator == want_f["df_denominator"]
            _assert_close(
                got.extra_sum_of_squares_f.p_value,
                want_f["p_value"],
                label="p_value",
                atol=2e-4,
                rtol=1e-3,
            )
            if not want_f["available"]:
                assert got.extra_sum_of_squares_f.note is not None
        json.dumps(result.model_dump(), allow_nan=False)


def test_nonlinear_model_comparison_plot_golden_against_r_nls() -> None:
    expected = json.loads((GOLDEN_DIR / "expected.json").read_text(encoding="utf-8"))
    inputs: dict[str, NonlinearRegressionInput] = {}
    for case in expected["cases"]:
        if case["input"] not in inputs:
            inputs[case["input"]] = _load_input(case["input"])
        result = compute_nonlinear_model_comparison(
            inputs[case["input"]], NonlinearModelComparisonParams(**case["params"])
        )
        plot = build_model_comparison_plot(result)
        assert plot is not None
        assert plot.layout["title"]["text"] == "Nonlinear model comparison"
        y_results = case["y_results"]
        assert len(plot.data) == 3 * len(y_results)
        for panel_index, want in enumerate(y_results):
            offset = panel_index * 3
            observations = plot.data[offset]
            curve_a = plot.data[offset + 1]
            curve_b = plot.data[offset + 2]
            assert observations["name"] == "Observed points"
            assert observations["mode"] == "markers"
            _assert_trace_points(observations, want["observations"], "obs")
            assert curve_a["name"] == (
                f"Model A: {want['model_a']['equation_label']}"
            )
            assert curve_a["mode"] == "lines"
            assert curve_a["line"]["color"] == "#2f6f9f"
            _assert_trace_points(curve_a, want["model_a"]["curve"], "curve_a")
            assert curve_b["name"] == (
                f"Model B: {want['model_b']['equation_label']}"
            )
            assert curve_b["mode"] == "lines"
            assert curve_b["line"]["color"] == "#b23a48"
            _assert_trace_points(curve_b, want["model_b"]["curve"], "curve_b")
        assert plot.layout["yaxis"]["title"]["text"] == y_results[0]["title"]
        if len(y_results) > 1:
            assert plot.layout["yaxis2"]["title"]["text"] == y_results[1]["title"]
            assert plot.layout["xaxis2"]["title"]["text"] == "X"
        else:
            assert plot.layout["xaxis"]["title"]["text"] == "X"
        assert plot.layout["showlegend"] is True
        assert plot.layout["template"] == {}
        json.dumps(plot.model_dump(), allow_nan=False)


def test_nonlinear_model_comparison_residual_plot_golden_against_r_nls() -> None:
    expected = json.loads((GOLDEN_DIR / "expected.json").read_text(encoding="utf-8"))
    inputs: dict[str, NonlinearRegressionInput] = {}
    for case in expected["cases"]:
        if case["input"] not in inputs:
            inputs[case["input"]] = _load_input(case["input"])
        result = compute_nonlinear_model_comparison(
            inputs[case["input"]], NonlinearModelComparisonParams(**case["params"])
        )
        plot = build_comparison_residual_plot(result)
        assert plot is not None
        assert plot.layout["title"]["text"] == "Nonlinear model comparison residuals"
        y_results = case["y_results"]
        series = []
        for want in y_results:
            panel_series = []
            if want["model_a"]["residual_points"]:
                panel_series.append(
                    (
                        f"Model A: {want['model_a']['equation_label']}",
                        "#2f6f9f",
                        want["model_a"]["residual_points"],
                    )
                )
            if want["model_b"]["residual_points"]:
                panel_series.append(
                    (
                        f"Model B: {want['model_b']['equation_label']}",
                        "#b23a48",
                        want["model_b"]["residual_points"],
                    )
                )
            series.append(panel_series)
        assert len(plot.data) == sum(2 * len(panel_series) for panel_series in series)
        offset = 0
        for panel_series in series:
            for name, color, want_points in panel_series:
                trace = plot.data[offset]
                assert trace["name"] == name
                assert trace["mode"] == "markers"
                assert trace["marker"]["color"] == color
                assert len(trace["x"]) == len(want_points)
                for index, want_point in enumerate(want_points):
                    _assert_close(trace["x"][index], want_point["x"], label="res.x")
                    _assert_close(
                        trace["y"][index],
                        want_point["standardized_residual"],
                        label="res.y",
                        atol=1e-3,
                    )
                offset += 1
            for name, color, want_points in panel_series:
                trace = plot.data[offset]
                assert trace["name"] == name
                assert trace["mode"] == "markers"
                assert trace["marker"]["color"] == color
                for index, want_point in enumerate(want_points):
                    _assert_close(trace["x"][index], want_point["fitted"], label="res.fitted")
                    _assert_close(
                        trace["y"][index],
                        want_point["standardized_residual"],
                        label="res.y",
                        atol=1e-3,
                    )
                offset += 1
        rows = len(y_results)
        left_bottom = (rows - 1) * 2 + 1
        right_bottom = left_bottom + 1
        left_key = "xaxis" if left_bottom == 1 else f"xaxis{left_bottom}"
        right_key = "xaxis" if right_bottom == 1 else f"xaxis{right_bottom}"
        assert plot.layout[left_key]["title"]["text"] == "X"
        assert plot.layout[right_key]["title"]["text"] == "Fitted value"
        for panel_index in range(rows):
            left_y = panel_index * 2 + 1
            right_y = left_y + 1
            left_y_key = "yaxis" if left_y == 1 else f"yaxis{left_y}"
            right_y_key = "yaxis" if right_y == 1 else f"yaxis{right_y}"
            assert plot.layout[left_y_key]["title"]["text"] == "Standardized residual"
            assert "title" not in plot.layout[right_y_key]
        assert len(plot.layout["annotations"]) == 2 * rows
        assert plot.layout["showlegend"] is True
        assert plot.layout["template"] == {}
        json.dumps(plot.model_dump(), allow_nan=False)


def _assert_trace_points(trace, want_points, label: str) -> None:
    assert len(trace["x"]) == len(want_points), label
    for index, want_point in enumerate(want_points):
        _assert_close(
            trace["x"][index], want_point["x"], label=f"{label}.x[{index}]"
        )
        _assert_close(
            trace["y"][index], want_point["y"], label=f"{label}.y[{index}]"
        )
