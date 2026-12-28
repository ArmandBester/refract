from __future__ import annotations

import json
from pathlib import Path

from app.graphs.models import GraphColumnSpec, XyGraphInput, XyGraphParams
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
    assert_diagnostics,
    assert_graph_band,
    assert_residual_plot,
    assert_residual_points,
    load_rows,
)

GOLDEN_DIR = Path(__file__).resolve().parents[1] / "golden" / "nonlinear_custom"


def _assert_interpolations(got_points, want_points) -> None:
    assert len(got_points) == len(want_points)
    for got, want in zip(got_points, want_points, strict=True):
        assert_close(
            got.target_y, want["target_y"], label="interpolation.target_y", rtol=1e-9, atol=1e-10
        )
        assert_close(got.x, want["x"], label="interpolation.x", rtol=1e-5, atol=1e-6)
        for field in ("ci_lower", "ci_upper"):
            assert_close(
                getattr(got, field),
                want[field],
                label=f"interpolation.{field}",
                rtol=2e-4,
                atol=2e-4,
            )


def _assert_rout(got, want) -> None:
    assert got is not None
    assert_close(got.q, want["q"], label="rout.q", rtol=1e-9, atol=1e-10)
    assert got.df == want["df"]
    assert_close(got.rsdr, want["rsdr"], label="rout.rsdr", rtol=1e-3, atol=2e-4)
    assert got.tested_count == want["tested_count"]
    assert got.outlier_count == want["outlier_count"]
    assert got.kept_n == want["kept_n"]
    assert len(got.robust_parameters) == len(want["robust_parameters"])
    for got_param, want_param in zip(got.robust_parameters, want["robust_parameters"], strict=True):
        assert got_param.name == want_param["name"]
        assert_close(
            got_param.estimate,
            want_param["estimate"],
            label=f"rout.{got_param.name}",
            rtol=1e-3,
            atol=2e-4,
        )
    assert len(got.points) == len(want["points"])
    for got_point, want_point in zip(got.points, want["points"], strict=True):
        assert got_point.row_index == want_point["row_index"]
        assert_close(got_point.x, want_point["x"], label="rout.x", rtol=1e-9, atol=1e-10)
        assert_close(got_point.y, want_point["y"], label="rout.y", rtol=1e-9, atol=1e-10)
        assert_close(
            got_point.robust_residual,
            want_point["robust_residual"],
            label="rout.robust_residual",
            rtol=1e-3,
            atol=2e-4,
        )
        assert got_point.tested is want_point["tested"]
        assert got_point.is_outlier is want_point["is_outlier"]
        for field in ("t_ratio", "p_value", "threshold"):
            assert_close(
                getattr(got_point, field),
                want_point[field],
                label=f"rout.{field}",
                rtol=2e-3,
                atol=5e-4,
            )


def test_nonlinear_custom_golden() -> None:
    expected = json.loads((GOLDEN_DIR / "expected.json").read_text(encoding="utf-8"))
    assert len(expected["cases"]) == 7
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
        assert result.params == params
        y_result = result.y_results[0]
        assert y_result.n_pairs == case["n_pairs"]
        assert y_result.missing_pairs == case["missing_pairs"]
        assert y_result.non_numeric_pairs == 0
        fit = y_result.fit
        want = case["fit"]
        assert fit.available is want["available"]
        assert fit.equation == want["equation"]
        assert fit.equation_label == want["equation_label"]
        assert fit.formula == want["formula"]
        assert fit.n == want["n"]
        assert fit.parameter_count == want["parameter_count"]
        assert fit.fitted_parameter_count == want["fitted_parameter_count"]
        assert fit.residual_degrees_of_freedom == want["residual_degrees_of_freedom"]
        assert len(fit.parameters) == len(want["parameters"])
        for got, expected_param in zip(fit.parameters, want["parameters"], strict=True):
            assert got.name == expected_param["name"]
            assert got.fixed is expected_param["fixed"]
            assert_close(
                got.estimate,
                expected_param["estimate"],
                label=f"{case['id']}.{got.name}.estimate",
                rtol=1e-3,
                atol=1e-4,
            )
            assert_close(
                got.standard_error,
                expected_param["standard_error"],
                label=f"{case['id']}.{got.name}.se",
                rtol=1e-3,
                atol=2e-4,
            )
            for field in ("t", "p_value"):
                assert_close(
                    getattr(got, field),
                    expected_param[field],
                    label=f"{case['id']}.{got.name}.{field}",
                    rtol=2e-3,
                    atol=5e-4,
                )
            for field in ("ci_lower", "ci_upper"):
                assert_close(
                    getattr(got, field),
                    expected_param[field],
                    label=f"{case['id']}.{got.name}.{field}",
                    rtol=1e-3,
                    atol=2e-4,
                )
        assert_close(
            fit.r_squared,
            want["r_squared"],
            label=f"{case['id']}.r_squared",
            rtol=1e-4,
            atol=1e-5,
        )
        assert_close(
            fit.residual_standard_error,
            want["residual_standard_error"],
            label=f"{case['id']}.rse",
            rtol=1e-3,
            atol=2e-4,
        )
        assert len(fit.curve) == len(want["curve"])
        for got_point, expected_point in zip(fit.curve, want["curve"], strict=True):
            assert_close(
                got_point.x,
                expected_point["x"],
                label=f"{case['id']}.curve.x",
                rtol=1e-9,
                atol=1e-10,
            )
            assert_close(
                got_point.y,
                expected_point["y"],
                label=f"{case['id']}.curve.y",
                rtol=2e-4,
                atol=2e-4,
            )
        assert_band(
            fit.confidence_band,
            want["confidence_band"],
            label=f"{case['id']}.confidence_band",
        )
        assert_band(
            fit.prediction_band,
            want["prediction_band"],
            label=f"{case['id']}.prediction_band",
        )
        assert_residual_points(
            fit.residual_points, want["residual_points"], label=f"{case['id']}.residual_points"
        )
        _assert_interpolations(fit.interpolations, want["interpolations"])
        if "rout" in want:
            _assert_rout(fit.rout, want["rout"])
        else:
            assert fit.rout is None
        assert_diagnostics(
            y_result.diagnostics, case["diagnostics"], label=f"{case['id']}.diagnostics"
        )


