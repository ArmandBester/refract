import csv
import json
import math
from pathlib import Path

from app.graphs.nonlinear_fit_plots import build_global_comparison_plot
from app.graphs.residual_plots import build_global_comparison_residual_plot
from app.stats.nonlinear_model_comparison_global import (
    compute_global_nonlinear_model_comparison,
)
from app.stats.nonlinear_model_comparison_global_models import (
    GlobalNonlinearModelComparisonParams,
    GlobalNonlinearModelComparisonResult,
)
from app.stats.nonlinear_regression_models import (
    NonlinearRegressionColumn,
    NonlinearRegressionInput,
)
from tests.golden.residual_plot_checks import (
    assert_order_trace,
    assert_qq_trace,
    assert_residual_plot_layout,
)

GOLDEN_DIR = Path(__file__).resolve().parents[1] / "golden" / "global_nonlinear_model_comparison"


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


def _assert_parameters(got_parameters, want_parameters) -> None:
    assert len(got_parameters) == len(want_parameters)
    for got_param, want_param in zip(got_parameters, want_parameters, strict=True):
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


def _assert_points(got_points, want_points, label: str) -> None:
    assert len(got_points) == len(want_points), label
    for index, (got_point, want_point) in enumerate(zip(got_points, want_points, strict=True)):
        _assert_close(got_point.x, want_point["x"], label=f"{label}.x[{index}]")
        _assert_close(got_point.y, want_point["y"], label=f"{label}.y[{index}]")


def _assert_trace_points(trace, want_points, label: str) -> None:
    assert len(trace["x"]) == len(want_points), label
    for index, want_point in enumerate(want_points):
        _assert_close(trace["x"][index], want_point["x"], label=f"{label}.x[{index}]")
        _assert_close(trace["y"][index], want_point["y"], label=f"{label}.y[{index}]")


def _assert_model(got, want) -> None:
    assert got.available is want["available"]
    assert got.equation == want["equation"]
    assert got.equation_label == want["equation_label"]
    assert got.formula == want["formula"]
    assert got.n == want["n"]
    assert got.y_count == want["y_count"]
    assert got.parameter_count == want["parameter_count"]
    assert got.fitted_parameter_count == want["fitted_parameter_count"]
    assert got.residual_degrees_of_freedom == want["residual_degrees_of_freedom"]
    assert got.initial_values == want["initial_values"]
    _assert_parameters(got.parameters, want["parameters"])
    _assert_close(got.rss, want["rss"], label="rss", atol=1e-8)
    _assert_close(got.r_squared, want["r_squared"], label="r_squared")
    _assert_close(got.adjusted_r_squared, want["adjusted_r_squared"], label="adjusted_r")
    _assert_close(
        got.residual_standard_error,
        want["residual_standard_error"],
        label="residual_standard_error",
    )
    _assert_close(got.aic, want["aic"], label="aic", atol=1e-5, rtol=1e-5)
    _assert_close(got.aicc, want["aicc"], label="aicc", atol=1e-5, rtol=1e-5)
    if want["aicc"] is None:
        assert got.note is not None
    assert len(got.y_results) == len(want["y_results"])
    for got_y, want_y in zip(got.y_results, want["y_results"], strict=True):
        assert got_y.column_index == want_y["column_index"]
        assert got_y.title == want_y["title"]
        assert got_y.n_pairs == want_y["n_pairs"]
        assert got_y.missing_pairs == want_y["missing_pairs"]
        assert got_y.non_numeric_pairs == want_y["non_numeric_pairs"]
        assert got_y.weighted_out_pairs == want_y["weighted_out_pairs"]
        assert got_y.x_title == want_y["x_title"]
        assert got_y.initial_values == want_y["initial_values"]
        _assert_parameters(got_y.parameters, want_y["parameters"])
        _assert_points(got_y.curve, want_y["curve"], "curve")
        assert len(got_y.residual_points) == len(want_y["residual_points"])
        for index, (got_point, want_point) in enumerate(
            zip(got_y.residual_points, want_y["residual_points"], strict=True)
        ):
            _assert_close(got_point.x, want_point["x"], label=f"res.x[{index}]")
            _assert_close(
                got_point.fitted,
                want_point["fitted"],
                label=f"res.fitted[{index}]",
                atol=1e-5,
            )
            _assert_close(
                got_point.residual,
                want_point["residual"],
                label=f"res.residual[{index}]",
                atol=1e-5,
            )
            _assert_close(
                got_point.standardized_residual,
                want_point["standardized_residual"],
                label=f"res.standardized[{index}]",
                atol=1e-3,
            )
        _assert_close(got_y.r_squared, want_y["r_squared"], label="y_r_squared")
        want_diag = want_y["diagnostics"]
        got_diag = got_y.diagnostics
        _assert_close(
            got_diag.shapiro_wilk_statistic,
            want_diag["shapiro_wilk_statistic"],
            label=f"{got_y.title}.diagnostics.shapiro_stat",
        )
        _assert_close(
            got_diag.shapiro_wilk_p_value,
            want_diag["shapiro_wilk_p_value"],
            label=f"{got_y.title}.diagnostics.shapiro_p",
        )
        assert got_diag.runs == want_diag["runs"], f"{got_y.title}: diagnostics runs"
        _assert_close(
            got_diag.expected_runs,
            want_diag["expected_runs"],
            label=f"{got_y.title}.diagnostics.expected_runs",
        )
        for field in ("runs_z", "runs_p_value"):
            _assert_close(
                getattr(got_diag, field),
                want_diag[field],
                label=f"{got_y.title}.diagnostics.{field}",
                rtol=1e-3,
                atol=2e-4,
            )
        assert len(got_diag.residuals) == len(want_diag["residuals"])
        for value, want_value in zip(got_diag.residuals, want_diag["residuals"], strict=True):
            _assert_close(
                value,
                want_value,
                label=f"{got_y.title}.diagnostics.residual",
                atol=1e-5,
            )


