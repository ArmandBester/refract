import csv
import json
import math
from pathlib import Path

from app.graphs.models import (
    GraphColumnSpec,
    XyGraphInput,
    XyGraphParams,
)
from app.graphs.nonlinear_fit_plots import build_global_fit_plot
from app.graphs.residual_plots import build_fit_residual_plot
from app.graphs.xy import compute_xy_graph
from app.stats.nonlinear_regression import compute_nonlinear_regression
from app.stats.nonlinear_regression_models import (
    NonlinearRegressionColumn,
    NonlinearRegressionInput,
    NonlinearRegressionParams,
)
from tests.golden.residual_plot_checks import (
    assert_order_trace,
    assert_qq_trace,
    assert_residual_plot_layout,
)

GOLDEN_DIR = Path(__file__).resolve().parents[1] / "golden" / "nonlinear_regression"


def _load_input(filename: str) -> list[list[str | None]]:
    with (GOLDEN_DIR / filename).open(newline="", encoding="utf-8") as handle:
        rows = list(csv.reader(handle))
    return [[cell if cell != "" else None for cell in row] for row in rows[1:]]


def _assert_graph_band(
    lower_trace: dict,
    upper_trace: dict,
    want: list[dict],
    *,
    label: str,
    name: str,
) -> None:
    assert upper_trace["name"] == name
    assert upper_trace["fill"] == "tonexty"
    assert len(lower_trace["y"]) == len(want)
    for lower_value, upper_value, want_point in zip(
        lower_trace["y"], upper_trace["y"], want, strict=True
    ):
        _assert_close(
            lower_value, want_point["lower"], label=f"{label}.lower", atol=2e-4, rtol=2e-4
        )
        _assert_close(
            upper_value, want_point["upper"], label=f"{label}.upper", atol=2e-4, rtol=2e-4
        )