def test_nonlinear_custom_residual_plot_golden_against_r_nls() -> None:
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
        assert plot.layout["title"]["text"] == "Residuals: user-defined equation"
        assert_residual_plot(plot, result.x_column_title, [case["fit"]])


def test_nonlinear_custom_xy_graph_golden() -> None:
    expected = json.loads((GOLDEN_DIR / "expected.json").read_text(encoding="utf-8"))
    for case in expected["cases"]:
        if case["id"] == "custom-line-rout":
            continue
        fit_params = case["params"]
        params = XyGraphParams(
            graph_type="nonlinear",
            confidence_level=fit_params["confidence_level"],
            equation="custom",
            custom_equation=fit_params["custom_equation"],
            initial_values=fit_params["initial_values"],
            fixed_values=fit_params["fixed_values"],
            bounds=fit_params["bounds"],
            weight_by=fit_params["weight_by"],
        )
        result = compute_xy_graph(
            XyGraphInput(
                table_id=1,
                table_name="golden",
                kind="xy",
                columns=[
                    GraphColumnSpec(title="X", role="x"),
                    GraphColumnSpec(title="Y", role="y"),
                ],
                rows=load_rows(GOLDEN_DIR, case["input"]),
            ),
            params,
        )
        assert result.params.custom_equation is not None
        assert (
            result.params.custom_equation.expression == fit_params["custom_equation"]["expression"]
        )
        assert result.series[0].available is True
        want = case["fit"]
        level = fit_params["confidence_level"] * 100
        traces = result.figure.data
        offset = 0
        if want["prediction_band"]:
            assert_graph_band(
                traces[offset],
                traces[offset + 1],
                want["prediction_band"],
                label=f"{case['id']}.prediction",
                name=f"{level:g}% prediction band",
            )
            offset += 2
        assert_graph_band(
            traces[offset],
            traces[offset + 1],
            want["confidence_band"],
            label=f"{case['id']}.confidence",
            name=f"{level:g}% confidence band",
        )
        offset += 2
        curve_trace = traces[offset]
        assert curve_trace["name"] == "Fitted user-defined equation"
        want_curve = want["curve"]
        assert len(curve_trace["x"]) == len(want_curve)
        for got_x, got_y, expected_point in zip(
            curve_trace["x"], curve_trace["y"], want_curve, strict=True
        ):
            assert_close(
                got_x,
                expected_point["x"],
                label=f"{case['id']}.graph.curve.x",
                rtol=1e-9,
                atol=1e-10,
            )
            assert_close(
                got_y,
                expected_point["y"],
                label=f"{case['id']}.graph.curve.y",
                rtol=2e-4,
                atol=2e-4,
            )
        offset += 1
        point_trace = traces[offset]
        assert point_trace["mode"] == "markers"
        want_points = want["residual_points"]
        assert len(point_trace["x"]) == len(want_points)
        for got_x, got_y, want_point in zip(
            point_trace["x"], point_trace["y"], want_points, strict=True
        ):
            assert_close(
                got_x,
                want_point["x"],
                label=f"{case['id']}.graph.point.x",
                rtol=1e-9,
                atol=1e-10,
            )
            assert_close(
                got_y,
                want_point["fitted"] + want_point["residual"],
                label=f"{case['id']}.graph.point.y",
                rtol=1e-3,
                atol=2e-4,
            )
        offset += 1
        residual_trace = traces[offset]
        assert residual_trace["name"] == "Standardized residuals"
        assert len(residual_trace["x"]) == len(want_points)
        for got_x, got_residual, want_point in zip(
            residual_trace["x"], residual_trace["y"], want_points, strict=True
        ):
            assert_close(
                got_x,
                want_point["x"],
                label=f"{case['id']}.graph.residual.x",
                rtol=1e-9,
                atol=1e-10,
            )
            assert_close(
                got_residual,
                want_point["standardized_residual"],
                label=f"{case['id']}.graph.residual.y",
                rtol=2e-3,
                atol=1e-3,
            )
        offset += 1
        assert offset == len(traces)