def test_global_nonlinear_model_comparison_golden_against_r_nls() -> None:
    expected = json.loads((GOLDEN_DIR / "expected.json").read_text(encoding="utf-8"))
    assert len(expected["cases"]) == 10
    inputs: dict[str, NonlinearRegressionInput] = {}
    for case in expected["cases"]:
        params = GlobalNonlinearModelComparisonParams(**case["params"])
        assert params.model_dump(mode="json") == case["params"]
        if case["input"] not in inputs:
            inputs[case["input"]] = _load_input(case["input"])
        result: GlobalNonlinearModelComparisonResult = compute_global_nonlinear_model_comparison(
            inputs[case["input"]], params
        )
        assert result.params == params
        assert result.x_column_index == case["x_column_index"]
        assert result.x_column_title == case["x_column_title"]
        assert len(result.observations) == len(case["observations"])
        for got_obs, want_obs in zip(result.observations, case["observations"], strict=True):
            assert got_obs.column_index == want_obs["column_index"]
            assert got_obs.title == want_obs["title"]
            _assert_points(got_obs.points, want_obs["points"], "observations")
        _assert_model(result.model_a, case["model_a"])
        _assert_model(result.model_b, case["model_b"])

        want_compare = case["aicc_comparison"]
        assert result.aicc_comparison.available is want_compare["available"]
        for field in (
            "delta_aicc_a",
            "delta_aicc_b",
            "akaike_weight_a",
            "akaike_weight_b",
        ):
            _assert_close(
                getattr(result.aicc_comparison, field),
                want_compare[field],
                label=field,
                atol=1e-5,
                rtol=1e-5,
            )
        assert result.aicc_comparison.preferred == want_compare["preferred"]
        if not want_compare["available"]:
            assert result.aicc_comparison.note is not None

        want_f = case["extra_sum_of_squares_f"]
        assert result.extra_sum_of_squares_f.available is want_f["available"]
        _assert_close(
            result.extra_sum_of_squares_f.f,
            want_f["f"],
            label="f",
            atol=1e-5,
            rtol=1e-4,
        )
        assert result.extra_sum_of_squares_f.df_numerator == want_f["df_numerator"]
        assert result.extra_sum_of_squares_f.df_denominator == want_f["df_denominator"]
        _assert_close(
            result.extra_sum_of_squares_f.p_value,
            want_f["p_value"],
            label="p_value",
            atol=2e-4,
            rtol=1e-3,
        )
        if not want_f["available"]:
            assert result.extra_sum_of_squares_f.note is not None
        json.dumps(result.model_dump(), allow_nan=False)


