from __future__ import annotations

import json

import pytest
from pydantic import ValidationError

from app.stats.nonlinear_model_comparison_global_models import GlobalNonlinearModelSpec
from app.stats.nonlinear_model_comparison_models import NonlinearModelSpec
from app.stats.nonlinear_parameter_comparison_models import NonlinearParameterComparisonParams
from app.stats.nonlinear_regression import compute_nonlinear_regression
from app.stats.nonlinear_regression_custom import CustomEquation
from app.stats.nonlinear_regression_models import (
    NonlinearRegressionColumn,
    NonlinearRegressionInput,
    NonlinearRegressionParams,
)

CUSTOM_LINE = {"expression": "a + b * X", "parameters": ["a", "b"]}


def _rows(noise: float = 0.08) -> list[list[str | None]]:
    rows: list[list[str | None]] = []
    for x in range(1, 8):
        y = 2.0 + 1.5 * x + (noise if x % 2 else -noise)
        rows.append([str(x), f"{y:.5f}"])
    return rows


def _compute(
    *,
    equation: str = "custom",
    custom_equation: dict | None = None,
    initial_values: dict | None = None,
    **kwargs,
):
    data = NonlinearRegressionInput(
        table_id=1,
        table_name="test",
        kind="xy",
        columns=[
            NonlinearRegressionColumn(title="X", role="x"),
            NonlinearRegressionColumn(title="Y", role="y"),
        ],
        rows=_rows(),
    )
    params = NonlinearRegressionParams(
        equation=equation,
        custom_equation=custom_equation if custom_equation is not None else CUSTOM_LINE,
        initial_values=(initial_values if initial_values is not None else {"a": 0.0, "b": 1.0}),
        **kwargs,
    )
    return compute_nonlinear_regression(data, params)


def test_custom_equation_validates_expression_and_options() -> None:
    params = NonlinearRegressionParams(
        equation="custom",
        custom_equation=CUSTOM_LINE,
        initial_values={"a": 0.0, "b": 1.0},
        fixed_values=None,
        bounds=None,
        weight_by="inverse_y_squared",
        ci_method="wald",
        robust_method="none",
    )
    assert params.custom_equation is not None
    assert params.custom_equation.expression == "a + b * X"
    with pytest.raises(ValidationError):
        NonlinearRegressionParams(equation="custom", initial_values={"a": 0.0, "b": 1.0})
    with pytest.raises(ValidationError):
        NonlinearRegressionParams(equation="custom", custom_equation=CUSTOM_LINE)
    robust = NonlinearRegressionParams(
        equation="custom",
        custom_equation=CUSTOM_LINE,
        initial_values={"a": 0.0, "b": 1.0},
        robust_method="rout",
        rout_q=0.05,
    )
    assert robust.robust_method == "rout"
    assert robust.rout_q == 0.05
    with pytest.raises(ValidationError):
        NonlinearRegressionParams(
            equation="custom",
            custom_equation=CUSTOM_LINE,
            initial_values={"a": 0.0, "b": 1.0},
            robust_method="rout",
            weight_by="inverse_y_squared",
        )
    with pytest.raises(ValidationError):
        NonlinearRegressionParams(
            equation="custom",
            custom_equation=CUSTOM_LINE,
            initial_values={"a": 0.0, "b": 1.0},
            shared_parameters=["b"],
            robust_method="rout",
        )
    interpolated = NonlinearRegressionParams(
        equation="custom",
        custom_equation=CUSTOM_LINE,
        initial_values={"a": 0.0, "b": 1.0},
        interpolation_y=[2.0],
    )
    assert interpolated.interpolation_y == [2.0]
    shared = NonlinearRegressionParams(
        equation="custom",
        custom_equation=CUSTOM_LINE,
        initial_values={"a": 0.0, "b": 1.0},
        shared_parameters=["b"],
    )
    assert shared.shared_parameters == ["b"]
    with pytest.raises(ValidationError):
        NonlinearRegressionParams(
            equation="custom",
            custom_equation=CUSTOM_LINE,
            initial_values={"a": 0.0, "b": 1.0},
            shared_parameters=["Bad"],
        )
    with pytest.raises(ValidationError):
        NonlinearRegressionParams(
            equation="linear",
            custom_equation=CUSTOM_LINE,
        )
    with pytest.raises(ValidationError):
        CustomEquation(expression="a + b * X + gamma(X)", parameters=["a", "b"])
    with pytest.raises(ValidationError):
        CustomEquation(expression="X", parameters=[])


