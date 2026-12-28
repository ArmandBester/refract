from __future__ import annotations

import json
from pathlib import Path

from app.graphs.models import GraphColumnSpec, XyGraphInput, XyGraphParams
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
    assert_diagnostics,
    assert_graph_band,
    assert_residual_plot,
    assert_residual_points,
    load_rows,
)

GOLDEN_DIR = Path(__file__).resolve().parents[1] / "golden" / "nonlinear_custom_global"


def _assert_parameters(got_list, want_list, *, label: str) -> None:
    assert len(got_list) == len(want_list)
    for got, want in zip(got_list, want_list, strict=True):
        prefix = f"{label}.{got.name}"
        assert got.name == want["name"]
        assert got.fixed is want["fixed"]
        assert_close(
            got.estimate, want["estimate"], label=f"{prefix}.estimate", rtol=1e-3, atol=1e-4
        )
        assert_close(
            got.standard_error,
            want["standard_error"],
            label=f"{prefix}.standard_error",
            rtol=1e-3,
            atol=2e-4,
        )
        for field in ("t", "p_value"):
            assert_close(
                getattr(got, field),
                want[field],
                label=f"{prefix}.{field}",
                rtol=2e-3,
                atol=5e-4,
            )
        for field in ("ci_lower", "ci_upper"):
            assert_close(
                getattr(got, field),
                want[field],
                label=f"{prefix}.{field}",
                rtol=1e-3,
                atol=2e-4,
            )


def _assert_curve(got_curve, want_curve, *, label: str) -> None:
    assert len(got_curve) == len(want_curve)
    for got, want in zip(got_curve, want_curve, strict=True):
        assert_close(got.x, want["x"], label=f"{label}.x", rtol=1e-9, atol=1e-10)
        assert_close(got.y, want["y"], label=f"{label}.y", rtol=2e-4, atol=3e-4)


def _assert_interpolations(got_points, want_points, *, label: str) -> None:
    assert len(got_points) == len(want_points)
    for got, want in zip(got_points, want_points, strict=True):
        prefix = f"{label}.interpolation"
        assert_close(
            got.target_y, want["target_y"], label=f"{prefix}.target_y", rtol=1e-9, atol=1e-10
        )
        assert_close(got.x, want["x"], label=f"{prefix}.x", rtol=1e-5, atol=1e-6)
        for field in ("ci_lower", "ci_upper"):
            assert_close(
                getattr(got, field),
                want[field],
                label=f"{prefix}.{field}",
                rtol=2e-4,
                atol=2e-4,
            )


def test_nonlinear_custom_global_golden_against_r_nls() -> None:
    expected = json.loads((GOLDEN_DIR / "expected.json").read_text(encoding="utf-8"))
    assert len(expected["cases"]) == 5
    for case in expected["cases"]:
        params = NonlinearRegressionParams(**case["params"])
        data = NonlinearRegressionInput(
            table_id=1,
            table_name="golden global",
            kind="xy",
            columns=[
                NonlinearRegressionColumn(title="X", role="x"),
                NonlinearRegressionColumn(title="Y1", role="y"),
                NonlinearRegressionColumn(title="Y2", role="y"),
            ],
            rows=load_rows(GOLDEN_DIR, case["input"]),
        )
        result = compute_nonlinear_regression(data, params)
        assert result.params == params
        assert result.y_results == []
        fit = result.global_fit
        assert fit is not None
        want = case["global_fit"]
        assert fit.available is want["available"]
        assert fit.equation == want["equation"]
        assert fit.equation_label == want["equation_label"]
        assert fit.formula == want["formula"]
        assert fit.n == want["n"]
        assert fit.y_count == want["y_count"]
        assert fit.parameter_count == want["parameter_count"]
        assert fit.fitted_parameter_count == want["fitted_parameter_count"]
        assert fit.residual_degrees_of_freedom == want["residual_degrees_of_freedom"]
        assert fit.initial_values == want["initial_values"]
        _assert_parameters(fit.parameters, want["parameters"], label=f"{case['id']}.global")
        assert_close(
            fit.r_squared,
            want["r_squared"],
            label=f"{case['id']}.r_squared",
            rtol=1e-4,
            atol=1e-5,
        )
        assert_close(
            fit.adjusted_r_squared,
            want["adjusted_r_squared"],
            label=f"{case['id']}.adjusted_r_squared",
            rtol=1e-4,
            atol=1e-5,
        )
        assert_close(
            fit.residual_standard_error,
            want["residual_standard_error"],
            label=f"{case['id']}.residual_standard_error",
            rtol=1e-3,
            atol=2e-4,
        )
        assert len(result.global_y_results) == len(case["global_y_results"])
        for got, want_y in zip(result.global_y_results, case["global_y_results"], strict=True):
            prefix = f"{case['id']}.{want_y['title']}"
            assert got.column_index == want_y["column_index"]
            assert got.title == want_y["title"]
            assert got.n_pairs == want_y["n_pairs"]
            assert got.missing_pairs == want_y["missing_pairs"]
            assert got.non_numeric_pairs == want_y["non_numeric_pairs"]
            assert got.weighted_out_pairs == want_y["weighted_out_pairs"]
            assert got.domain_out_pairs == want_y["domain_out_pairs"]
            assert got.x_title == want_y["x_title"]
            assert got.initial_values == want_y["initial_values"]
            _assert_parameters(got.parameters, want_y["parameters"], label=prefix)
            assert_close(
                got.r_squared,
                want_y["r_squared"],
                label=f"{prefix}.r_squared",
                rtol=1e-4,
                atol=1e-5,
            )
            _assert_curve(got.curve, want_y["curve"], label=f"{prefix}.curve")
            assert_band(
                got.confidence_band,
                want_y["confidence_band"],
                label=f"{prefix}.confidence_band",
            )
            assert_band(
                got.prediction_band,
                want_y["prediction_band"],
                label=f"{prefix}.prediction_band",
            )
            assert_residual_points(
                got.residual_points,
                want_y["residual_points"],
                label=f"{prefix}.residual_points",
            )
            _assert_interpolations(got.interpolations, want_y["interpolations"], label=prefix)
            assert_diagnostics(
                got.diagnostics, want_y["diagnostics"], label=f"{prefix}.diagnostics"
            )