def _assert_rout(got, want) -> None:
    if want is None:
        assert got is None
        return
    assert got is not None
    _assert_close(got.q, want["q"], label="rout.q")
    assert got.df == want["df"]
    _assert_close(got.rsdr, want["rsdr"], label="rout.rsdr", atol=2e-4, rtol=1e-3)
    assert got.tested_count == want["tested_count"]
    assert got.outlier_count == want["outlier_count"]
    assert got.kept_n == want["kept_n"]
    assert len(got.robust_parameters) == len(want["robust_parameters"])
    for got_param, want_param in zip(got.robust_parameters, want["robust_parameters"], strict=True):
        assert got_param.name == want_param["name"]
        _assert_close(
            got_param.estimate,
            want_param["estimate"],
            label=f"rout.{got_param.name}",
            atol=2e-4,
            rtol=1e-3,
        )
    assert len(got.points) == len(want["points"])
    for got_point, want_point in zip(got.points, want["points"], strict=True):
        assert got_point.row_index == want_point["row_index"]
        _assert_close(got_point.x, want_point["x"], label="rout.x")
        _assert_close(got_point.y, want_point["y"], label="rout.y")
        _assert_close(
            got_point.robust_residual,
            want_point["robust_residual"],
            label="rout.robust_residual",
            atol=2e-4,
            rtol=1e-3,
        )
        assert got_point.tested is want_point["tested"]
        assert got_point.is_outlier is want_point["is_outlier"]
        for field in ("t_ratio", "p_value", "threshold"):
            _assert_close(
                getattr(got_point, field),
                want_point[field],
                label=f"rout.{field}",
                atol=5e-4,
                rtol=2e-3,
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


def test_nonlinear_regression_golden_against_r_nls() -> None:
    expected = json.loads((GOLDEN_DIR / "expected.json").read_text(encoding="utf-8"))
    assert len(expected["cases"]) == 40
    for case in expected["cases"]:
        params = NonlinearRegressionParams(**case["params"])
        assert params.weight_by == case["params"]["weight_by"]
        assert params.ci_method == case["params"]["ci_method"]
        assert params.robust_method == case["params"]["robust_method"]
        assert params.rout_q == case["params"]["rout_q"]
        profile = params.ci_method == "profile"
        ci_atol = 1e-4 if profile else 1e-5
        ci_rtol = 1e-3 if profile else 1e-4
        data = NonlinearRegressionInput(
            table_id=1,
            table_name="golden",
            kind="xy",
            columns=[
                NonlinearRegressionColumn(title="X", role="x"),
                NonlinearRegressionColumn(title="Y", role="y"),
            ],
            rows=_load_input(case["input"]),
        )
        result = compute_nonlinear_regression(data, params)
        assert result.x_column_index == case["x_column_index"]
        assert result.x_column_title == case["x_column_title"]
        assert len(result.y_results) == len(case["y_results"])
        for got, want in zip(result.y_results, case["y_results"], strict=True):
            assert got.column_index == want["column_index"]
            assert got.title == want["title"]
            assert got.n_pairs == want["n_pairs"]
            assert got.missing_pairs == want["missing_pairs"]
            assert got.non_numeric_pairs == want["non_numeric_pairs"]
            assert got.weighted_out_pairs == want["weighted_out_pairs"]
            assert got.x_title == want["x_title"]
            fit = got.fit
            want_fit = want["fit"]
            assert fit.available is want_fit["available"]
            assert fit.equation == want_fit["equation"]
            assert fit.equation_label == want_fit["equation_label"]
            assert fit.formula == want_fit["formula"]
            assert fit.n == want_fit["n"]
            assert fit.parameter_count == want_fit["parameter_count"]
            assert fit.fitted_parameter_count == want_fit["fitted_parameter_count"]
            assert fit.residual_degrees_of_freedom == want_fit["residual_degrees_of_freedom"]
            assert fit.initial_values == want_fit["initial_values"]
            assert len(fit.parameters) == len(want_fit["parameters"])
            for got_param, want_param in zip(fit.parameters, want_fit["parameters"], strict=True):
                assert got_param.name == want_param["name"]
                assert got_param.fixed is want_param["fixed"]
                for field in ("estimate", "standard_error"):
                    _assert_close(
                        getattr(got_param, field),
                        want_param[field],
                        label=f"{got_param.name}.{field}",
                        atol=1e-5,
                    )
                for field in ("ci_lower", "ci_upper"):
                    _assert_close(
                        getattr(got_param, field),
                        want_param[field],
                        label=f"{got_param.name}.{field}",
                        atol=ci_atol,
                        rtol=ci_rtol,
                    )
                for field in ("t", "p_value"):
                    _assert_close(
                        getattr(got_param, field),
                        want_param[field],
                        label=f"{got_param.name}.{field}",
                        atol=2e-4,
                        rtol=1e-3,
                    )
            _assert_close(fit.r_squared, want_fit["r_squared"], label="r_squared")
            _assert_close(
                fit.adjusted_r_squared,
                want_fit["adjusted_r_squared"],
                label="adjusted_r_squared",
            )
            _assert_close(
                fit.residual_standard_error,
                want_fit["residual_standard_error"],
                label="residual_standard_error",
            )
            assert len(fit.curve) == len(want_fit["curve"])
            for actual_point, want_point in zip(fit.curve, want_fit["curve"], strict=True):
                _assert_close(actual_point.x, want_point["x"], label="curve.x")
                _assert_close(actual_point.y, want_point["y"], label="curve.y")
            _assert_band(fit.confidence_band, want_fit["confidence_band"])
            _assert_band(fit.prediction_band, want_fit["prediction_band"])
            _assert_rout(fit.rout, want_fit["rout"])
            _assert_residual_points(fit.residual_points, want_fit["residual_points"])
            _assert_interpolations(fit.interpolations, want_fit["interpolations"])
            diag = got.diagnostics
            want_diag = want["diagnostics"]
            _assert_close(
                diag.shapiro_wilk_statistic,
                want_diag["shapiro_wilk_statistic"],
                label="shapiro_stat",
            )
            _assert_close(
                diag.shapiro_wilk_p_value,
                want_diag["shapiro_wilk_p_value"],
                label="shapiro_p",
            )
            assert diag.runs == want_diag["runs"]
            _assert_close(
                diag.expected_runs,
                want_diag["expected_runs"],
                label="expected_runs",
            )
            _assert_close(diag.runs_z, want_diag["runs_z"], label="runs_z")
            _assert_close(diag.runs_p_value, want_diag["runs_p_value"], label="runs_p")
            assert len(diag.residuals) == len(want_diag["residuals"])
            for actual, expected_value in zip(diag.residuals, want_diag["residuals"], strict=True):
                _assert_close(actual, expected_value, label="diagnostic_residual", atol=1e-5)


def _load_global_input() -> NonlinearRegressionInput:
    with (GOLDEN_DIR / "input_global.csv").open(newline="", encoding="utf-8") as handle:
        reader = csv.reader(handle)
        header = next(reader)
        rows = [[cell if cell != "" else None for cell in row] for row in reader]
    return NonlinearRegressionInput(
        table_id=1,
        table_name="golden global",
        kind="xy",
        columns=[
            NonlinearRegressionColumn(title=title, role="x" if title == "X" else "y")
            for title in header
        ],
        rows=rows,
    )


def _assert_parameters(got_parameters, want_parameters, *, profile: bool = False) -> None:
    assert len(got_parameters) == len(want_parameters)
    ci_atol = 1e-4 if profile else 1e-5
    ci_rtol = 1e-3 if profile else 1e-4
    for got_param, want_param in zip(got_parameters, want_parameters, strict=True):
        assert got_param.name == want_param["name"]
        assert got_param.fixed is want_param["fixed"]
        for field in ("estimate", "standard_error"):
            _assert_close(
                getattr(got_param, field),
                want_param[field],
                label=f"{got_param.name}.{field}",
                atol=1e-5,
            )
        for field in ("ci_lower", "ci_upper"):
            _assert_close(
                getattr(got_param, field),
                want_param[field],
                label=f"{got_param.name}.{field}",
                atol=ci_atol,
                rtol=ci_rtol,
            )
        for field in ("t", "p_value"):
            _assert_close(
                getattr(got_param, field),
                want_param[field],
                label=f"{got_param.name}.{field}",
                atol=2e-4,
                rtol=1e-3,
            )


def _assert_curve(got_curve, want_curve) -> None:
    assert len(got_curve) == len(want_curve)
    for got_point, want_point in zip(got_curve, want_curve, strict=True):
        _assert_close(got_point.x, want_point["x"], label="curve.x")
        _assert_close(got_point.y, want_point["y"], label="curve.y")


def _assert_band(got_band, want_band) -> None:
    assert len(got_band) == len(want_band)
    for got_point, want_point in zip(got_band, want_band, strict=True):
        _assert_close(got_point.x, want_point["x"], label="band.x")
        _assert_close(
            got_point.lower, want_point["lower"], label="band.lower", atol=2e-4, rtol=2e-4
        )
        _assert_close(
            got_point.upper, want_point["upper"], label="band.upper", atol=2e-4, rtol=2e-4
        )


def _assert_residual_points(got_points, want_points) -> None:
    assert len(got_points) == len(want_points)
    for got_point, want_point in zip(got_points, want_points, strict=True):
        _assert_close(got_point.x, want_point["x"], label="residual.x")
        _assert_close(got_point.fitted, want_point["fitted"], label="residual.fitted", atol=1e-5)
        _assert_close(got_point.residual, want_point["residual"], label="residual.value", atol=1e-5)
        _assert_close(
            got_point.standardized_residual,
            want_point["standardized_residual"],
            label="residual.standardized",
            atol=1e-3,
        )


def _assert_interpolations(got_points, want_points) -> None:
    assert len(got_points) == len(want_points)
    for got_point, want_point in zip(got_points, want_points, strict=True):
        _assert_close(got_point.target_y, want_point["target_y"], label="interpolation.target_y")
        _assert_close(
            got_point.x,
            want_point["x"],
            label="interpolation.x",
            atol=1e-6,
            rtol=1e-5,
        )
        _assert_close(
            got_point.ci_lower,
            want_point["ci_lower"],
            label="interpolation.ci_lower",
            atol=2e-4,
            rtol=2e-4,
        )
        _assert_close(
            got_point.ci_upper,
            want_point["ci_upper"],
            label="interpolation.ci_upper",
            atol=2e-4,
            rtol=2e-4,
        )


def _assert_diagnostics(diag, want_diag) -> None:
    _assert_close(
        diag.shapiro_wilk_statistic,
        want_diag["shapiro_wilk_statistic"],
        label="shapiro_stat",
    )
    _assert_close(
        diag.shapiro_wilk_p_value,
        want_diag["shapiro_wilk_p_value"],
        label="shapiro_p",
    )
    assert diag.runs == want_diag["runs"]
    _assert_close(diag.expected_runs, want_diag["expected_runs"], label="expected_runs")
    _assert_close(diag.runs_z, want_diag["runs_z"], label="runs_z")
    _assert_close(diag.runs_p_value, want_diag["runs_p_value"], label="runs_p")
    assert len(diag.residuals) == len(want_diag["residuals"])
    for actual, expected_value in zip(diag.residuals, want_diag["residuals"], strict=True):
        _assert_close(actual, expected_value, label="diagnostic_residual", atol=1e-5)


def test_rank_deficient_fit_reports_poorly_determined_against_r_failure() -> None:
    expected = json.loads((GOLDEN_DIR / "expected.json").read_text(encoding="utf-8"))
    cases = expected["rank_deficient_cases"]
    assert len(cases) == 1
    for case in cases:
        assert "singular gradient" in case["r_error"]
        data = NonlinearRegressionInput(
            table_id=1,
            table_name="golden rank deficient",
            kind="xy",
            columns=[
                NonlinearRegressionColumn(title="X", role="x"),
                NonlinearRegressionColumn(title="Y", role="y"),
            ],
            rows=_load_input(case["input"]),
        )
        result = compute_nonlinear_regression(data, NonlinearRegressionParams(**case["params"]))
        fit = result.y_results[0].fit
        assert fit.available is True
        assert fit.note is not None and "poorly determined" in fit.note
        for parameter in fit.parameters:
            if parameter.fixed:
                continue
            assert parameter.standard_error is None
            assert parameter.t is None
            assert parameter.p_value is None
            assert parameter.ci_lower is None
            assert parameter.ci_upper is None
        assert fit.confidence_band == []
        assert fit.prediction_band == []


def test_nonlinear_regression_global_golden_against_r_nls() -> None:
    expected = json.loads((GOLDEN_DIR / "expected.json").read_text(encoding="utf-8"))
    assert len(expected["global_cases"]) == 7
    data = _load_global_input()
    for case in expected["global_cases"]:
        params = NonlinearRegressionParams(**case["params"])
        assert params.weight_by == case["params"]["weight_by"]
        assert params.ci_method == case["params"]["ci_method"]
        assert params.robust_method == case["params"]["robust_method"]
        assert params.rout_q == case["params"]["rout_q"]
        profile = params.ci_method == "profile"
        result = compute_nonlinear_regression(data, params)
        assert result.x_column_index == case["x_column_index"]
        assert result.x_column_title == case["x_column_title"]
        assert result.y_results == []
        fit = result.global_fit
        want_fit = case["global_fit"]
        assert fit is not None
        assert fit.available is want_fit["available"]
        assert fit.equation == want_fit["equation"]
        assert fit.equation_label == want_fit["equation_label"]
        assert fit.formula == want_fit["formula"]
        assert fit.n == want_fit["n"]
        assert fit.y_count == want_fit["y_count"]
        assert fit.parameter_count == want_fit["parameter_count"]
        assert fit.fitted_parameter_count == want_fit["fitted_parameter_count"]
        assert fit.residual_degrees_of_freedom == want_fit["residual_degrees_of_freedom"]
        assert fit.initial_values == want_fit["initial_values"]
        _assert_parameters(fit.parameters, want_fit["parameters"], profile=profile)
        _assert_close(fit.r_squared, want_fit["r_squared"], label="global_r_squared")
        _assert_close(
            fit.adjusted_r_squared,
            want_fit["adjusted_r_squared"],
            label="global_adjusted_r_squared",
        )
        _assert_close(
            fit.residual_standard_error,
            want_fit["residual_standard_error"],
            label="global_residual_standard_error",
        )
        assert len(result.global_y_results) == len(case["global_y_results"])
        for got, want in zip(result.global_y_results, case["global_y_results"], strict=True):
            assert got.column_index == want["column_index"]
            assert got.title == want["title"]
            assert got.n_pairs == want["n_pairs"]
            assert got.missing_pairs == want["missing_pairs"]
            assert got.non_numeric_pairs == want["non_numeric_pairs"]
            assert got.weighted_out_pairs == want["weighted_out_pairs"]
            assert got.x_title == want["x_title"]
            assert got.initial_values == want["initial_values"]
            _assert_parameters(got.parameters, want["parameters"], profile=profile)
            _assert_close(got.r_squared, want["r_squared"], label="y_r_squared")
            _assert_curve(got.curve, want["curve"])
            _assert_band(got.confidence_band, want["confidence_band"])
            _assert_band(got.prediction_band, want["prediction_band"])
            _assert_residual_points(got.residual_points, want["residual_points"])
            _assert_interpolations(got.interpolations, want["interpolations"])
            _assert_diagnostics(got.diagnostics, want["diagnostics"])
        plot = build_global_fit_plot(result)
        assert plot is not None
        assert plot.layout["title"]["text"] == (
            f"Global nonlinear fit: {want_fit['equation_label']}"
        )
        expected_traces = 0
        for want in case["global_y_results"]:
            expected_traces += 4 if want["confidence_band"] else 2
            expected_traces += 2 if want["prediction_band"] else 0
        assert len(plot.data) == expected_traces
        offset = 0
        level = case["params"]["confidence_level"] * 100
        for want in case["global_y_results"]:
            observations = plot.data[offset]
            assert observations["name"] == "Observed points"
            assert observations["mode"] == "markers"
            expected_observations = [
                {"x": point["x"], "y": point["fitted"] + point["residual"]}
                for point in want["residual_points"]
            ]
            assert len(observations["x"]) == len(expected_observations)
            for index, point in enumerate(expected_observations):
                _assert_close(observations["x"][index], point["x"], label="plot.obs.x")
                _assert_close(observations["y"][index], point["y"], label="plot.obs.y")
            offset += 1
            for key, label in (
                ("prediction_band", "prediction"),
                ("confidence_band", "confidence"),
            ):
                if not want[key]:
                    continue
                band_lower = plot.data[offset]
                band_upper = plot.data[offset + 1]
                assert band_upper["fill"] == "tonexty"
                assert band_upper["name"] == f"{level:g}% {label} band"
                assert len(band_lower["y"]) == len(want[key])
                for index, band_point in enumerate(want[key]):
                    _assert_close(
                        band_lower["y"][index],
                        band_point["lower"],
                        label="plot.band.lower",
                        atol=2e-4,
                        rtol=2e-4,
                    )
                    _assert_close(
                        band_upper["y"][index],
                        band_point["upper"],
                        label="plot.band.upper",
                        atol=2e-4,
                        rtol=2e-4,
                    )
                offset += 2
            curve_trace = plot.data[offset]
            assert curve_trace["name"] == (f"Fitted curve: {want_fit['equation_label']}")
            assert curve_trace["mode"] == "lines"
            _assert_curve_points(curve_trace, want["curve"])
            offset += 1
        assert plot.layout["yaxis"]["title"]["text"] == (case["global_y_results"][0]["title"])
        rows = len(case["global_y_results"])
        assert plot.layout[f"xaxis{rows}"]["title"]["text"] == "X"
        json.dumps(plot.model_dump(), allow_nan=False)


def _assert_residual_plot(plot, x_title: str, panels) -> None:
    assert plot.layout["showlegend"] is True
    assert plot.layout["template"] == {}
    assert len(plot.data) == 4 * len(panels)
    assert len(plot.layout["annotations"]) == 4 * len(panels)
    for panel_index, want in enumerate(panels):
        want_points = want["residual_points"]
        by_x, by_fitted, by_order, by_qq = plot.data[panel_index * 4 : panel_index * 4 + 4]
        for trace in (by_x, by_fitted, by_order, by_qq):
            assert trace["name"] == "Residuals"
            assert trace["mode"] == "markers"
            assert trace["marker"]["color"] == "#2f6f9f"
        assert len(by_x["x"]) == len(want_points)
        for index, want_point in enumerate(want_points):
            _assert_close(by_x["x"][index], want_point["x"], label="res.x")
            _assert_close(
                by_x["y"][index],
                want_point["standardized_residual"],
                label="res.y",
                atol=1e-3,
            )
            _assert_close(by_fitted["x"][index], want_point["fitted"], label="res.fitted")
            _assert_close(
                by_fitted["y"][index],
                want_point["standardized_residual"],
                label="res.y",
                atol=1e-3,
            )
        assert_order_trace(by_order, want["residual_order"])
        assert_qq_trace(by_qq, want["normal_qq"])
    assert_residual_plot_layout(plot, x_title, len(panels))


def test_nonlinear_regression_residual_plot_golden_against_r_nls() -> None:
    expected = json.loads((GOLDEN_DIR / "expected.json").read_text(encoding="utf-8"))
    for case in expected["cases"]:
        params = NonlinearRegressionParams(**case["params"])
        data = NonlinearRegressionInput(
            table_id=1,
            table_name="golden",
            kind="xy",
            columns=[
                NonlinearRegressionColumn(title="X", role="x"),
                NonlinearRegressionColumn(title="Y", role="y"),
            ],
            rows=_load_input(case["input"]),
        )
        result = compute_nonlinear_regression(data, params)
        plot = build_fit_residual_plot(result)
        assert plot is not None
        assert plot.layout["title"]["text"] == (
            f"Residuals: {case['y_results'][0]['fit']['equation_label']}"
        )
        _assert_residual_plot(
            plot,
            case["x_column_title"],
            [want["fit"] for want in case["y_results"]],
        )
    for case in expected["global_cases"]:
        params = NonlinearRegressionParams(**case["params"])
        result = compute_nonlinear_regression(_load_global_input(), params)
        plot = build_fit_residual_plot(result)
        assert plot is not None
        assert plot.layout["title"]["text"] == (
            f"Residuals: {case['global_fit']['equation_label']}"
        )
        _assert_residual_plot(
            plot,
            case["x_column_title"],
            case["global_y_results"],
        )


def _assert_curve_points(trace, want_curve) -> None:
    assert len(trace["x"]) == len(want_curve)
    for index, want_point in enumerate(want_curve):
        _assert_close(trace["x"][index], want_point["x"], label="plot.curve.x")
        _assert_close(trace["y"][index], want_point["y"], label="plot.curve.y")


def test_xy_global_nonlinear_graph_golden_against_r_nls() -> None:
    expected = json.loads((GOLDEN_DIR / "expected.json").read_text(encoding="utf-8"))
    with (GOLDEN_DIR / "input_global.csv").open(newline="", encoding="utf-8") as handle:
        csv_rows = list(csv.reader(handle))
    header = csv_rows[0]
    rows = [[cell if cell != "" else None for cell in row] for row in csv_rows[1:]]
    graph_data = XyGraphInput(
        table_id=1,
        table_name="golden global",
        kind="xy",
        columns=[
            GraphColumnSpec(title=title, role="x" if title == "X" else "y") for title in header
        ],
        rows=rows,
    )
    series_styles = [
        {"color": "#b22222", "point_shape": "square"},
        {"color": "#228b22", "point_shape": "diamond"},
    ]
    for case in expected["global_cases"]:
        params = case["params"]
        result = compute_xy_graph(
            graph_data,
            XyGraphParams(
                graph_type="nonlinear",
                confidence_level=params["confidence_level"],
                equation=params["equation"],
                initial_values=params["initial_values"],
                fixed_values=params["fixed_values"],
                bounds=params["bounds"],
                shared_parameters=params["shared_parameters"],
                weight_by=params["weight_by"],
                style={"series_styles": series_styles},
            ),
        )
        assert result.params.shared_parameters == params["shared_parameters"]
        assert result.params.weight_by == params["weight_by"]
        assert len(result.series) == len(case["global_y_results"])
        y_count = len(case["global_y_results"])
        top_traces = sum(6 if want["prediction_band"] else 4 for want in case["global_y_results"])
        assert len(result.figure.data) == top_traces + y_count
        level = params["confidence_level"] * 100
        offset = 0
        for y_index, (got_series, want_y) in enumerate(
            zip(result.series, case["global_y_results"], strict=True), start=1
        ):
            assert got_series.column_index == want_y["column_index"]
            assert got_series.title == want_y["title"]
            assert got_series.n == want_y["n_pairs"]
            assert got_series.missing == want_y["missing_pairs"]
            assert got_series.non_numeric == want_y["non_numeric_pairs"]
            assert got_series.available is True
            if want_y["prediction_band"]:
                _assert_graph_band(
                    result.figure.data[offset],
                    result.figure.data[offset + 1],
                    want_y["prediction_band"],
                    label="prediction",
                    name=f"{level:g}% prediction band: {want_y['title']}",
                )
                offset += 2
            band_lower = result.figure.data[offset]
            band_upper = result.figure.data[offset + 1]
            curve_trace = result.figure.data[offset + 2]
            point_trace = result.figure.data[offset + 3]
            offset += 4
            _assert_graph_band(
                band_lower,
                band_upper,
                want_y["confidence_band"],
                label="band",
                name=f"{level:g}% confidence band: {want_y['title']}",
            )
            assert curve_trace["name"] == (
                f"Fitted {want_y['title']}: {case['global_fit']['equation_label']}"
            )
            assert point_trace["name"] == want_y["title"]
            expected_style = series_styles[(y_index - 1) % len(series_styles)]
            assert curve_trace["line"]["color"] == expected_style["color"]
            assert point_trace["marker"]["color"] == expected_style["color"]
            assert point_trace["marker"]["symbol"] == expected_style["point_shape"]
            assert curve_trace["mode"] == "lines"
            assert point_trace["mode"] == "markers"
            assert len(curve_trace["x"]) == len(want_y["curve"])
            for got_x, got_y, want_point in zip(
                curve_trace["x"], curve_trace["y"], want_y["curve"], strict=True
            ):
                _assert_close(got_x, want_point["x"], label="curve.x")
                _assert_close(got_y, want_point["y"], label="curve.y")
            expected_points = [
                (float(row[0]), float(row[y_index]))
                for row in rows
                if row[0] is not None and row[y_index] is not None
            ]
            assert len(point_trace["x"]) == len(expected_points)
            for got_x, got_y, want_point in zip(
                point_trace["x"], point_trace["y"], expected_points, strict=True
            ):
                _assert_close(got_x, want_point[0], label="point.x")
                _assert_close(got_y, want_point[1], label="point.y")
            residual_trace = result.figure.data[top_traces + y_index - 1]
            assert residual_trace["name"] == f"{want_y['title']}: standardized residuals"
            assert residual_trace["marker"]["color"] == expected_style["color"]
            assert residual_trace["marker"]["symbol"] == expected_style["point_shape"]
            for got_x, got_res, want_point in zip(
                residual_trace["x"], residual_trace["y"], want_y["residual_points"], strict=True
            ):
                _assert_close(got_x, want_point["x"], label="residual.x")
                _assert_close(
                    got_res,
                    want_point["standardized_residual"],
                    label="residual.standardized",
                    atol=1e-3,
                )
            yaxis = result.figure.layout[f"yaxis{y_index + 1}"]
            assert yaxis["title"]["text"] == f"Standardized residual: {want_y['title']}"
        json.dumps(result.model_dump(), allow_nan=False)