def test_custom_fit_matches_builtin_line() -> None:
    builtin = compute_nonlinear_regression(
        NonlinearRegressionInput(
            table_id=1,
            table_name="test",
            kind="xy",
            columns=[
                NonlinearRegressionColumn(title="X", role="x"),
                NonlinearRegressionColumn(title="Y", role="y"),
            ],
            rows=_rows(),
        ),
        NonlinearRegressionParams(equation="linear"),
    )
    custom = _compute()
    builtin_fit = builtin.y_results[0].fit
    fit = custom.y_results[0].fit
    assert custom.params.custom_equation is not None
    assert fit.available is True
    assert fit.equation == "custom"
    assert fit.equation_label == "user-defined equation"
    assert fit.formula == "Y = a + b * X"
    for got, want in zip(fit.parameters, builtin_fit.parameters, strict=True):
        assert got.estimate == pytest.approx(want.estimate)
        assert got.standard_error == pytest.approx(want.standard_error)
        assert got.ci_lower == pytest.approx(want.ci_lower)
        assert got.ci_upper == pytest.approx(want.ci_upper)
    assert fit.r_squared == pytest.approx(builtin_fit.r_squared)
    assert fit.adjusted_r_squared == pytest.approx(builtin_fit.adjusted_r_squared)
    assert fit.residual_standard_error == pytest.approx(builtin_fit.residual_standard_error)
    assert len(fit.curve) == len(builtin_fit.curve)


def test_custom_fit_supports_fixed_values_bounds_and_weighting() -> None:
    fixed = (
        _compute(
            custom_equation={"expression": "a + b * X", "parameters": ["a", "b"]},
            initial_values={"a": 0.0},
            fixed_values={"b": 1.5},
        )
        .y_results[0]
        .fit
    )
    assert fixed.available is True
    assert fixed.parameters[0].estimate is not None
    assert abs(fixed.parameters[0].estimate - 2.0) < 0.05
    assert fixed.parameters[1].fixed is True
    assert fixed.parameters[1].estimate == pytest.approx(1.5)

    bounded = (
        _compute(
            initial_values={"a": 0.0, "b": 1.0},
            bounds={"b": {"lower": 1.0, "upper": 1.6}},
        )
        .y_results[0]
        .fit
    )
    assert bounded.available is True
    slope = bounded.parameters[1]
    assert slope.estimate is not None and 1.0 <= slope.estimate <= 1.6

    weighted = _compute(weight_by="inverse_y_squared").y_results[0].fit
    assert weighted.available is True
    assert weighted.parameters[1].standard_error is not None


def test_custom_profile_intervals_match_wald_for_linear_fit() -> None:
    wald_fit = _compute().y_results[0].fit
    profile_fit = _compute(ci_method="profile").y_results[0].fit
    assert profile_fit.available is True
    for wald_param, profile_param in zip(wald_fit.parameters, profile_fit.parameters, strict=True):
        assert profile_param.ci_lower == pytest.approx(wald_param.ci_lower, rel=1e-4, abs=1e-5)
        assert profile_param.ci_upper == pytest.approx(wald_param.ci_upper, rel=1e-4, abs=1e-5)
    json.dumps(profile_fit.model_dump(), allow_nan=False)