def test_global_nonlinear_model_comparison_residual_plot_golden_against_r_nls() -> None:
    expected = json.loads((GOLDEN_DIR / "expected.json").read_text(encoding="utf-8"))
    inputs: dict[str, NonlinearRegressionInput] = {}
    for case in expected["cases"]:
        if case["input"] not in inputs:
            inputs[case["input"]] = _load_input(case["input"])
        result = compute_global_nonlinear_model_comparison(
            inputs[case["input"]], GlobalNonlinearModelComparisonParams(**case["params"])
        )
        plot = build_global_comparison_residual_plot(result)
        assert plot is not None
        assert plot.layout["title"]["text"] == ("Global nonlinear model comparison residuals")
        model_a = case["model_a"]
        model_b = case["model_b"]
        y_results_a = model_a["y_results"]
        y_results_b = model_b["y_results"]
        series = []
        for want_a, want_b in zip(y_results_a, y_results_b, strict=True):
            panel_series = []
            if want_a["residual_points"]:
                panel_series.append(
                    (
                        f"Model A: {model_a['equation_label']}",
                        "#2f6f9f",
                        want_a,
                    )
                )
            if want_b["residual_points"]:
                panel_series.append(
                    (
                        f"Model B: {model_b['equation_label']}",
                        "#b23a48",
                        want_b,
                    )
                )
            series.append(panel_series)
        assert len(plot.data) == sum(4 * len(panel_series) for panel_series in series)
        offset = 0
        for panel_series in series:
            for name, color, want_model in panel_series:
                trace = plot.data[offset]
                assert trace["name"] == name
                assert trace["mode"] == "markers"
                assert trace["marker"]["color"] == color
                for index, want_point in enumerate(want_model["residual_points"]):
                    _assert_close(trace["x"][index], want_point["x"], label="res.x")
                    _assert_close(
                        trace["y"][index],
                        want_point["standardized_residual"],
                        label="res.y",
                        atol=1e-3,
                    )
                offset += 1
            for name, color, want_model in panel_series:
                trace = plot.data[offset]
                assert trace["name"] == name
                assert trace["mode"] == "markers"
                assert trace["marker"]["color"] == color
                for index, want_point in enumerate(want_model["residual_points"]):
                    _assert_close(trace["x"][index], want_point["fitted"], label="res.fitted")
                    _assert_close(
                        trace["y"][index],
                        want_point["standardized_residual"],
                        label="res.y",
                        atol=1e-3,
                    )
                offset += 1
            for name, color, want_model in panel_series:
                trace = plot.data[offset]
                assert trace["name"] == name
                assert trace["marker"]["color"] == color
                assert_order_trace(trace, want_model["residual_order"])
                offset += 1
            for name, color, want_model in panel_series:
                trace = plot.data[offset]
                assert trace["name"] == name
                assert trace["marker"]["color"] == color
                assert_qq_trace(trace, want_model["normal_qq"])
                offset += 1
        assert_residual_plot_layout(plot, "X", len(y_results_a))


def test_global_nonlinear_model_comparison_plot_golden_against_r_nls() -> None:
    expected = json.loads((GOLDEN_DIR / "expected.json").read_text(encoding="utf-8"))
    inputs: dict[str, NonlinearRegressionInput] = {}
    for case in expected["cases"]:
        if case["input"] not in inputs:
            inputs[case["input"]] = _load_input(case["input"])
        result = compute_global_nonlinear_model_comparison(
            inputs[case["input"]], GlobalNonlinearModelComparisonParams(**case["params"])
        )
        plot = build_global_comparison_plot(result)
        assert plot is not None
        assert plot.layout["title"]["text"] == "Global nonlinear model comparison"
        model_a = case["model_a"]
        model_b = case["model_b"]
        y_results_a = model_a["y_results"]
        y_results_b = model_b["y_results"]
        observations_by_column = {
            item["column_index"]: item["points"] for item in case["observations"]
        }
        assert len(plot.data) == 3 * len(y_results_a)
        for panel_index, want_a in enumerate(y_results_a):
            want_b = y_results_b[panel_index]
            offset = panel_index * 3
            observations = plot.data[offset]
            curve_a = plot.data[offset + 1]
            curve_b = plot.data[offset + 2]
            assert observations["name"] == "Observed points"
            assert observations["mode"] == "markers"
            _assert_trace_points(
                observations,
                observations_by_column[want_a["column_index"]],
                "obs",
            )
            assert curve_a["name"] == (f"Model A: {model_a['equation_label']}")
            assert curve_a["mode"] == "lines"
            assert curve_a["line"]["color"] == "#2f6f9f"
            _assert_trace_points(curve_a, want_a["curve"], "curve_a")
            assert curve_b["name"] == (f"Model B: {model_b['equation_label']}")
            assert curve_b["mode"] == "lines"
            assert curve_b["line"]["color"] == "#b23a48"
            _assert_trace_points(curve_b, want_b["curve"], "curve_b")
        assert plot.layout["yaxis"]["title"]["text"] == y_results_a[0]["title"]
        assert plot.layout["yaxis2"]["title"]["text"] == y_results_a[1]["title"]
        assert plot.layout["xaxis2"]["title"]["text"] == "X"
        assert plot.layout["showlegend"] is True
        assert plot.layout["template"] == {}
        json.dumps(plot.model_dump(), allow_nan=False)
