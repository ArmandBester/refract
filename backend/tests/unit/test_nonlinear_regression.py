from __future__ import annotations

import json
import math

import numpy as np
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from pydantic import ValidationError

from app.stats.nonlinear_regression import compute_nonlinear_regression
from app.stats.nonlinear_regression_covariance import jacobian_covariance
from app.stats.nonlinear_regression_equations import (
    EQUATION_KEYS,
    EQUATIONS,
    default_initial_values,
    evaluate_equation,
)
from app.stats.nonlinear_regression_models import (
    NonlinearRegressionInput,
    NonlinearRegressionInputError,
    NonlinearRegressionParams,
    NonlinearRegressionResult,
)


def make_input(
    rows: list[list[str | None]],
    *,
    kind: str = "xy",
    x_title: str = "X",
    y_titles: list[str] | None = None,
) -> NonlinearRegressionInput:
    columns = [{"title": x_title, "role": "x"}]
    columns.extend({"title": title, "role": "y"} for title in (y_titles or ["Y"]))
    return NonlinearRegressionInput(
        table_id=1,
        table_name="Test",
        kind=kind,
        columns=columns,
        rows=rows,
    )


def compute(rows: list[list[str | None]], **params: object) -> NonlinearRegressionResult:
    return compute_nonlinear_regression(
        make_input(rows),
        NonlinearRegressionParams(**params),  # type: ignore[arg-type]
    )


def test_all_equations_recover_clean_parameters_with_auto_starts() -> None:
    cases: dict[str, tuple[list[list[str | None]], dict[str, float]]] = {
        "linear": (
            [[str(x), str(2.0 + 3.0 * x)] for x in range(1, 7)],
            {"Intercept": 2.0, "Slope": 3.0},
        ),
        "exponential_growth": (
            [[str(x), str(1.5 * math.exp(0.4 * x))] for x in range(0, 7)],
            {"Y0": 1.5, "k": 0.4},
        ),
        "one_phase_decay": (
            [[str(x), str(2.0 + 8.0 * math.exp(-0.5 * x))] for x in range(0, 9)],
            {"Plateau": 2.0, "Span": 8.0, "k": 0.5},
        ),
        "michaelis_menten": (
            [[str(x), str(100.0 * x / (5.0 + x))] for x in [1, 2, 4, 8, 16, 32, 64]],
            {"Vmax": 100.0, "Km": 5.0},
        ),
        "four_parameter_logistic": (
            [
                [str(x / 2), str(10.0 + 90.0 / (1.0 + 10.0 ** (-(x / 2) * 1.2)))]
                for x in range(-4, 5)
            ],
            {"Bottom": 10.0, "Top": 100.0, "LogEC50": 0.0, "HillSlope": 1.2},
        ),
        "gaussian": (
            [
                [str(x), str(2.0 + 8.0 * math.exp(-0.5 * ((x - 1.0) / 2.0) ** 2))]
                for x in range(-4, 7)
            ],
            {"Baseline": 2.0, "Amplitude": 8.0, "Mean": 1.0, "SD": 2.0},
        ),
        "two_phase_decay": (
            [
                [
                    str(x / 2),
                    str(1.5 + 5.0 * math.exp(-1.0 * (x / 2)) + 3.0 * math.exp(-0.2 * (x / 2))),
                ]
                for x in range(0, 13)
            ],
            {"Plateau": 1.5, "Span1": 5.0, "k1": 1.0, "Span2": 3.0, "k2": 0.2},
        ),
        "three_parameter_logistic": (
            [
                [str(x / 2), str(100.0 / (1.0 + 10.0 ** ((0.0 - x / 2) * 1.2)))]
                for x in range(-4, 5)
            ],
            {"Top": 100.0, "LogEC50": 0.0, "HillSlope": 1.2},
        ),
        "logistic_growth": (
            [
                [
                    str(x / 2),
                    str(2.0 + 8.0 / (1.0 + math.exp(-0.8 * (x / 2 - 3.0)))),
                ]
                for x in range(0, 13)
            ],
            {"Bottom": 2.0, "Top": 10.0, "k": 0.8, "X0": 3.0},
        ),
        "gompertz": (
            [
                [
                    str(x / 2),
                    str(1.0 + 9.0 * math.exp(-math.exp(-0.6 * (x / 2 - 4.0)))),
                ]
                for x in range(0, 17)
            ],
            {"Bottom": 1.0, "Top": 10.0, "k": 0.6, "X0": 4.0},
        ),
        "hill": (
            [
                [str(x), str(50.0 * x**1.5 / (4.0**1.5 + x**1.5))]
                for x in [0.5, 1, 2, 4, 8, 16, 32, 64]
            ],
            {"Vmax": 50.0, "Kh": 4.0, "h": 1.5},
        ),
        "one_site_binding": (
            [[str(x), str(80.0 * x / (6.0 + x))] for x in [1, 2, 4, 8, 16, 32, 64]],
            {"Bmax": 80.0, "Kd": 6.0},
        ),
        "power": (
            [[str(x), str(2.5 * x**1.7)] for x in [1, 2, 3, 4, 5, 6, 8, 10]],
            {"a": 2.5, "b": 1.7},
        ),
        "logarithmic": (
            [[str(x), str(3.0 + 2.5 * math.log(x))] for x in [0.5, 1, 1.5, 2, 3, 4, 6, 8, 10]],
            {"a": 3.0, "b": 2.5},
        ),
        "quadratic": (
            [[str(x / 2), str(1.5 - 0.8 * (x / 2) + 0.35 * (x / 2) ** 2)] for x in range(-6, 9)],
            {"a": 1.5, "b": -0.8, "c": 0.35},
        ),
        "exponential_decay": (
            [[str(x / 2), str(5.0 * math.exp(-0.6 * (x / 2)))] for x in range(0, 13)],
            {"Y0": 5.0, "k": 0.6},
        ),
        "weibull": (
            [[str(x / 2), str(12.0 * math.exp(-(((x / 2) / 4.0) ** 2)))] for x in range(0, 17)],
            {"Span": 12.0, "Scale": 4.0, "Shape": 2.0},
        ),
        "inhibitor_dose_response": (
            [[str(x), str(10.0 + 80.0 / (1.0 + x / 4.0))] for x in [0, 1, 2, 4, 8, 16, 32]],
            {"Bottom": 10.0, "Top": 90.0, "IC50": 4.0},
        ),
        "inverse_x": (
            [[str(x), str(2.0 + 10.0 / x)] for x in [1, 2, 3, 4, 5, 6, 8, 10, 12, 16]],
            {"a": 2.0, "b": 10.0},
        ),
        "sine_wave": (
            [
                [str(i * math.pi / 6), str(4.0 + 3.0 * math.sin(i * math.pi / 6 + 0.5))]
                for i in range(13)
            ],
            {"Baseline": 4.0, "Amplitude": 3.0, "Frequency": 1.0, "Phase": 0.5},
        ),
    }
    assert set(cases) == set(EQUATION_KEYS)
    for equation, (rows, truth) in cases.items():
        result = compute(rows, equation=equation)
        fit = result.y_results[0].fit
        assert fit.available, equation
        assert fit.equation == equation
        assert fit.equation_label == EQUATIONS[equation].label
        assert fit.parameter_count == len(EQUATIONS[equation].parameters)
        assert fit.residual_degrees_of_freedom == len(rows) - fit.parameter_count
        assert fit.r_squared == pytest.approx(1.0, abs=1e-8)
        assert fit.residual_standard_error == pytest.approx(0.0, abs=1e-5)
        assert [param.name for param in fit.parameters] == list(truth)
        for param in fit.parameters:
            assert param.estimate == pytest.approx(truth[param.name], rel=1e-4, abs=1e-5)
        assert set(fit.initial_values) == set(truth)
        assert len(fit.curve) == 100
        assert all(math.isfinite(point.y) for point in fit.curve)
        assert "R squared" in result.summary