def test_custom_profile_interval_bounded_parameter_returns_null_with_note() -> None:
    fit = (
        _compute(
            ci_method="profile",
            initial_values={"a": 0.0, "b": 1.5},
            bounds={"b": {"lower": 1.49, "upper": 1.51}},
        )
        .y_results[0]
        .fit
    )
    assert fit.available is True
    intercept, slope = fit.parameters
    assert intercept.ci_lower is not None and intercept.ci_upper is not None
    assert slope.ci_lower is None and slope.ci_upper is None
    assert fit.note is not None
    assert "Profile confidence intervals are not available for: b." in fit.note
    json.dumps(fit.model_dump(), allow_nan=False)


def test_custom_separate_interpolation_returns_point_and_interval() -> None:
    fit = _compute(interpolation_y=[5.5]).y_results[0].fit
    assert fit.available is True
    assert len(fit.interpolations) == 1
    point = fit.interpolations[0]
    assert point.target_y == pytest.approx(5.5)
    assert 1.0 < point.x < 7.0
    assert point.ci_lower is not None and point.ci_upper is not None
    assert point.ci_lower < point.x < point.ci_upper
    json.dumps(fit.model_dump(), allow_nan=False)


def test_custom_separate_interpolation_uses_fixed_and_bounded_parameters() -> None:
    fit = (
        _compute(
            interpolation_y=[5.5],
            initial_values={"b": 1.5},
            fixed_values={"a": 2.0},
            bounds={"b": {"lower": 1.0, "upper": 1.6}},
        )
        .y_results[0]
        .fit
    )
    assert fit.available is True
    assert len(fit.interpolations) == 1
    point = fit.interpolations[0]
    assert 1.0 < point.x < 7.0
    assert point.ci_lower is not None and point.ci_upper is not None
    assert point.ci_lower < point.x < point.ci_upper


def test_custom_interpolation_target_outside_curve_returns_no_points() -> None:
    fit = _compute(interpolation_y=[50.0]).y_results[0].fit
    assert fit.available is True
    assert fit.interpolations == []


def _rout_rows() -> list[list[str | None]]:
    return [
        ["1", "2.18"],
        ["2", "2.52"],
        ["3", "3.18"],
        ["4", "3.52"],
        ["5", "4.18"],
        ["6", "4.52"],
        ["7", "5.18"],
        ["8", "9.02"],
        ["9", "6.18"],
        ["10", "6.52"],
    ]


def _compute_rows(rows: list[list[str | None]], *, equation: str = "custom", **kwargs):
    data = NonlinearRegressionInput(
        table_id=1,
        table_name="test",
        kind="xy",
        columns=[
            NonlinearRegressionColumn(title="X", role="x"),
            NonlinearRegressionColumn(title="Y", role="y"),
        ],
        rows=rows,
    )
    if equation == "custom":
        kwargs.setdefault("custom_equation", CUSTOM_LINE)
        kwargs.setdefault("initial_values", {"a": 0.0, "b": 1.0})
    params = NonlinearRegressionParams(equation=equation, **kwargs)
    return compute_nonlinear_regression(data, params)


def test_custom_rout_matches_builtin_line() -> None:
    rows = _rout_rows()
    custom = _compute_rows(rows, robust_method="rout").y_results[0].fit
    builtin = _compute_rows(rows, equation="linear", robust_method="rout").y_results[0].fit
    assert custom.available is True
    assert custom.rout is not None and builtin.rout is not None
    assert custom.rout.outlier_count == 1
    assert custom.rout.tested_count == builtin.rout.tested_count
    assert custom.rout.kept_n == builtin.rout.kept_n
    assert custom.rout.rsdr == pytest.approx(builtin.rout.rsdr, rel=1e-6, abs=1e-8)
    for got_param, want_param in zip(custom.parameters, builtin.parameters, strict=True):
        assert got_param.estimate == pytest.approx(want_param.estimate, rel=1e-6, abs=1e-8)
        assert got_param.standard_error == pytest.approx(
            want_param.standard_error, rel=1e-5, abs=1e-7
        )
    for got_point, want_point in zip(custom.rout.points, builtin.rout.points, strict=True):
        assert got_point.row_index == want_point.row_index
        assert got_point.is_outlier is want_point.is_outlier
        assert got_point.robust_residual == pytest.approx(
            want_point.robust_residual, rel=1e-5, abs=1e-7
        )
    json.dumps(custom.model_dump(), allow_nan=False)


