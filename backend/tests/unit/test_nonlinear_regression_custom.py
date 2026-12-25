from __future__ import annotations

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
    with pytest.raises(ValidationError):
        NonlinearRegressionParams(
            equation="custom",
            custom_equation=CUSTOM_LINE,
            initial_values={"a": 0.0, "b": 1.0},
            ci_method="profile",
        )
    with pytest.raises(ValidationError):
        NonlinearRegressionParams(
            equation="custom",
            custom_equation=CUSTOM_LINE,
            initial_values={"a": 0.0, "b": 1.0},
            robust_method="rout",
        )
    with pytest.raises(ValidationError):
        NonlinearRegressionParams(
            equation="custom",
            custom_equation=CUSTOM_LINE,
            initial_values={"a": 0.0, "b": 1.0},
            interpolation_y=[2.0],
        )
    with pytest.raises(ValidationError):
        NonlinearRegressionParams(
            equation="custom",
            custom_equation=CUSTOM_LINE,
            initial_values={"a": 0.0, "b": 1.0},
            shared_parameters=["b"],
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


def test_custom_equation_rejected_in_global_and_comparison_models() -> None:
    with pytest.raises(ValidationError):
        NonlinearModelSpec(equation="custom")
    with pytest.raises(ValidationError):
        GlobalNonlinearModelSpec(equation="custom", shared_parameters=[])
    with pytest.raises(ValidationError):
        NonlinearParameterComparisonParams(equation="custom", parameter="a")