def test_custom_global_fit_plot_golden_against_r_nls() -> None:
    expected = json.loads((GOLDEN_DIR / "expected.json").read_text(encoding="utf-8"))
    for case in expected["cases"]:
        params = NonlinearRegressionParams(**case["params"])
        data = NonlinearRegressionInput(
            table_id=1,
            table_name="golden global",
            kind="xy",
            columns=[
                NonlinearRegressionColumn(title="X", role="x"),
                NonlinearRegressionColumn(title="Y1", role="y"),
                NonlinearRegressionColumn(title="Y2", role="y"),
            ],
            rows=load_rows(GOLDEN_DIR, case["input"]),
        )
        result = compute_nonlinear_regression(data, params)
        plot = build_global_fit_plot(result)
        assert plot is not None
        want_fit = case["global_fit"]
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
            want_points = want["residual_points"]
            assert len(observations["x"]) == len(want_points)
            for index, point in enumerate(want_points):
                assert_close(
                    observations["x"][index],
                    point["x"],
                    label="plot.obs.x",
                    rtol=1e-9,
                    atol=1e-10,
                )
                assert_close(
                    observations["y"][index],
                    point["fitted"] + point["residual"],
                    label="plot.obs.y",
                    rtol=1e-3,
                    atol=2e-4,
                )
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
            assert curve_trace["name"] == "Fitted curve: user-defined equation"
            assert curve_trace["mode"] == "lines"
            assert len(curve_trace["x"]) == len(want["curve"])
            for index, point in enumerate(want["curve"]):
                assert_close(
                    curve_trace["x"][index],
                    point["x"],
                    label="plot.curve.x",
                    rtol=1e-9,
                    atol=1e-10,
                )
                assert_close(
                    curve_trace["y"][index],
                    point["y"],
                    label="plot.curve.y",
                    rtol=2e-4,
                    atol=3e-4,
                )
            offset += 1
        assert plot.layout["yaxis"]["title"]["text"] == (case["global_y_results"][0]["title"])
        rows = len(case["global_y_results"])
        assert plot.layout[f"xaxis{rows}"]["title"]["text"] == "X"
        json.dumps(plot.model_dump(), allow_nan=False)


def test_custom_global_residual_plot_golden_against_r_nls() -> None:
    expected = json.loads((GOLDEN_DIR / "expected.json").read_text(encoding="utf-8"))
    for case in expected["cases"]:
        params = NonlinearRegressionParams(**case["params"])
        data = NonlinearRegressionInput(
            table_id=1,
            table_name="golden global",
            kind="xy",
            columns=[
                NonlinearRegressionColumn(title="X", role="x"),
                NonlinearRegressionColumn(title="Y1", role="y"),
                NonlinearRegressionColumn(title="Y2", role="y"),
            ],
            rows=load_rows(GOLDEN_DIR, case["input"]),
        )
        result = compute_nonlinear_regression(data, params)
        plot = build_fit_residual_plot(result)
        assert plot is not None
        assert plot.layout["title"]["text"] == "Residuals: user-defined equation"
        assert_residual_plot(plot, result.x_column_title, case["global_y_results"])