def test_explicit_initial_values_are_echoed_and_validated() -> None:
    rows = [[str(x), str(2.0 + 3.0 * x)] for x in range(1, 7)]
    starts = {"Intercept": 0.0, "Slope": 1.0}
    result = compute(rows, equation="linear", initial_values=starts)
    assert result.params.initial_values == starts
    assert result.y_results[0].fit.initial_values == starts
    assert result.y_results[0].fit.available is True

    with pytest.raises(ValidationError, match="name every free parameter"):
        NonlinearRegressionParams(equation="linear", initial_values={"Intercept": 0.0})
    with pytest.raises(ValidationError, match="finite"):
        NonlinearRegressionParams(
            equation="linear",
            initial_values={"Intercept": float("inf"), "Slope": 1.0},
        )


def test_missing_and_non_numeric_pairs_are_counted_per_y() -> None:
    inp = NonlinearRegressionInput(
        table_id=1,
        table_name="Test",
        kind="xy",
        columns=[
            {"title": "X", "role": "x"},
            {"title": "Y1", "role": "y"},
            {"title": "Y2", "role": "y"},
        ],
        rows=[
            ["1", "2", "5"],
            ["", "2", "5"],
            ["2", "x", "5"],
            ["3", "4", ""],
            ["4", "6", "bad"],
            ["5", "8", "10"],
            ["6", "10", "12"],
        ],
    )
    result = compute_nonlinear_regression(inp, NonlinearRegressionParams(equation="linear"))
    y1, y2 = result.y_results
    assert y1.n_pairs == 5
    assert y1.missing_pairs == 1
    assert y1.non_numeric_pairs == 1
    assert y2.n_pairs == 4
    assert y2.missing_pairs == 2
    assert y2.non_numeric_pairs == 1
    assert y1.fit.available is True
    assert y2.fit.available is True


def test_safe_failures_return_notes_not_exceptions() -> None:
    too_few = compute(
        [["1", "2"], ["2", "3"], ["3", "4"], ["4", "5"]],
        equation="gaussian",
    )
    fit = too_few.y_results[0].fit
    assert fit.available is False
    assert fit.note is not None and "At least 5 paired observations" in fit.note
    assert fit.parameters == []
    assert "not available" in too_few.summary

    zero_x = compute(
        [["1", "2"], ["1", "3"], ["1", "4"], ["1", "5"], ["1", "6"]],
        equation="linear",
    )
    zero_fit = zero_x.y_results[0].fit
    assert zero_fit.available is False
    assert zero_fit.note is not None and "zero variance" in zero_fit.note

    extreme = compute(
        [
            ["1e300", "1e300"],
            ["-1e300", "-1e300"],
            ["5e299", "5e299"],
            ["2e299", "2e299"],
            ["3e299", "3e299"],
        ],
        equation="exponential_growth",
    )
    json.dumps(extreme.model_dump(), allow_nan=False)


def test_alpha_and_confidence_level_are_echoed_and_used() -> None:
    rows = [[str(x), str(2.0 + 3.0 * x + (0.1 if x % 2 else -0.1))] for x in range(1, 10)]
    low = compute(rows, equation="linear", alpha=0.05, confidence_level=0.8)
    high = compute(rows, equation="linear", alpha=0.5, confidence_level=0.99)
    assert low.params.equation == "linear"
    assert low.params.alpha == 0.05
    assert high.params.alpha == 0.5
    assert low.params.confidence_level == 0.8
    assert high.params.confidence_level == 0.99
    assert {check.name for check in low.checks} == {
        "Y: residual normality",
        "Y: residual independence",
        "Y: ROUT outliers",
    }
    assert all(
        "alpha = 0.5" in check.detail for check in high.checks if check.name != "Y: ROUT outliers"
    )
    narrow = low.y_results[0].fit.parameters[0]
    wide = high.y_results[0].fit.parameters[0]
    assert narrow.estimate == pytest.approx(wide.estimate)
    assert (wide.ci_upper or 0) - (wide.ci_lower or 0) > (
        (narrow.ci_upper or 0) - (narrow.ci_lower or 0)
    )


