from __future__ import annotations

import pytest
from pydantic import ValidationError

from app.stats.nonlinear_parameter_comparison import compute_nonlinear_parameter_comparison
from app.stats.nonlinear_parameter_comparison_models import (
    NonlinearParameterComparisonColumn,
    NonlinearParameterComparisonInput,
    NonlinearParameterComparisonInputError,
    NonlinearParameterComparisonParams,
)

NOTE = (
    "This t test uses SE_difference = sqrt(SE_A^2 + SE_B^2) and "
    "df = df_A + df_B; it assumes similar residual variance and sample sizes."
)

CUSTOM_LINE = {"expression": "a + b * X", "parameters": ["a", "b"]}


def _rows() -> list[list[str | None]]:
    rows: list[list[str | None]] = []
    for x in range(1, 8):
        y_a = 2.0 + 1.0 * x + (0.08 if x % 2 else -0.08)
        y_b = 2.0 + 2.0 * x + (0.12 if x % 2 else -0.12)
        rows.append([str(x), f"{y_a:.4f}", f"{y_b:.4f}"])
    return rows


def _compute(
    rows: list[list[str | None]] | None = None,
    *,
    equation: str = "linear",
    parameter: str = "Slope",
    **kwargs,
):
    data = NonlinearParameterComparisonInput(
        table_id=1,
        table_name="test",
        kind="xy",
        columns=[
            NonlinearParameterComparisonColumn(title="X", role="x"),
            NonlinearParameterComparisonColumn(title="Control", role="y"),
            NonlinearParameterComparisonColumn(title="Treated", role="y"),
        ],
        rows=rows if rows is not None else _rows(),
    )
    params = NonlinearParameterComparisonParams(equation=equation, parameter=parameter, **kwargs)
    return compute_nonlinear_parameter_comparison(data, params)


def _parameter(fit, name: str):
    return next(p for p in fit.parameters if p.name == name)


def test_compares_two_parameters_in_order() -> None:
    result = _compute()
    assert result.params.equation == "linear"
    assert result.params.parameter == "Slope"
    assert result.params.confidence_level == 0.95
    assert result.params.alpha == 0.05
    assert result.x_column_index == 0
    assert result.x_column_title == "X"
    assert [dataset.title for dataset in result.datasets] == ["Control", "Treated"]
    assert all(dataset.fit.available for dataset in result.datasets)
    first = result.datasets[0].fit
    second = result.datasets[1].fit
    for check in result.checks:
        assert check.name in {
            "Control: residual normality",
            "Control: residual independence",
            "Treated: residual normality",
            "Treated: residual independence",
        }
    comparison = result.comparison
    assert comparison.available is True
    assert comparison.note == NOTE
    estimate_a = _parameter(first, "Slope").estimate
    estimate_b = _parameter(second, "Slope").estimate
    se_a = _parameter(first, "Slope").standard_error
    se_b = _parameter(second, "Slope").standard_error
    assert estimate_a is not None and estimate_b is not None
    assert se_a is not None and se_b is not None
    assert comparison.difference == pytest.approx(estimate_a - estimate_b)
    assert comparison.standard_error_difference == pytest.approx((se_a**2 + se_b**2) ** 0.5)
    assert comparison.df == first.residual_degrees_of_freedom + second.residual_degrees_of_freedom
    assert comparison.t == pytest.approx(
        comparison.difference / comparison.standard_error_difference
    )
    assert comparison.t < -10.0
    assert comparison.p_value is not None and comparison.p_value < 1e-6
    assert comparison.ci_lower is not None and comparison.ci_upper is not None
    assert comparison.ci_lower < comparison.difference < comparison.ci_upper
    assert "Slope" in result.summary
    assert "not available" not in result.summary
    assert result.datasets[0].fit.residual_degrees_of_freedom == 5
    assert result.datasets[1].fit.residual_degrees_of_freedom == 5


def test_swapping_columns_negates_difference() -> None:
    rows = [[row[0], row[2], row[1]] for row in _rows()]
    swapped = _compute(rows)
    original = _compute()
    assert original.comparison.available and swapped.comparison.available
    assert swapped.comparison.difference == pytest.approx(-original.comparison.difference)
    assert swapped.comparison.t == pytest.approx(-original.comparison.t)
    assert swapped.comparison.p_value == pytest.approx(original.comparison.p_value)
    assert swapped.comparison.standard_error_difference == pytest.approx(
        original.comparison.standard_error_difference
    )


def test_identical_columns_have_zero_difference() -> None:
    rows = [[row[0], row[1], row[1]] for row in _rows()]
    result = _compute(rows)
    comparison = result.comparison
    assert comparison.available is True
    assert comparison.difference == pytest.approx(0.0, abs=1e-12)
    assert comparison.t == pytest.approx(0.0, abs=1e-9)
    assert comparison.p_value == pytest.approx(1.0, rel=1e-9)
    assert comparison.ci_lower is not None and comparison.ci_upper is not None
    assert comparison.ci_lower < 0.0 < comparison.ci_upper