def test_custom_rout_refits_kept_rows() -> None:
    rows = _rout_rows()
    result = _compute_rows(rows, robust_method="rout")
    fit = result.y_results[0].fit
    assert fit.available is True
    assert fit.rout is not None
    flagged = [point for point in fit.rout.points if point.is_outlier]
    assert len(flagged) == 1
    assert flagged[0].row_index == 7
    assert fit.n == len(rows) - 1
    kept_rows = [row for index, row in enumerate(rows) if index != 7]
    ols = _compute_rows(kept_rows).y_results[0].fit
    for got_param, ols_param in zip(fit.parameters, ols.parameters, strict=True):
        assert got_param.estimate == pytest.approx(ols_param.estimate, rel=1e-6, abs=1e-8)
    checks = {check.name: check for check in result.checks}
    assert checks["Y: ROUT outliers"].status == "warning"
    assert "ROUT" in result.summary
    assert fit.note is not None and "ROUT" in fit.note


def test_custom_rout_supports_fixed_values_and_bounds() -> None:
    rows = _rout_rows()
    options = {
        "fixed_values": {"a": 2.0},
        "bounds": {"b": {"lower": 0.4, "upper": 0.6}},
    }
    result = _compute_rows(
        rows,
        initial_values={"b": 0.5},
        robust_method="rout",
        **options,
    )
    fit = result.y_results[0].fit
    assert fit.available is True
    assert fit.rout is not None
    assert fit.rout.outlier_count == 1
    kept_rows = [row for index, row in enumerate(rows) if index != 7]
    kept = _compute_rows(kept_rows, initial_values={"b": 0.5}, **options).y_results[0].fit
    intercept, slope = fit.parameters
    assert intercept.fixed is True and intercept.estimate == pytest.approx(2.0)
    assert slope.estimate == pytest.approx(kept.parameters[1].estimate, rel=1e-6, abs=1e-8)
    json.dumps(fit.model_dump(), allow_nan=False)


def test_custom_equation_non_finite_curve_is_unavailable() -> None:
    fit = (
        _compute(
            custom_equation={"expression": "sqrt(-X) + a", "parameters": ["a"]},
            initial_values={"a": 1.0},
        )
        .y_results[0]
        .fit
    )
    assert fit.available is False
    assert fit.note is not None
    assert "could not be evaluated" in fit.note


def _compute_global(**kwargs):
    data = NonlinearRegressionInput(
        table_id=1,
        table_name="test",
        kind="xy",
        columns=[
            NonlinearRegressionColumn(title="X", role="x"),
            NonlinearRegressionColumn(title="Y1", role="y"),
            NonlinearRegressionColumn(title="Y2", role="y"),
        ],
        rows=[
            [
                str(x),
                f"{2.0 + 1.5 * x + (0.08 if x % 2 else -0.08):.5f}",
                f"{4.0 + 1.5 * x + (-0.06 if x % 2 else 0.06):.5f}",
            ]
            for x in range(1, 8)
        ],
    )
    params = NonlinearRegressionParams(
        equation="custom",
        custom_equation=CUSTOM_LINE,
        initial_values={"a": 0.0, "b": 1.0},
        shared_parameters=["b"],
        **kwargs,
    )
    return compute_nonlinear_regression(data, params)