def test_rejects_wrong_table_roles_and_x_counts() -> None:
    with pytest.raises(NonlinearRegressionInputError, match="XY tables"):
        compute_nonlinear_regression(
            make_input([["1", "2"]], kind="column"),
            NonlinearRegressionParams(),
        )
    with pytest.raises(NonlinearRegressionInputError, match="only allow x and y"):
        compute_nonlinear_regression(
            NonlinearRegressionInput(
                table_id=1,
                table_name="Bad",
                kind="xy",
                columns=[{"title": "A", "role": "value"}],
                rows=[["1"]],
            ),
            NonlinearRegressionParams(),
        )
    with pytest.raises(NonlinearRegressionInputError, match="exactly one X"):
        compute_nonlinear_regression(
            NonlinearRegressionInput(
                table_id=1,
                table_name="Bad",
                kind="xy",
                columns=[
                    {"title": "X1", "role": "x"},
                    {"title": "X2", "role": "x"},
                    {"title": "Y", "role": "y"},
                ],
                rows=[["1", "2", "3"]],
            ),
            NonlinearRegressionParams(),
        )
    with pytest.raises(NonlinearRegressionInputError, match="at least one Y"):
        compute_nonlinear_regression(
            NonlinearRegressionInput(
                table_id=1,
                table_name="Bad",
                kind="xy",
                columns=[{"title": "X", "role": "x"}],
                rows=[["1"]],
            ),
            NonlinearRegressionParams(),
        )


def test_default_params_are_echoed_and_json_safe() -> None:
    rows = [[str(x), str(2.0 + 8.0 * math.exp(-0.5 * x))] for x in range(0, 9)]
    result = compute_nonlinear_regression(make_input(rows), NonlinearRegressionParams())
    assert result.params == NonlinearRegressionParams()
    assert result.params.equation == "one_phase_decay"
    assert result.params.confidence_level == 0.95
    assert result.params.alpha == 0.05
    json.dumps(result.model_dump(), allow_nan=False)


FLOATS = st.floats(
    min_value=-20,
    max_value=20,
    allow_nan=False,
    allow_infinity=False,
    allow_subnormal=False,
)


@settings(max_examples=15, deadline=None)
@given(
    values=st.lists(FLOATS, min_size=5, max_size=10),
    second=st.lists(FLOATS, min_size=5, max_size=10),
)
def test_outputs_stay_json_safe_and_row_order_does_not_change_fit(
    values: list[float], second: list[float]
) -> None:
    size = min(len(values), len(second))
    rows = [[str(i + 1), str(second[i])] for i in range(size)]
    forward = compute(rows, equation="linear").y_results[0]
    backward = compute(list(reversed(rows)), equation="linear").y_results[0]
    json.dumps(forward.model_dump(), allow_nan=False)
    if not (forward.fit.available and backward.fit.available):
        return
    assert forward.fit.r_squared == pytest.approx(backward.fit.r_squared, rel=1e-6, abs=1e-8)
    for got, want in zip(forward.fit.parameters, backward.fit.parameters, strict=True):
        assert got.estimate == pytest.approx(want.estimate, rel=1e-6, abs=1e-6)


def test_fixed_parameters_are_held_and_excluded_from_fit_counts() -> None:
    rows = [[str(x), str(2.0 + 8.0 * math.exp(-0.5 * x))] for x in range(0, 9)]
    result = compute(
        rows,
        equation="one_phase_decay",
        fixed_values={"Plateau": 2.0},
        initial_values={"Span": 8.0, "k": 0.5},
    )
    fit = result.y_results[0].fit
    assert fit.available is True
    assert fit.parameter_count == 3
    assert fit.fitted_parameter_count == 2
    assert fit.residual_degrees_of_freedom == len(rows) - 2
    assert fit.initial_values == {"Plateau": 2.0, "Span": 8.0, "k": 0.5}
    fixed_param = fit.parameters[0]
    assert fixed_param.name == "Plateau"
    assert fixed_param.fixed is True
    assert fixed_param.estimate == 2.0
    assert fixed_param.standard_error is None
    assert fixed_param.t is None
    assert fixed_param.p_value is None
    assert fixed_param.ci_lower is None
    assert fixed_param.ci_upper is None
    truth = {"Span": 8.0, "k": 0.5}
    for parameter in fit.parameters[1:]:
        assert parameter.fixed is False
        assert parameter.estimate == pytest.approx(truth[parameter.name], rel=1e-5)
        assert parameter.standard_error is not None


def test_all_fixed_parameters_skip_optimization() -> None:
    rows = [[str(x), str(2.0 + 3.0 * x)] for x in range(1, 7)]
    result = compute(
        rows,
        equation="linear",
        fixed_values={"Intercept": 2.0, "Slope": 3.0},
    )
    fit = result.y_results[0].fit
    assert fit.available is True
    assert fit.parameter_count == 2
    assert fit.fitted_parameter_count == 0
    assert fit.residual_degrees_of_freedom == len(rows)
    assert fit.r_squared == pytest.approx(1.0)
    assert fit.residual_standard_error == pytest.approx(0.0)
    assert fit.note is not None and "All parameters are fixed" in fit.note
    assert all(parameter.fixed for parameter in fit.parameters)
    assert all(parameter.standard_error is None for parameter in fit.parameters)
    assert all(parameter.t is None for parameter in fit.parameters)
    assert all(parameter.p_value is None for parameter in fit.parameters)
    assert all(parameter.ci_lower is None for parameter in fit.parameters)
    assert len(fit.curve) == 100
    assert fit.confidence_band == []
    assert fit.prediction_band == []
    assert fit.note is not None and "Confidence bands are not available" in fit.note
    assert "Prediction bands are not available" in fit.note
    assert len(fit.residual_points) == len(rows)
    assert all(point.standardized_residual == 0.0 for point in fit.residual_points)


