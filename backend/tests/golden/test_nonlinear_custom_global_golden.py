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

GOLDEN_DIR = Path(__file__).resolve().parents[1] / "golden" / "nonlinear_custom_global"


def _load_rows(name: str) -> list[list[str | None]]:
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


def _assert_parameters(got_list, want_list, *, label: str) -> None:
    assert len(got_list) == len(want_list)
    for got, want in zip(got_list, want_list, strict=True):
        prefix = f"{label}.{got.name}"
        assert got.name == want["name"]
        assert got.fixed is want["fixed"]
        _close(got.estimate, want["estimate"], label=f"{prefix}.estimate", rtol=1e-3, atol=1e-4)
        _close(
            got.standard_error,
            want["standard_error"],
            label=f"{prefix}.standard_error",
            rtol=1e-3,
            atol=2e-4,
        )
        for field in ("t", "p_value"):
            _close(
                getattr(got, field),
                want[field],
                label=f"{prefix}.{field}",
                rtol=2e-3,
                atol=5e-4,
            )
        for field in ("ci_lower", "ci_upper"):
            _close(
                getattr(got, field),
                want[field],
                label=f"{prefix}.{field}",
                rtol=1e-3,
                atol=2e-4,
            )


def _assert_curve(got_curve, want_curve, *, label: str) -> None:
    assert len(got_curve) == len(want_curve)
    for got, want in zip(got_curve, want_curve, strict=True):
        _close(got.x, want["x"], label=f"{label}.x", rtol=1e-9, atol=1e-10)
        _close(got.y, want["y"], label=f"{label}.y", rtol=2e-4, atol=3e-4)


def _assert_interpolations(got_points, want_points, *, label: str) -> None:
    assert len(got_points) == len(want_points)
    for got, want in zip(got_points, want_points, strict=True):
        prefix = f"{label}.interpolation"
        _close(got.target_y, want["target_y"], label=f"{prefix}.target_y", rtol=1e-9, atol=1e-10)
        _close(got.x, want["x"], label=f"{prefix}.x", rtol=1e-5, atol=1e-6)
        for field in ("ci_lower", "ci_upper"):
            _close(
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
            rows=_load_rows(case["input"]),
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
        _close(
            fit.r_squared,
            want["r_squared"],
            label=f"{case['id']}.r_squared",
            rtol=1e-4,
            atol=1e-5,
        )
        _close(
            fit.adjusted_r_squared,
            want["adjusted_r_squared"],
            label=f"{case['id']}.adjusted_r_squared",
            rtol=1e-4,
            atol=1e-5,
        )
        _close(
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
            _close(
                got.r_squared,
                want_y["r_squared"],
                label=f"{prefix}.r_squared",
                rtol=1e-4,
                atol=1e-5,
            )
            _assert_curve(got.curve, want_y["curve"], label=f"{prefix}.curve")
            _assert_interpolations(got.interpolations, want_y["interpolations"], label=prefix)
            _assert_diagnostics(
                got.diagnostics, want_y["diagnostics"], label=f"{prefix}.diagnostics"
            )


def test_xy_custom_global_graph_golden_against_r_nls() -> None:
    expected = json.loads((GOLDEN_DIR / "expected.json").read_text(encoding="utf-8"))
    for case in expected["cases"]:
        params = case["params"]
        rows = _load_rows(case["input"])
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
        top_traces = sum(6 if params["weight_by"] == "none" else 4 for _ in want_ys)
        assert len(result.figure.data) == top_traces + len(want_ys)
        offset = 0
        for y_index, want_y in enumerate(want_ys):
            prefix = f"{case['id']}.{want_y['title']}"
            if params["weight_by"] == "none":
                prediction = result.figure.data[offset : offset + 2]
                assert prediction[1]["name"] == f"95% prediction band: {want_y['title']}"
                assert len(prediction[0]["y"]) == 100
                assert len(prediction[1]["y"]) == 100
                offset += 2
            band = result.figure.data[offset : offset + 2]
            assert band[1]["name"] == f"95% confidence band: {want_y['title']}"
            assert len(band[0]["y"]) == 100
            assert len(band[1]["y"]) == 100
            curve_trace = result.figure.data[offset + 2]
            assert curve_trace["name"] == (
                f"Fitted {want_y['title']}: {case['global_fit']['equation_label']}"
            )
            want_curve = want_y["curve"]
            for got_x, got_y, want_point in zip(
                curve_trace["x"], curve_trace["y"], want_curve, strict=True
            ):
                _close(
                    got_x,
                    want_point["x"],
                    label=f"{prefix}.curve.x",
                    rtol=1e-9,
                    atol=1e-10,
                )
                _close(
                    got_y,
                    want_point["y"],
                    label=f"{prefix}.curve.y",
                    rtol=2e-4,
                    atol=3e-4,
                )
            assert all(
                low <= fit <= high
                for low, fit, high in zip(band[0]["y"], curve_trace["y"], band[1]["y"], strict=True)
            )
            assert result.figure.data[offset + 3]["name"] == want_y["title"]
            offset += 4
            residual_trace = result.figure.data[top_traces + y_index]
            assert residual_trace["name"] == f"{want_y['title']}: standardized residuals"
            assert residual_trace["x"] == [float(row[0]) for row in rows]