def test_custom_global_fit_supports_shared_parameters() -> None:
    result = _compute_global()
    fit = result.global_fit
    assert fit is not None
    assert fit.available is True
    assert fit.equation == "custom"
    assert fit.equation_label == "user-defined equation"
    assert fit.formula == "Y = a + b * X"
    assert fit.fitted_parameter_count == 3
    assert [parameter.name for parameter in fit.parameters] == ["b"]
    assert len(result.global_y_results) == 2
    assert [
        [parameter.name for parameter in item.parameters] for item in result.global_y_results
    ] == [["a"], ["a"]]
    assert all(len(item.curve) == 100 for item in result.global_y_results)
    assert "shared b" in result.summary


def test_custom_global_profile_intervals_for_shared_and_per_y_parameters() -> None:
    result = _compute_global(ci_method="profile")
    fit = result.global_fit
    assert fit is not None and fit.available is True
    slope = fit.parameters[0]
    assert slope.ci_lower is not None and slope.ci_upper is not None
    assert slope.ci_lower < slope.estimate < slope.ci_upper
    for y_result in result.global_y_results:
        intercept = y_result.parameters[0]
        assert intercept.ci_lower is not None and intercept.ci_upper is not None
        assert intercept.ci_lower < intercept.estimate < intercept.ci_upper
    json.dumps(result.model_dump(), allow_nan=False)


def test_custom_global_interpolation_returns_points_for_each_y() -> None:
    result = _compute_global(interpolation_y=[10.0])
    fit = result.global_fit
    assert fit is not None and fit.available is True
    assert len(result.global_y_results) == 2
    for y_result in result.global_y_results:
        assert len(y_result.interpolations) == 1
        point = y_result.interpolations[0]
        assert point.target_y == pytest.approx(10.0)
        assert 1.0 < point.x < 7.0
        assert point.ci_lower is not None and point.ci_upper is not None
        assert point.ci_lower < point.x < point.ci_upper
    assert (
        result.global_y_results[0].interpolations[0].x
        != result.global_y_results[1].interpolations[0].x
    )
    json.dumps(result.model_dump(), allow_nan=False)


def test_custom_global_fit_non_finite_curve_is_unavailable() -> None:
    data = NonlinearRegressionInput(
        table_id=1,
        table_name="test",
        kind="xy",
        columns=[
            NonlinearRegressionColumn(title="X", role="x"),
            NonlinearRegressionColumn(title="Y1", role="y"),
            NonlinearRegressionColumn(title="Y2", role="y"),
        ],
        rows=[["1", "2", "3"], ["2", "4", "5"], ["3", "6", "7"]],
    )
    result = compute_nonlinear_regression(
        data,
        NonlinearRegressionParams(
            equation="custom",
            custom_equation={"expression": "sqrt(-X) + a + b * X", "parameters": ["a", "b"]},
            initial_values={"a": 1.0, "b": 1.0},
            shared_parameters=["b"],
        ),
    )
    assert result.global_fit is not None
    assert result.global_fit.available is False
    assert result.global_fit.note is not None
    assert "could not be evaluated" in result.global_fit.note


def test_custom_equation_model_comparison_and_remaining_rejections() -> None:
    spec = NonlinearModelSpec(
        equation="custom",
        custom_equation=CUSTOM_LINE,
        initial_values={"a": 0.0, "b": 1.0},
    )
    assert spec.fitted_parameter_count == 2
    global_spec = GlobalNonlinearModelSpec(
        equation="custom",
        custom_equation=CUSTOM_LINE,
        shared_parameters=["b"],
        initial_values={"a": 0.0, "b": 1.0},
    )
    assert global_spec.equation == "custom"
    with pytest.raises(ValidationError):
        NonlinearModelSpec(equation="custom")
    with pytest.raises(ValidationError):
        GlobalNonlinearModelSpec(equation="custom", shared_parameters=[])
    comparison = NonlinearParameterComparisonParams(
        equation="custom",
        parameter="b",
        custom_equation=CUSTOM_LINE,
        initial_values={"a": 0.0, "b": 1.0},
    )
    assert comparison.parameter == "b"