def test_confidence_band_and_residual_points_for_separate_fit() -> None:
    rows = [
        ["1", "2.1"],
        ["2", "3.9"],
        ["3", "6.2"],
        ["4", "7.8"],
        ["5", "10.1"],
        ["6", "12.2"],
    ]
    narrow = compute(rows, equation="linear", confidence_level=0.8).y_results[0].fit
    wide = compute(rows, equation="linear", confidence_level=0.99).y_results[0].fit
    assert narrow.available and wide.available
    assert len(wide.confidence_band) == len(wide.curve) == 100
    assert len(wide.prediction_band) == len(wide.curve) == 100
    for point, prediction, curve_point in zip(
        wide.confidence_band, wide.prediction_band, wide.curve, strict=True
    ):
        assert point.x == pytest.approx(curve_point.x)
        assert prediction.x == pytest.approx(curve_point.x)
        assert point.lower < curve_point.y < point.upper
        assert prediction.lower < curve_point.y < prediction.upper
        assert prediction.lower < point.lower and point.upper < prediction.upper
    mid = len(wide.confidence_band) // 2
    narrow_width = narrow.confidence_band[mid].upper - narrow.confidence_band[mid].lower
    wide_width = wide.confidence_band[mid].upper - wide.confidence_band[mid].lower
    assert wide_width > narrow_width > 0.0
    narrow_prediction = narrow.prediction_band[mid]
    wide_prediction = wide.prediction_band[mid]
    assert wide_prediction.upper - wide_prediction.lower > (
        narrow_prediction.upper - narrow_prediction.lower
    )

    result = compute(rows, equation="linear")
    fit = result.y_results[0].fit
    assert fit.residual_standard_error is not None
    assert len(fit.residual_points) == len(rows)
    residuals = result.y_results[0].diagnostics.residuals
    for row, point, residual in zip(rows, fit.residual_points, residuals, strict=True):
        assert point.residual == pytest.approx(residual)
        assert point.fitted + point.residual == pytest.approx(float(row[1] or 0.0))
        assert point.standardized_residual == pytest.approx(residual / fit.residual_standard_error)
    assert [point.x for point in fit.residual_points] == [1.0, 2.0, 3.0, 4.0, 5.0, 6.0]


def test_poorly_determined_fit_omits_confidence_band_with_note() -> None:
    rows = [[str(x), "5"] for x in range(1, 6)]
    result = compute(rows, equation="gaussian")
    fit = result.y_results[0].fit
    assert fit.available is True
    assert fit.confidence_band == []
    assert fit.prediction_band == []
    assert fit.note is not None
    assert "poorly determined" in fit.note
    assert "Confidence bands are not available" in fit.note
    assert "Prediction bands are not available" in fit.note
    assert len(fit.residual_points) == len(rows)
    assert all(point.standardized_residual is not None for point in fit.residual_points)


def test_interpolation_finds_roots_and_delta_method_intervals() -> None:
    rows = [
        ["1", "2.1"],
        ["2", "3.9"],
        ["3", "6.2"],
        ["4", "7.8"],
        ["5", "10.1"],
        ["6", "12.2"],
    ]
    targets = [7.0, 100.0, -100.0]
    result = compute(rows, equation="linear", interpolation_y=targets)
    assert result.params.interpolation_y == targets
    fit = result.y_results[0].fit
    assert fit.available is True
    assert len(fit.interpolations) == 1
    point = fit.interpolations[0]
    intercept = fit.parameters[0].estimate
    slope = fit.parameters[1].estimate
    assert point.target_y == pytest.approx(7.0)
    assert point.x == pytest.approx((7.0 - intercept) / slope, rel=1e-5, abs=1e-6)
    assert point.ci_lower is not None and point.ci_upper is not None
    assert point.ci_lower < point.x < point.ci_upper
    json.dumps(result.model_dump(), allow_nan=False)

    no_targets = compute(rows, equation="linear")
    assert no_targets.params.interpolation_y is None
    assert no_targets.y_results[0].fit.interpolations == []


def test_interpolation_returns_multiple_roots_sorted() -> None:
    rows = [
        [str(x), str(2.0 + 8.0 * math.exp(-0.5 * ((x - 1.0) / 2.0) ** 2))] for x in range(-4, 7)
    ]
    result = compute(rows, equation="gaussian", interpolation_y=[6.0])
    fit = result.y_results[0].fit
    assert fit.available is True
    assert len(fit.interpolations) == 2
    roots = [point.x for point in fit.interpolations]
    assert roots == sorted(roots)
    offset = 2.0 * math.sqrt(2.0 * math.log(2.0))
    assert roots[0] == pytest.approx(1.0 - offset, rel=1e-3, abs=1e-3)
    assert roots[1] == pytest.approx(1.0 + offset, rel=1e-3, abs=1e-3)
    assert all(point.target_y == 6.0 for point in fit.interpolations)
    json.dumps(result.model_dump(), allow_nan=False)


def test_interpolation_without_covariance_omits_interval() -> None:
    rows = [[str(x), str(2.0 + 3.0 * x)] for x in range(1, 7)]
    result = compute(
        rows,
        equation="linear",
        fixed_values={"Intercept": 2.0, "Slope": 3.0},
        interpolation_y=[10.0],
    )
    fit = result.y_results[0].fit
    assert fit.available is True
    assert len(fit.interpolations) == 1
    point = fit.interpolations[0]
    assert point.x == pytest.approx((10.0 - 2.0) / 3.0, rel=1e-6)
    assert point.ci_lower is None
    assert point.ci_upper is None


def test_interpolation_targets_are_validated() -> None:
    with pytest.raises(ValidationError, match="at most 20"):
        NonlinearRegressionParams(equation="linear", interpolation_y=[1.0] * 21)
    with pytest.raises(ValidationError, match="finite"):
        NonlinearRegressionParams(equation="linear", interpolation_y=[float("inf")])
    with pytest.raises(ValidationError, match="finite"):
        NonlinearRegressionParams(equation="linear", interpolation_y=[float("nan")])