def test_confidence_level_changes_only_the_interval() -> None:
    narrow = _compute(confidence_level=0.8)
    wide = _compute(confidence_level=0.99)
    assert narrow.comparison.available and wide.comparison.available
    assert narrow.comparison.difference == pytest.approx(wide.comparison.difference)
    assert narrow.comparison.t == pytest.approx(wide.comparison.t)
    assert narrow.comparison.p_value == pytest.approx(wide.comparison.p_value)
    assert narrow.comparison.df == wide.comparison.df
    assert narrow.comparison.ci_lower is not None and narrow.comparison.ci_upper is not None
    assert wide.comparison.ci_lower is not None and wide.comparison.ci_upper is not None
    assert wide.comparison.ci_lower < narrow.comparison.ci_lower
    assert wide.comparison.ci_upper > narrow.comparison.ci_upper


def test_missing_and_non_numeric_rows_are_counted() -> None:
    rows = _rows()
    rows.append(["", "1.0", "2.0"])
    rows.append(["8", "abc", "10.0"])
    rows.append(["9", "11.0", ""])
    result = _compute(rows)
    control, treated = result.datasets
    assert control.n_pairs == 8
    assert control.missing_pairs == 1
    assert control.non_numeric_pairs == 1
    assert treated.n_pairs == 8
    assert treated.missing_pairs == 2
    assert treated.non_numeric_pairs == 0
    assert control.fit.residual_degrees_of_freedom == 6
    assert treated.fit.residual_degrees_of_freedom == 6
    assert result.comparison.df == 12


def test_fixed_values_and_bounds_apply_to_both_fits() -> None:
    result = _compute(
        parameter="Intercept",
        fixed_values={"Slope": 1.0},
        bounds={"Intercept": {"lower": 0.0, "upper": 10.0}},
    )
    for dataset in result.datasets:
        intercept = _parameter(dataset.fit, "Intercept")
        slope = _parameter(dataset.fit, "Slope")
        assert slope.fixed is True and slope.estimate == pytest.approx(1.0)
        assert intercept.estimate is not None
        assert 0.0 <= intercept.estimate <= 10.0
    assert result.comparison.available is True
    assert result.comparison.df == 12


def test_unavailable_fit_makes_comparison_unavailable() -> None:
    rows = _rows()
    for index in range(2, len(rows)):
        rows[index][2] = None
    result = _compute(rows)
    assert result.datasets[1].fit.available is False
    comparison = result.comparison
    assert comparison.available is False
    assert comparison.difference is None
    assert comparison.t is None
    assert comparison.p_value is None
    assert comparison.ci_lower is None and comparison.ci_upper is None
    assert comparison.note is not None and "unavailable" in comparison.note
    assert "not available" in result.summary


def test_zero_standard_error_makes_comparison_unavailable() -> None:
    perfect_rows = [[str(x), str(2.0 + 1.0 * x), str(2.0 + 2.0 * x)] for x in range(1, 7)]
    result = _compute(perfect_rows)
    assert all(dataset.fit.available for dataset in result.datasets)
    comparison = result.comparison
    assert comparison.available is False
    assert comparison.note is not None
    assert "standard error" in comparison.note
    assert all(value is None for value in (comparison.difference, comparison.t, comparison.p_value))


def test_custom_equation_comparison_uses_custom_parameter() -> None:
    result = _compute(
        equation="custom",
        parameter="b",
        custom_equation=CUSTOM_LINE,
        initial_values={"a": 2.0, "b": 1.0},
    )
    assert result.params.custom_equation is not None
    assert result.params.custom_equation.model_dump() == CUSTOM_LINE
    assert result.params.initial_values == {"a": 2.0, "b": 1.0}
    for dataset in result.datasets:
        fit = dataset.fit
        assert fit.available is True
        assert fit.equation == "custom"
        assert fit.equation_label == "user-defined equation"
        assert fit.formula == "Y = a + b * X"
        assert [parameter.name for parameter in fit.parameters] == ["a", "b"]
    assert result.comparison.available is True
    assert result.comparison.difference == pytest.approx(-1.0, abs=0.05)
    assert "user-defined equation" in result.summary


def test_custom_equation_with_fixed_value_and_bounds() -> None:
    result = _compute(
        equation="custom",
        parameter="b",
        custom_equation=CUSTOM_LINE,
        initial_values={"b": 1.0},
        fixed_values={"a": 2.0},
        bounds={"b": {"lower": 0.5, "upper": 3.0}},
    )
    for dataset in result.datasets:
        fixed = _parameter(dataset.fit, "a")
        slope = _parameter(dataset.fit, "b")
        assert fixed.fixed is True and fixed.estimate == pytest.approx(2.0)
        assert slope.estimate is not None and 0.5 <= slope.estimate <= 3.0
    assert result.comparison.available is True


