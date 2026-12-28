import csv
import json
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
from tests.golden.nonlinear_golden_checks import (
    assert_band,
    assert_close,
    assert_curve,
    assert_diagnostics,
    assert_graph_band,
    assert_interpolations,
    assert_parameters,
    assert_residual_plot,
    assert_residual_points,
    assert_rout,
    load_rows,
)

GOLDEN_DIR = Path(__file__).resolve().parents[1] / "golden" / "nonlinear_regression"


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
            rows=load_rows(GOLDEN_DIR, case["input"]),
        )
        result = compute_nonlinear_regression(data, params)
        assert result.params == params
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
                    assert_close(
                        getattr(got_param, field),
                        want_param[field],
                        label=f"{got_param.name}.{field}",
                        atol=1e-5,
                    )
                for field in ("ci_lower", "ci_upper"):
                    assert_close(
                        getattr(got_param, field),
                        want_param[field],
                        label=f"{got_param.name}.{field}",
                        atol=ci_atol,
                        rtol=ci_rtol,
                    )
                for field in ("t", "p_value"):
                    assert_close(
                        getattr(got_param, field),
                        want_param[field],
                        label=f"{got_param.name}.{field}",
                        atol=2e-4,
                        rtol=1e-3,
                    )
            assert_close(fit.r_squared, want_fit["r_squared"], label="r_squared")
            assert_close(
                fit.adjusted_r_squared,
                want_fit["adjusted_r_squared"],
                label="adjusted_r_squared",
            )
            assert_close(
                fit.residual_standard_error,
                want_fit["residual_standard_error"],
                label="residual_standard_error",
            )
            assert len(fit.curve) == len(want_fit["curve"])
            for actual_point, want_point in zip(fit.curve, want_fit["curve"], strict=True):
                assert_close(actual_point.x, want_point["x"], label="curve.x")
                assert_close(actual_point.y, want_point["y"], label="curve.y")
            assert_band(
                fit.confidence_band,
                want_fit["confidence_band"],
                label="band",
                x_rtol=1e-4,
                x_atol=1e-6,
            )
            assert_band(
                fit.prediction_band,
                want_fit["prediction_band"],
                label="band",
                x_rtol=1e-4,
                x_atol=1e-6,
            )
            assert_rout(fit.rout, want_fit["rout"])
            assert_residual_points(
                fit.residual_points,
                want_fit["residual_points"],
                label="residual",
                x_rtol=1e-4,
                x_atol=1e-6,
                fitted_rtol=1e-4,
                fitted_atol=1e-5,
                residual_rtol=1e-4,
                residual_atol=1e-5,
                standardized_rtol=1e-4,
                standardized_atol=1e-3,
            )
            assert_interpolations(fit.interpolations, want_fit["interpolations"])
            assert_diagnostics(
                got.diagnostics,
                want["diagnostics"],
                label="diagnostics",
                shapiro_atol=1e-6,
                expected_runs_rtol=1e-4,
                expected_runs_atol=1e-6,
                runs_rtol=1e-4,
                runs_atol=1e-6,
            )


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
        assert result.params == params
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
        assert_parameters(fit.parameters, want_fit["parameters"], profile=profile)
        assert_close(fit.r_squared, want_fit["r_squared"], label="global_r_squared")
        assert_close(
            fit.adjusted_r_squared,
            want_fit["adjusted_r_squared"],
            label="global_adjusted_r_squared",
        )
        assert_close(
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
            assert_parameters(got.parameters, want["parameters"], profile=profile)
            assert_close(got.r_squared, want["r_squared"], label="y_r_squared")
            assert_curve(got.curve, want["curve"])
            assert_band(
                got.confidence_band,
                want["confidence_band"],
                label="band",
                x_rtol=1e-4,
                x_atol=1e-6,
            )
            assert_band(
                got.prediction_band,
                want["prediction_band"],
                label="band",
                x_rtol=1e-4,
                x_atol=1e-6,
            )
            assert_residual_points(
                got.residual_points,
                want["residual_points"],
                label="residual",
                x_rtol=1e-4,
                x_atol=1e-6,
                fitted_rtol=1e-4,
                fitted_atol=1e-5,
                residual_rtol=1e-4,
                residual_atol=1e-5,
                standardized_rtol=1e-4,
                standardized_atol=1e-3,
            )
            assert_interpolations(got.interpolations, want["interpolations"])
            assert_diagnostics(
                got.diagnostics,
                want["diagnostics"],
                label="diagnostics",
                shapiro_atol=1e-6,
                expected_runs_rtol=1e-4,
                expected_runs_atol=1e-6,
                runs_rtol=1e-4,
                runs_atol=1e-6,
            )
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
                assert_close(observations["x"][index], point["x"], label="plot.obs.x")
                assert_close(observations["y"][index], point["y"], label="plot.obs.y")
            offset += 1
            for key, label in (
                ("prediction_band", "prediction"),
                ("confidence_band", "confidence"),
            ):
                if not want[key]:
                    continue
                assert_graph_band(
                    plot.data[offset],
                    plot.data[offset + 1],
                    want[key],
                    label="plot.band",
                    name=f"{level:g}% {label} band",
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
            rows=load_rows(GOLDEN_DIR, case["input"]),
        )
        result = compute_nonlinear_regression(data, params)
        plot = build_fit_residual_plot(result)
        assert plot is not None
        assert plot.layout["title"]["text"] == (
            f"Residuals: {case['y_results'][0]['fit']['equation_label']}"
        )
        assert_residual_plot(
            plot,
            case["x_column_title"],
            [want["fit"] for want in case["y_results"]],
            x_rtol=1e-4,
            x_atol=1e-6,
            y_rtol=1e-4,
            y_atol=1e-3,
            fitted_rtol=1e-4,
            fitted_atol=1e-6,
        )
    for case in expected["global_cases"]:
        params = NonlinearRegressionParams(**case["params"])
        result = compute_nonlinear_regression(_load_global_input(), params)
        plot = build_fit_residual_plot(result)
        assert plot is not None
        assert plot.layout["title"]["text"] == (
            f"Residuals: {case['global_fit']['equation_label']}"
        )
        assert_residual_plot(
            plot,
            case["x_column_title"],
            case["global_y_results"],
            x_rtol=1e-4,
            x_atol=1e-6,
            y_rtol=1e-4,
            y_atol=1e-3,
            fitted_rtol=1e-4,
            fitted_atol=1e-6,
        )


def _assert_curve_points(trace, want_curve) -> None:
    assert len(trace["x"]) == len(want_curve)
    for index, want_point in enumerate(want_curve):
        assert_close(trace["x"][index], want_point["x"], label="plot.curve.x")
        assert_close(trace["y"][index], want_point["y"], label="plot.curve.y")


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
                assert_graph_band(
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
            assert_graph_band(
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
                assert_close(got_x, want_point["x"], label="curve.x")
                assert_close(got_y, want_point["y"], label="curve.y")
            expected_points = [
                (float(row[0]), float(row[y_index]))
                for row in rows
                if row[0] is not None and row[y_index] is not None
            ]
            assert len(point_trace["x"]) == len(expected_points)
            for got_x, got_y, want_point in zip(
                point_trace["x"], point_trace["y"], expected_points, strict=True
            ):
                assert_close(got_x, want_point[0], label="point.x")
                assert_close(got_y, want_point[1], label="point.y")
            residual_trace = result.figure.data[top_traces + y_index - 1]
            assert residual_trace["name"] == f"{want_y['title']}: standardized residuals"
            assert residual_trace["marker"]["color"] == expected_style["color"]
            assert residual_trace["marker"]["symbol"] == expected_style["point_shape"]
            for got_x, got_res, want_point in zip(
                residual_trace["x"], residual_trace["y"], want_y["residual_points"], strict=True
            ):
                assert_close(got_x, want_point["x"], label="residual.x")
                assert_close(
                    got_res,
                    want_point["standardized_residual"],
                    label="residual.standardized",
                    atol=1e-3,
                )
            yaxis = result.figure.layout[f"yaxis{y_index + 1}"]
            assert yaxis["title"]["text"] == f"Standardized residual: {want_y['title']}"
        json.dumps(result.model_dump(), allow_nan=False)