def test_r_squared_is_clamped_to_zero_for_rounding_noise() -> None:
    rows = [["0", "1e-12"], ["1", "1.5"], ["2", "0.0"]]
    fit = compute(rows, equation="linear").y_results[0].fit
    assert fit.available is True
    assert fit.r_squared == 0.0


def near_collinear_two_phase_rows() -> list[list[str | None]]:
    xs = np.linspace(0.0, 10.0, 12)
    ys = 1.0 + 5.0 * np.exp(-0.5 * xs) + 3.0 * np.exp(-(0.5 + 1e-7) * xs)
    return [[repr(float(x)), repr(float(y))] for x, y in zip(xs, ys, strict=True)]


def test_near_collinear_fit_keeps_finite_standard_errors() -> None:
    result = compute(
        near_collinear_two_phase_rows(),
        equation="two_phase_decay",
        initial_values={
            "Plateau": 1.0,
            "Span1": 5.0,
            "k1": 0.499,
            "Span2": 3.0,
            "k2": 0.500001,
        },
    )
    fit = result.y_results[0].fit
    assert fit.available is True
    assert fit.residual_standard_error is not None
    assert math.isfinite(fit.residual_standard_error)
    assert fit.residual_standard_error > 0.0
    for parameter in fit.parameters:
        assert parameter.standard_error is not None
        assert math.isfinite(parameter.standard_error)
        assert parameter.standard_error > 0.0
    assert len(fit.confidence_band) == 100
    assert len(fit.prediction_band) == 100
    json.dumps(result.model_dump(), allow_nan=False)


def test_jacobian_covariance_rank_tolerance_boundary() -> None:
    tolerance = max(4, 2) * float(np.finfo(float).eps)
    accepted = np.zeros((4, 2), dtype=float)
    accepted[0, 0] = 1.0
    accepted[1, 1] = 4.0 * tolerance
    covariance = jacobian_covariance(accepted, 1.0)
    assert covariance is not None
    assert bool(np.all(np.isfinite(covariance)))
    assert covariance[0, 0] == pytest.approx(1.0)
    assert covariance[1, 1] > 0.0

    rejected = accepted.copy()
    rejected[1, 1] = tolerance
    assert jacobian_covariance(rejected, 1.0) is None
    assert jacobian_covariance(accepted, -1.0) is None


def test_weighted_fit_uses_weights_and_echoes_choice() -> None:
    ys = [2.1, 3.9, 6.2, 7.8, 10.1, 12.2]
    rows = [[str(index + 1), str(y)] for index, y in enumerate(ys)]
    result = compute(
        rows,
        equation="linear",
        weight_by="inverse_y_squared",
        interpolation_y=[10.0],
    )
    assert result.params.weight_by == "inverse_y_squared"
    fit = result.y_results[0].fit
    assert fit.available is True
    assert result.y_results[0].weighted_out_pairs == 0
    assert result.y_results[0].n_pairs == len(rows)
    assert fit.n == len(rows)
    assert len(fit.confidence_band) == 100
    assert fit.prediction_band == []
    assert (
        fit.note is not None and "Prediction bands are not available for weighted fits" in fit.note
    )

    xs = np.arange(1.0, len(rows) + 1.0)
    values = np.asarray(ys, dtype=float)
    weights = 1.0 / values**2
    design = np.column_stack([np.ones_like(xs), xs])
    normal = design.T @ (weights[:, None] * design)
    beta = np.linalg.solve(normal, design.T @ (weights * values))
    predicted = design @ beta
    raw_residuals = values - predicted
    weighted_residuals = np.sqrt(weights) * raw_residuals
    rss = float(np.sum(weights * raw_residuals**2))
    residual_se = math.sqrt(rss / (len(rows) - 2))
    weighted_mean = float(np.sum(weights * values) / np.sum(weights))
    tss = float(np.sum(weights * (values - weighted_mean) ** 2))

    assert fit.parameters[0].estimate == pytest.approx(beta[0], rel=1e-5, abs=1e-6)
    assert fit.parameters[1].estimate == pytest.approx(beta[1], rel=1e-5, abs=1e-6)
    assert fit.residual_standard_error == pytest.approx(residual_se, rel=1e-5)
    assert fit.r_squared == pytest.approx(1.0 - rss / tss, rel=1e-5)
    diagnostics = result.y_results[0].diagnostics
    assert diagnostics.residuals == pytest.approx(
        [float(value) for value in weighted_residuals], rel=1e-5, abs=1e-7
    )
    for point, raw, weighted in zip(
        fit.residual_points, raw_residuals, weighted_residuals, strict=True
    ):
        assert point.residual == pytest.approx(float(raw), abs=1e-6)
        assert point.standardized_residual == pytest.approx(
            float(weighted) / residual_se, rel=1e-5, abs=1e-7
        )
    assert len(fit.interpolations) == 1
    assert fit.interpolations[0].ci_lower is not None

    unweighted = compute(rows, equation="linear", weight_by="none").y_results[0].fit
    default = compute(rows, equation="linear").y_results[0].fit
    assert unweighted.parameters == default.parameters
    assert unweighted.parameters[1].estimate != pytest.approx(fit.parameters[1].estimate, rel=1e-4)
    json.dumps(result.model_dump(), allow_nan=False)


def test_weighted_invalid_rows_are_excluded_and_counted() -> None:
    rows = [[str(x), str(10.0 - 1.5 * x)] for x in range(6)]
    result = compute(rows, equation="linear", weight_by="inverse_x_squared")
    y_result = result.y_results[0]
    assert y_result.n_pairs == 6
    assert y_result.weighted_out_pairs == 1
    assert y_result.fit.available is True
    assert y_result.fit.n == 5
    assert len(y_result.fit.residual_points) == 5
    assert len(y_result.diagnostics.residuals) == 5
    assert y_result.fit.note is not None
    assert "excluded" in y_result.fit.note

    negative = [[str(x), str(y)] for x, y in enumerate([-1.0, 2.0, 3.0, 4.0, 5.0, 6.0], start=1)]
    inverse_y = compute(negative, equation="linear", weight_by="inverse_y").y_results[0]
    assert inverse_y.weighted_out_pairs == 1
    assert inverse_y.fit.n == 5
    assert inverse_y.fit.note is not None
    assert "excluded" in inverse_y.fit.note

    all_invalid = compute(
        [[str(x), str(-float(x))] for x in range(1, 6)],
        equation="linear",
        weight_by="inverse_y_squared",
    ).y_results[0]
    assert all_invalid.weighted_out_pairs == 5
    assert all_invalid.fit.available is False
    assert all_invalid.fit.note is not None
    assert "excluded" in all_invalid.fit.note