def test_builtin_initial_values_are_optional() -> None:
    result = _compute(
        equation="linear",
        parameter="Slope",
        initial_values={"Intercept": 2.0, "Slope": 1.0},
    )
    assert result.params.initial_values == {"Intercept": 2.0, "Slope": 1.0}
    assert result.comparison.available is True


def test_custom_equation_validation_rejects_bad_choices() -> None:
    with pytest.raises(ValidationError):
        NonlinearParameterComparisonParams(equation="custom", parameter="a")
    with pytest.raises(ValidationError):
        NonlinearParameterComparisonParams(
            equation="custom", parameter="a", custom_equation=CUSTOM_LINE
        )
    with pytest.raises(ValidationError):
        NonlinearParameterComparisonParams(
            equation="custom",
            parameter="a",
            custom_equation={"expression": "gamma(X) + a", "parameters": ["a"]},
            initial_values={"a": 1.0},
        )
    with pytest.raises(ValidationError):
        NonlinearParameterComparisonParams(
            equation="custom",
            parameter="b",
            custom_equation=CUSTOM_LINE,
            initial_values={"a": 2.0, "b": 1.0},
            fixed_values={"a": 2.0},
        )
    with pytest.raises(ValidationError):
        NonlinearParameterComparisonParams(
            equation="custom",
            parameter="b",
            custom_equation=CUSTOM_LINE,
            initial_values={"a": 2.0, "b": 1.0},
            bounds={"Bad": {"lower": 1.0}},
        )
    with pytest.raises(ValidationError):
        NonlinearParameterComparisonParams(
            equation="linear",
            parameter="Slope",
            custom_equation=CUSTOM_LINE,
        )


def test_custom_non_finite_curve_makes_comparison_unavailable() -> None:
    result = _compute(
        equation="custom",
        parameter="a",
        custom_equation={"expression": "sqrt(-X) + a * X", "parameters": ["a"]},
        initial_values={"a": 1.0},
    )
    assert all(dataset.fit.available is False for dataset in result.datasets)
    assert all(
        dataset.fit.note is not None and "could not be evaluated" in dataset.fit.note
        for dataset in result.datasets
    )
    assert result.comparison.available is False
    assert result.comparison.note is not None and "unavailable" in result.comparison.note


def test_parameter_validation_rejects_bad_choices() -> None:
    with pytest.raises(ValidationError):
        NonlinearParameterComparisonParams(equation="linear", parameter="Rate")
    with pytest.raises(ValidationError):
        NonlinearParameterComparisonParams(
            equation="linear", parameter="Slope", fixed_values={"Slope": 1.0}
        )
    with pytest.raises(ValidationError):
        NonlinearParameterComparisonParams(
            equation="linear", parameter="Slope", fixed_values={"Rate": 1.0}
        )
    with pytest.raises(ValidationError):
        NonlinearParameterComparisonParams(
            equation="linear",
            parameter="Slope",
            bounds={"Slope": {"lower": 2.0, "upper": 1.0}},
        )


def test_input_validation_requires_one_x_and_two_y_columns() -> None:
    base = {
        "table_id": 1,
        "table_name": "test",
        "rows": [],
    }
    params = NonlinearParameterComparisonParams(equation="linear", parameter="Slope")
    with pytest.raises(NonlinearParameterComparisonInputError):
        compute_nonlinear_parameter_comparison(
            NonlinearParameterComparisonInput(
                **base,
                kind="column",
                columns=[
                    NonlinearParameterComparisonColumn(title="X", role="x"),
                    NonlinearParameterComparisonColumn(title="A", role="y"),
                    NonlinearParameterComparisonColumn(title="B", role="y"),
                ],
            ),
            params,
        )
    with pytest.raises(NonlinearParameterComparisonInputError):
        compute_nonlinear_parameter_comparison(
            NonlinearParameterComparisonInput(
                **base,
                kind="xy",
                columns=[
                    NonlinearParameterComparisonColumn(title="A", role="y"),
                    NonlinearParameterComparisonColumn(title="B", role="y"),
                ],
            ),
            params,
        )
    with pytest.raises(NonlinearParameterComparisonInputError):
        compute_nonlinear_parameter_comparison(
            NonlinearParameterComparisonInput(
                **base,
                kind="xy",
                columns=[
                    NonlinearParameterComparisonColumn(title="X", role="x"),
                    NonlinearParameterComparisonColumn(title="A", role="y"),
                ],
            ),
            params,
        )
    with pytest.raises(NonlinearParameterComparisonInputError):
        compute_nonlinear_parameter_comparison(
            NonlinearParameterComparisonInput(
                **base,
                kind="xy",
                columns=[
                    NonlinearParameterComparisonColumn(title="X1", role="x"),
                    NonlinearParameterComparisonColumn(title="X2", role="x"),
                    NonlinearParameterComparisonColumn(title="A", role="y"),
                    NonlinearParameterComparisonColumn(title="B", role="y"),
                ],
            ),
            params,
        )