def test_xy_custom_global_graph_golden_against_r_nls() -> None:
    expected = json.loads((GOLDEN_DIR / "expected.json").read_text(encoding="utf-8"))
    for case in expected["cases"]:
        params = case["params"]
        rows = load_rows(GOLDEN_DIR, case["input"])
        result = compute_xy_graph(
            XyGraphInput(
                table_id=1,
                table_name="golden global",
                kind="xy",
                columns=[
                    GraphColumnSpec(title="X", role="x"),
                    GraphColumnSpec(title="Y1", role="y"),
                    GraphColumnSpec(title="Y2", role="y"),
                ],
                rows=rows,
            ),
            XyGraphParams(
                graph_type="nonlinear",
                confidence_level=params["confidence_level"],
                equation="custom",
                custom_equation=params["custom_equation"],
                initial_values=params["initial_values"],
                fixed_values=params["fixed_values"],
                bounds=params["bounds"],
                shared_parameters=params["shared_parameters"],
                weight_by=params["weight_by"],
            ),
        )
        assert result.params.shared_parameters == params["shared_parameters"]
        assert len(result.series) == 2
        assert [series.available for series in result.series] == [True, True]
        want_ys = case["global_y_results"]
        level = params["confidence_level"] * 100
        top_traces = sum(6 if want_y["prediction_band"] else 4 for want_y in want_ys)
        assert len(result.figure.data) == top_traces + len(want_ys)
        offset = 0
        for y_index, want_y in enumerate(want_ys):
            prefix = f"{case['id']}.{want_y['title']}"
            if want_y["prediction_band"]:
                assert_graph_band(
                    result.figure.data[offset],
                    result.figure.data[offset + 1],
                    want_y["prediction_band"],
                    label=f"{prefix}.prediction",
                    name=f"{level:g}% prediction band: {want_y['title']}",
                )
                offset += 2
            assert_graph_band(
                result.figure.data[offset],
                result.figure.data[offset + 1],
                want_y["confidence_band"],
                label=f"{prefix}.confidence",
                name=f"{level:g}% confidence band: {want_y['title']}",
            )
            offset += 2
            curve_trace = result.figure.data[offset]
            point_trace = result.figure.data[offset + 1]
            offset += 2
            assert curve_trace["name"] == (
                f"Fitted {want_y['title']}: {case['global_fit']['equation_label']}"
            )
            assert curve_trace["mode"] == "lines"
            assert point_trace["name"] == want_y["title"]
            assert point_trace["mode"] == "markers"
            want_curve = want_y["curve"]
            assert len(curve_trace["x"]) == len(want_curve)
            for got_x, got_y, want_point in zip(
                curve_trace["x"], curve_trace["y"], want_curve, strict=True
            ):
                assert_close(
                    got_x,
                    want_point["x"],
                    label=f"{prefix}.curve.x",
                    rtol=1e-9,
                    atol=1e-10,
                )
                assert_close(
                    got_y,
                    want_point["y"],
                    label=f"{prefix}.curve.y",
                    rtol=2e-4,
                    atol=3e-4,
                )
            want_points = want_y["residual_points"]
            assert len(point_trace["x"]) == len(want_points)
            for got_x, got_y, want_point in zip(
                point_trace["x"], point_trace["y"], want_points, strict=True
            ):
                assert_close(
                    got_x,
                    want_point["x"],
                    label=f"{prefix}.point.x",
                    rtol=1e-9,
                    atol=1e-10,
                )
                assert_close(
                    got_y,
                    want_point["fitted"] + want_point["residual"],
                    label=f"{prefix}.point.y",
                    rtol=1e-3,
                    atol=2e-4,
                )
            residual_trace = result.figure.data[top_traces + y_index]
            assert residual_trace["name"] == f"{want_y['title']}: standardized residuals"
            assert len(residual_trace["x"]) == len(want_points)
            for got_x, got_res, want_point in zip(
                residual_trace["x"], residual_trace["y"], want_points, strict=True
            ):
                assert_close(
                    got_x,
                    want_point["x"],
                    label=f"{prefix}.residual.x",
                    rtol=1e-9,
                    atol=1e-10,
                )
                assert_close(
                    got_res,
                    want_point["standardized_residual"],
                    label=f"{prefix}.residual.standardized",
                    rtol=2e-3,
                    atol=1e-3,
                )
        assert offset == top_traces