def test_weight_choice_validation() -> None:
    with pytest.raises(ValidationError):
        NonlinearRegressionParams(equation="linear", weight_by="bad")  # type: ignore[arg-type]


def test_fixed_and_bound_validation_errors() -> None:
    with pytest.raises(ValidationError, match="Unknown fixed parameter"):
        NonlinearRegressionParams(equation="linear", fixed_values={"Bad": 1.0})
    with pytest.raises(ValidationError, match="Unknown bound parameter"):
        NonlinearRegressionParams(equation="linear", bounds={"Bad": {"lower": 1.0}})
    with pytest.raises(ValidationError, match="finite"):
        NonlinearRegressionParams(equation="linear", fixed_values={"Slope": float("inf")})
    with pytest.raises(ValidationError, match="finite"):
        NonlinearRegressionParams(
            equation="linear",
            bounds={"Slope": {"lower": float("inf")}},
        )
    with pytest.raises(ValidationError, match="lower bound must be less"):
        NonlinearRegressionParams(
            equation="linear",
            bounds={"Slope": {"lower": 2.0, "upper": 2.0}},
        )
    with pytest.raises(ValidationError, match="cannot be set for fixed"):
        NonlinearRegressionParams(
            equation="linear",
            fixed_values={"Slope": 2.0},
            bounds={"Slope": {"lower": 1.0}},
        )
    with pytest.raises(ValidationError, match="free parameter"):
        NonlinearRegressionParams(
            equation="linear",
            fixed_values={"Slope": 2.0},
            initial_values={"Intercept": 0.0, "Slope": 2.0},
        )
    with pytest.raises(ValidationError, match="within"):
        NonlinearRegressionParams(
            equation="linear",
            bounds={"Slope": {"lower": 1.0, "upper": 2.0}},
            initial_values={"Intercept": 0.0, "Slope": 3.0},
        )


def test_bounds_keep_wald_se_and_note_active_bound() -> None:
    rows = [[str(x), str(2.0 + 3.0 * x + (0.1 if x % 2 else -0.1))] for x in range(1, 10)]
    unbounded = (
        compute(
            rows,
            equation="linear",
            initial_values={"Intercept": 0.0, "Slope": 1.0},
        )
        .y_results[0]
        .fit
    )
    interior = (
        compute(
            rows,
            equation="linear",
            initial_values={"Intercept": 0.0, "Slope": 1.0},
            bounds={"Slope": {"lower": 1.0, "upper": 5.0}},
        )
        .y_results[0]
        .fit
    )
    assert interior.available is True
    for got, want in zip(interior.parameters, unbounded.parameters, strict=True):
        assert got.estimate == pytest.approx(want.estimate, rel=1e-5, abs=1e-6)
    assert interior.note is None

    active = (
        compute(
            rows,
            equation="linear",
            initial_values={"Intercept": 0.0, "Slope": 11.0},
            bounds={"Slope": {"lower": 10.0}},
        )
        .y_results[0]
        .fit
    )
    assert active.available is True
    slope = active.parameters[1]
    assert slope.estimate == pytest.approx(10.0, abs=1e-5)
    assert slope.fixed is False
    assert slope.standard_error is not None and slope.standard_error > 0.0
    assert slope.ci_lower is not None and slope.ci_upper is not None
    assert active.note is not None
    assert "lower bound" in active.note
    assert "standard error" in active.note


def test_automatic_start_outside_bounds_is_a_safe_failure() -> None:
    rows = [[str(x), str(2.0 + 3.0 * x)] for x in range(1, 7)]
    result = compute(rows, equation="linear", bounds={"Slope": {"upper": 1.0}})
    fit = result.y_results[0].fit
    assert fit.available is False
    assert fit.note is not None
    assert "outside the parameter bounds" in fit.note
    assert "not available" in result.summary


@settings(max_examples=15, deadline=None)
@given(
    values=st.lists(FLOATS, min_size=3, max_size=10),
    slope=st.floats(
        min_value=-10,
        max_value=10,
        allow_nan=False,
        allow_infinity=False,
        allow_subnormal=False,
    ),
)
def test_fixed_slope_stays_exact_and_json_safe(values: list[float], slope: float) -> None:
    rows = [[str(i + 1), str(value)] for i, value in enumerate(values)]
    result = compute(rows, equation="linear", fixed_values={"Slope": slope})
    json.dumps(result.model_dump(), allow_nan=False)
    fit = result.y_results[0].fit
    assert fit.fitted_parameter_count == 1
    if not fit.available:
        return
    assert fit.residual_degrees_of_freedom == len(rows) - 1
    assert fit.parameters[1].fixed is True
    assert fit.parameters[1].estimate == slope
    assert fit.parameters[1].standard_error is None
    expected = sum(value - slope * (i + 1) for i, value in enumerate(values)) / len(values)
    assert fit.parameters[0].estimate == pytest.approx(expected, rel=1e-6, abs=1e-8)


def test_profile_confidence_intervals_match_wald_for_linear_fit() -> None:
    rows = [
        ["1", "2.1"],
        ["2", "3.9"],
        ["3", "6.2"],
        ["4", "7.8"],
        ["5", "10.1"],
        ["6", "12.2"],
    ]
    wald = compute(rows, equation="linear")
    profile = compute(rows, equation="linear", ci_method="profile")
    assert wald.params.ci_method == "wald"
    assert profile.params.ci_method == "profile"
    wald_fit = wald.y_results[0].fit
    profile_fit = profile.y_results[0].fit
    for wald_param, profile_param in zip(wald_fit.parameters, profile_fit.parameters, strict=True):
        assert profile_param.ci_lower == pytest.approx(wald_param.ci_lower, rel=1e-4, abs=1e-5)
        assert profile_param.ci_upper == pytest.approx(wald_param.ci_upper, rel=1e-4, abs=1e-5)
    json.dumps(profile.model_dump(), allow_nan=False)


