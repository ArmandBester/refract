from __future__ import annotations

import csv
import json
import math
from pathlib import Path

from app.graphs.models import GraphColumnSpec, XyGraphInput, XyGraphParams
from app.graphs.xy import compute_xy_graph
from app.stats.nonlinear_regression import compute_nonlinear_regression
from app.stats.nonlinear_regression_models import (
    NonlinearRegressionColumn,
    NonlinearRegressionInput,
    NonlinearRegressionParams,
)

GOLDEN_DIR = Path(__file__).resolve().parents[1] / "golden" / "nonlinear_custom"


def _load_input(name: str) -> list[list[str | None]]:
    with (GOLDEN_DIR / name).open(newline="", encoding="utf-8") as handle:
        rows = list(csv.reader(handle))
    return [[cell if cell != "" else None for cell in row] for row in rows[1:]]


def _close(actual, expected, *, label: str, rtol: float, atol: float) -> None:
    if expected is None:
        assert actual is None, f"{label}: expected None, got {actual!r}"
        return
    assert actual is not None, f"{label}: expected {expected!r}, got None"
    assert math.isclose(actual, expected, rel_tol=rtol, abs_tol=atol), (
        f"{label}: expected {expected!r}, got {actual!r}"
    )


def _assert_diagnostics(got, want, *, label: str) -> None:
    _close(
        got.shapiro_wilk_statistic,
        want["shapiro_wilk_statistic"],
        label=f"{label}.shapiro_stat",
        rtol=1e-4,
        atol=1e-5,
    )
    _close(
        got.shapiro_wilk_p_value,
        want["shapiro_wilk_p_value"],
        label=f"{label}.shapiro_p",
        rtol=1e-4,
        atol=1e-5,
    )
    assert got.runs == want["runs"], f"{label}: runs"
    _close(
        got.expected_runs,
        want["expected_runs"],
        label=f"{label}.expected_runs",
        rtol=1e-9,
        atol=1e-9,
    )
    for field in ("runs_z", "runs_p_value"):
        _close(
            getattr(got, field),
            want[field],
            label=f"{label}.{field}",
            rtol=2e-3,
            atol=5e-4,
        )
    assert len(got.residuals) == len(want["residuals"])
    for value, want_value in zip(got.residuals, want["residuals"], strict=True):
        _close(
            value,
            want_value,
            label=f"{label}.residual",
            rtol=1e-4,
            atol=1e-5,
        )


def _assert_interpolations(got_points, want_points) -> None:
    assert len(got_points) == len(want_points)
    for got, want in zip(got_points, want_points, strict=True):
        _close(
            got.target_y, want["target_y"], label="interpolation.target_y", rtol=1e-9, atol=1e-10
        )
        _close(got.x, want["x"], label="interpolation.x", rtol=1e-5, atol=1e-6)
        for field in ("ci_lower", "ci_upper"):
            _close(
                getattr(got, field),
                want[field],
                label=f"interpolation.{field}",
                rtol=2e-4,
                atol=2e-4,
            )


def _assert_rout(got, want) -> None:
    assert got is not None
    _close(got.q, want["q"], label="rout.q", rtol=1e-9, atol=1e-10)
    assert got.df == want["df"]
    _close(got.rsdr, want["rsdr"], label="rout.rsdr", rtol=1e-3, atol=2e-4)
    assert got.tested_count == want["tested_count"]
    assert got.outlier_count == want["outlier_count"]
    assert got.kept_n == want["kept_n"]
    assert len(got.robust_parameters) == len(want["robust_parameters"])
    for got_param, want_param in zip(got.robust_parameters, want["robust_parameters"], strict=True):
        assert got_param.name == want_param["name"]
        _close(
            got_param.estimate,
            want_param["estimate"],
            label=f"rout.{got_param.name}",
            rtol=1e-3,
            atol=2e-4,
        )
    assert len(got.points) == len(want["points"])
    for got_point, want_point in zip(got.points, want["points"], strict=True):
        assert got_point.row_index == want_point["row_index"]
        _close(got_point.x, want_point["x"], label="rout.x", rtol=1e-9, atol=1e-10)
        _close(got_point.y, want_point["y"], label="rout.y", rtol=1e-9, atol=1e-10)
        _close(
            got_point.robust_residual,
            want_point["robust_residual"],
            label="rout.robust_residual",
            rtol=1e-3,
            atol=2e-4,
        )
        assert got_point.tested is want_point["tested"]
        assert got_point.is_outlier is want_point["is_outlier"]
        for field in ("t_ratio", "p_value", "threshold"):
            _close(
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
            rows=_load_input(case["input"]),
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
            _close(
                got.estimate,
                expected_param["estimate"],
                label=f"{case['id']}.{got.name}.estimate",
                rtol=1e-3,
                atol=1e-4,
            )
            _close(
                got.standard_error,
                expected_param["standard_error"],
                label=f"{case['id']}.{got.name}.se",
                rtol=1e-3,
                atol=2e-4,
            )
            for field in ("t", "p_value"):
                _close(
                    getattr(got, field),
                    expected_param[field],
                    label=f"{case['id']}.{got.name}.{field}",
                    rtol=2e-3,
                    atol=5e-4,
                )
            for field in ("ci_lower", "ci_upper"):
                _close(
                    getattr(got, field),
                    expected_param[field],
                    label=f"{case['id']}.{got.name}.{field}",
                    rtol=1e-3,
                    atol=2e-4,
                )
        _close(
            fit.r_squared,
            want["r_squared"],
            label=f"{case['id']}.r_squared",
            rtol=1e-4,
            atol=1e-5,
        )
        _close(
            fit.residual_standard_error,
            want["residual_standard_error"],
            label=f"{case['id']}.rse",
            rtol=1e-3,
            atol=2e-4,
        )
        assert len(fit.curve) == len(want["curve"])
        for got_point, expected_point in zip(fit.curve, want["curve"], strict=True):
            _close(
                got_point.x,
                expected_point["x"],
                label=f"{case['id']}.curve.x",
                rtol=1e-9,
                atol=1e-10,
            )
            _close(
                got_point.y,
                expected_point["y"],
                label=f"{case['id']}.curve.y",
                rtol=2e-4,
                atol=2e-4,
            )
        _assert_interpolations(fit.interpolations, want["interpolations"])
        if "rout" in want:
            _assert_rout(fit.rout, want["rout"])
        else:
            assert fit.rout is None
        _assert_diagnostics(
            y_result.diagnostics, case["diagnostics"], label=f"{case['id']}.diagnostics"
        )


def test_nonlinear_custom_xy_graph_golden() -> None:
    expected = json.loads((GOLDEN_DIR / "expected.json").read_text(encoding="utf-8"))
    case = next(item for item in expected["cases"] if item["id"] == "custom-line")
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
            rows=_load_input(case["input"]),
        ),
        params,
    )
    assert result.params.custom_equation is not None
    assert result.params.custom_equation.expression == fit_params["custom_equation"]["expression"]
    assert result.series[0].available is True
    trace = next(
        item for item in result.figure.data if item.get("name") == "Fitted user-defined equation"
    )
    want_curve = case["fit"]["curve"]
    assert len(trace["x"]) == len(want_curve)
    for got_x, got_y, expected_point in zip(trace["x"], trace["y"], want_curve, strict=True):
        _close(
            got_x,
            expected_point["x"],
            label="custom-graph.curve.x",
            rtol=1e-9,
            atol=1e-10,
        )
        _close(
            got_y,
            expected_point["y"],
            label="custom-graph.curve.y",
            rtol=2e-4,
            atol=2e-4,
        )