def test_profile_intervals_are_wider_than_wald_for_nonlinear_fit() -> None:
    rows = [
        [str(x), str(2.0 + 8.0 * math.exp(-0.5 * x) + (0.15 if x % 2 else -0.15))]
        for x in range(0, 9)
    ]
    wald_fit = compute(rows, equation="one_phase_decay").y_results[0].fit
    profile_fit = compute(rows, equation="one_phase_decay", ci_method="profile").y_results[0].fit
    assert wald_fit.available and profile_fit.available
    assert all(
        parameter.ci_lower is not None and parameter.ci_upper is not None
        for parameter in profile_fit.parameters
    )
    changed = False
    for wald_param, profile_param in zip(wald_fit.parameters, profile_fit.parameters, strict=True):
        assert profile_param.ci_lower < profile_param.estimate < profile_param.ci_upper
        wald_width = wald_param.ci_upper - wald_param.ci_lower
        profile_width = profile_param.ci_upper - profile_param.ci_lower
        assert profile_width >= wald_width
        if profile_width - wald_width > 1e-4:
            changed = True
    assert changed
    json.dumps(profile_fit.model_dump(), allow_nan=False)


def test_profile_interval_bounded_parameter_returns_null_with_note() -> None:
    rows = [
        ["1", "2.1"],
        ["2", "3.9"],
        ["3", "6.2"],
        ["4", "7.8"],
        ["5", "10.1"],
        ["6", "12.2"],
    ]
    fit = (
        compute(
            rows,
            equation="linear",
            ci_method="profile",
            initial_values={"Intercept": 0.0, "Slope": 1.71},
            bounds={"Slope": {"lower": 1.70, "upper": 1.73}},
        )
        .y_results[0]
        .fit
    )
    assert fit.available is True
    intercept, slope = fit.parameters
    assert intercept.ci_lower is not None and intercept.ci_upper is not None
    assert slope.ci_lower is None and slope.ci_upper is None
    assert fit.note is not None
    assert "Profile confidence intervals are not available for: Slope." in fit.note
    json.dumps(fit.model_dump(), allow_nan=False)


def test_profile_interval_fixed_parameter_stays_null() -> None:
    rows = [
        ["1", "2.1"],
        ["2", "3.9"],
        ["3", "6.2"],
        ["4", "7.8"],
        ["5", "10.1"],
        ["6", "12.2"],
    ]
    fit = (
        compute(
            rows,
            equation="linear",
            fixed_values={"Intercept": 2.0},
            ci_method="profile",
        )
        .y_results[0]
        .fit
    )
    assert fit.parameters[0].fixed is True
    assert fit.parameters[0].ci_lower is None and fit.parameters[0].ci_upper is None
    slope = fit.parameters[1]
    assert slope.ci_lower is not None and slope.ci_upper is not None
    assert slope.ci_lower < slope.estimate < slope.ci_upper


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


def test_rout_flags_outlier_and_refits_on_kept_rows() -> None:
    rows = _rout_rows()
    result = compute(rows, equation="linear", robust_method="rout")
    assert result.params.robust_method == "rout"
    assert result.params.rout_q == 0.01
    fit = result.y_results[0].fit
    assert fit.available is True
    rout = fit.rout
    assert rout is not None
    assert rout.q == 0.01
    assert rout.outlier_count == 1
    assert rout.kept_n == len(rows) - 1
    assert len(rout.points) == len(rows)
    flagged = [point for point in rout.points if point.is_outlier]
    assert len(flagged) == 1
    assert flagged[0].row_index == 7
    assert flagged[0].tested is True
    assert flagged[0].t_ratio is not None and flagged[0].p_value is not None
    assert all(not point.is_outlier for point in rout.points if point.row_index != 7)
    assert fit.n == len(rows) - 1
    kept_rows = [row for index, row in enumerate(rows) if index != 7]
    ols = compute(kept_rows, equation="linear").y_results[0].fit
    for got_param, ols_param in zip(fit.parameters, ols.parameters, strict=True):
        assert got_param.estimate == pytest.approx(ols_param.estimate, rel=1e-6, abs=1e-8)
        assert got_param.ci_lower == pytest.approx(ols_param.ci_lower, rel=1e-5, abs=1e-6)
        assert got_param.ci_upper == pytest.approx(ols_param.ci_upper, rel=1e-5, abs=1e-6)
    assert len(fit.residual_points) == len(rows) - 1
    assert len(fit.confidence_band) == 100
    checks = {check.name: check for check in result.checks}
    assert checks["Y: ROUT outliers"].status == "warning"
    assert "ROUT" in result.summary
    assert fit.note is not None and "ROUT" in fit.note
    json.dumps(result.model_dump(), allow_nan=False)


def test_rout_without_outliers_matches_ordinary_fit() -> None:
    rows = [
        ["1", "2.1"],
        ["2", "3.9"],
        ["3", "6.2"],
        ["4", "7.8"],
        ["5", "10.1"],
        ["6", "12.2"],
    ]
    ordinary = compute(rows, equation="linear").y_results[0].fit
    result = compute(rows, equation="linear", robust_method="rout")
    fit = result.y_results[0].fit
    assert fit.available is True
    rout = fit.rout
    assert rout is not None
    assert rout.outlier_count == 0
    assert rout.kept_n == len(rows)
    assert fit.n == len(rows)
    for got_param, ordinary_param in zip(fit.parameters, ordinary.parameters, strict=True):
        assert got_param.estimate == pytest.approx(ordinary_param.estimate, rel=1e-6, abs=1e-8)
        assert got_param.ci_lower == pytest.approx(ordinary_param.ci_lower, rel=1e-5, abs=1e-6)
    checks = {check.name: check for check in result.checks}
    assert checks["Y: ROUT outliers"].status == "passed"


def test_rout_row_index_uses_table_rows() -> None:
    rows: list[list[str | None]] = [["", ""], ["", ""]]
    rows.extend(_rout_rows())
    result = compute(rows, equation="linear", robust_method="rout")
    y_result = result.y_results[0]
    assert y_result.n_pairs == len(_rout_rows())
    assert y_result.missing_pairs == 2
    fit = y_result.fit
    assert fit.rout is not None
    flagged = [point for point in fit.rout.points if point.is_outlier]
    assert len(flagged) == 1
    assert flagged[0].row_index == 9


def test_rout_zero_spread_and_all_fixed_return_notes() -> None:
    perfect_rows = [[str(x), str(2.0 + 3.0 * x)] for x in range(1, 7)]
    perfect = compute(perfect_rows, equation="linear", robust_method="rout").y_results[0].fit
    assert perfect.available is False
    assert perfect.note is not None and "robust spread is zero" in perfect.note
    assert perfect.rout is None

    fixed = (
        compute(
            perfect_rows,
            equation="linear",
            fixed_values={"Intercept": 2.0, "Slope": 3.0},
            robust_method="rout",
        )
        .y_results[0]
        .fit
    )
    assert fixed.available is True
    assert fixed.rout is None
    assert fixed.note is not None
    assert "ROUT outlier detection requires at least one fitted parameter" in fixed.note


def test_rout_option_validation() -> None:
    rows = _rout_rows()
    with pytest.raises(ValidationError):
        compute(rows, equation="linear", robust_method="rout", weight_by="inverse_y_squared")
    with pytest.raises(ValidationError):
        compute(rows, equation="linear", robust_method="rout", rout_q=0.0)
    with pytest.raises(ValidationError):
        compute(rows, equation="linear", robust_method="rout", rout_q=1.0)


def test_new_equation_evaluators_guard_overflow_and_zero_denominators() -> None:
    x = np.array([-1e6, 1e6])
    cases: dict[str, dict[str, float]] = {
        "two_phase_decay": {"Plateau": 1.0, "Span1": 2.0, "k1": 1.0, "Span2": 3.0, "k2": 0.5},
        "three_parameter_logistic": {"Top": 10.0, "LogEC50": 0.0, "HillSlope": 2.0},
        "logistic_growth": {"Bottom": 1.0, "Top": 9.0, "k": 3.0, "X0": 0.0},
        "gompertz": {"Bottom": 1.0, "Top": 9.0, "k": 3.0, "X0": 0.0},
        "hill": {"Vmax": 10.0, "Kh": 0.0, "h": 2.0},
        "one_site_binding": {"Bmax": 10.0, "Kd": 0.0},
        "power": {"a": 2.0, "b": 1.5},
        "logarithmic": {"a": 1.0, "b": 2.0},
        "quadratic": {"a": 1.0, "b": 2.0, "c": 3.0},
        "exponential_decay": {"Y0": 5.0, "k": 2.0},
        "weibull": {"Span": 2.0, "Scale": 0.0, "Shape": 2.0},
        "inhibitor_dose_response": {"Bottom": 1.0, "Top": 9.0, "IC50": 0.0},
        "inverse_x": {"a": 1.0, "b": 2.0},
        "sine_wave": {"Baseline": 1.0, "Amplitude": 2.0, "Frequency": 2.0, "Phase": 0.5},
    }
    for equation, values in cases.items():
        result = evaluate_equation(equation, x, values)  # type: ignore[arg-type]
        assert np.all(np.isfinite(result)), equation
    starts = default_initial_values("power", np.array([1.0, 2.0, 3.0]), np.array([2.0, 4.0, 6.0]))
    assert all(math.isfinite(value) for value in starts.values())


def test_equations_exclude_invalid_x_rows_and_count_them() -> None:
    log_rows = [["0", "0"], ["-2", "3"]]
    log_rows.extend([str(x), str(3.0 + 2.5 * math.log(x))] for x in [0.5, 1, 2, 4, 8])
    log_result = compute(log_rows, equation="logarithmic").y_results[0]
    assert log_result.domain_out_pairs == 2
    assert log_result.fit.n == 5
    assert log_result.fit.note is not None and "X must be positive" in log_result.fit.note
    assert log_result.fit.parameters[0].estimate == pytest.approx(3.0, rel=1e-6)
    assert log_result.fit.parameters[1].estimate == pytest.approx(2.5, rel=1e-6)

    power_rows = [["0", "0"], ["-2", "3"]]
    power_rows.extend([str(x), str(2.5 * x**1.7)] for x in [1, 2, 3, 4, 5, 6])
    power_result = compute(power_rows, equation="power")
    power_y = power_result.y_results[0]
    assert power_y.n_pairs == 8
    assert power_y.domain_out_pairs == 2
    assert power_y.fit.domain_out_pairs == 2
    assert power_y.fit.n == 6
    assert power_y.fit.note is not None and "X must be positive" in power_y.fit.note
    json.dumps(power_result.model_dump(), allow_nan=False)

    inverse_rows = [["0", "0"], ["-2", str(2.0 + 10.0 / -2)], ["-4", str(2.0 + 10.0 / -4)]]
    inverse_rows.extend([str(x), str(2.0 + 10.0 / x)] for x in [1, 2, 4, 8, 10])
    inverse_result = compute(inverse_rows, equation="inverse_x").y_results[0]
    assert inverse_result.domain_out_pairs == 1
    assert inverse_result.fit.available is True
    assert inverse_result.fit.n == 7
    assert inverse_result.fit.note is not None and "X must not be zero" in inverse_result.fit.note
    assert inverse_result.fit.parameters[0].estimate == pytest.approx(2.0, rel=1e-6)
    assert inverse_result.fit.parameters[1].estimate == pytest.approx(10.0, rel=1e-6)
