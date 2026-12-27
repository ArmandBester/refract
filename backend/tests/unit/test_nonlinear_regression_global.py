from __future__ import annotations

import json
import math

import numpy as np
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from pydantic import ValidationError

from app.stats.nonlinear_regression import compute_nonlinear_regression
from app.stats.nonlinear_regression_models import (
    NonlinearRegressionInput,
    NonlinearRegressionInputError,
    NonlinearRegressionParams,
    NonlinearRegressionResult,
)


def make_input(
    rows: list[list[str | None]],
    y_titles: tuple[str, ...] = ("Y1", "Y2"),
) -> NonlinearRegressionInput:
    columns = [{"title": "X", "role": "x"}]
    columns.extend({"title": title, "role": "y"} for title in y_titles)
    return NonlinearRegressionInput(
        table_id=1,
        table_name="Test",
        kind="xy",
        columns=columns,
        rows=rows,
    )


def compute(
    rows: list[list[str | None]],
    *,
    y_titles: tuple[str, ...] = ("Y1", "Y2"),
    **params: object,
) -> NonlinearRegressionResult:
    return compute_nonlinear_regression(
        make_input(rows, y_titles),
        NonlinearRegressionParams(**params),  # type: ignore[arg-type]
    )


def test_shared_slope_with_separate_intercepts_recovers_truth() -> None:
    rows = [[str(x), str(2.0 + 3.0 * x), str(5.0 + 3.0 * x)] for x in range(1, 7)]
    result = compute(
        rows,
        equation="linear",
        shared_parameters=["Slope"],
        initial_values={"Intercept": 1.0, "Slope": 1.0},
    )
    assert result.params.shared_parameters == ["Slope"]
    assert result.y_results == []
    fit = result.global_fit
    assert fit is not None
    assert fit.available is True
    assert fit.n == 12
    assert fit.y_count == 2
    assert fit.parameter_count == 2
    assert fit.fitted_parameter_count == 3
    assert fit.residual_degrees_of_freedom == 9
    assert fit.initial_values == {"Slope": 1.0}
    assert [parameter.name for parameter in fit.parameters] == ["Slope"]
    assert fit.parameters[0].estimate == pytest.approx(3.0, rel=1e-5)
    assert fit.parameters[0].fixed is False
    assert fit.parameters[0].standard_error is not None
    assert fit.r_squared == pytest.approx(1.0, abs=1e-8)
    assert fit.residual_standard_error == pytest.approx(0.0, abs=1e-5)
    assert len(result.global_y_results) == 2
    for y_result, intercept in zip(result.global_y_results, (2.0, 5.0), strict=True):
        assert y_result.initial_values == {"Intercept": 1.0}
        assert [parameter.name for parameter in y_result.parameters] == ["Intercept"]
        assert y_result.parameters[0].estimate == pytest.approx(intercept, rel=1e-5)
        assert y_result.parameters[0].standard_error is not None
        assert y_result.r_squared == pytest.approx(1.0, abs=1e-8)
        assert len(y_result.curve) == 100
        assert len(y_result.prediction_band) == 100
        for point, prediction, curve_point in zip(
            y_result.confidence_band, y_result.prediction_band, y_result.curve, strict=True
        ):
            assert prediction.x == pytest.approx(curve_point.x)
            assert prediction.lower <= point.lower and point.upper <= prediction.upper
    assert {check.name for check in result.checks} == {
        "Y1: residual normality",
        "Y1: residual independence",
        "Y2: residual normality",
        "Y2: residual independence",
        "Pooled residuals normality",
    }
    assert "Global fit" in result.summary
    assert "Slope" in result.summary
    json.dumps(result.model_dump(), allow_nan=False)


def test_all_shared_parameters_have_no_per_y_parameters() -> None:
    rows = [[str(x), str(2.0 + 3.0 * x), str(2.0 + 3.0 * x)] for x in range(1, 7)]
    result = compute(
        rows,
        equation="linear",
        shared_parameters=["Intercept", "Slope"],
        initial_values={"Intercept": 1.0, "Slope": 1.0},
    )
    fit = result.global_fit
    assert fit is not None and fit.available is True
    assert [parameter.name for parameter in fit.parameters] == ["Intercept", "Slope"]
    assert fit.fitted_parameter_count == 2
    assert fit.residual_degrees_of_freedom == 10
    assert len(result.global_y_results) == 2
    for y_result in result.global_y_results:
        assert y_result.parameters == []
        assert y_result.initial_values == {}
        assert y_result.r_squared == pytest.approx(1.0, abs=1e-8)


def test_fixed_parameter_and_shared_parameter_are_combined() -> None:
    rows = [
        [
            str(x),
            str(2.0 + 8.0 * math.exp(-0.5 * x)),
            str(2.0 + 8.0 * math.exp(-0.3 * x)),
        ]
        for x in range(0, 9)
    ]
    result = compute(
        rows,
        equation="one_phase_decay",
        fixed_values={"Plateau": 2.0},
        shared_parameters=["Span"],
        initial_values={"Span": 7.0, "k": 0.4},
    )
    fit = result.global_fit
    assert fit is not None and fit.available is True
    assert fit.fitted_parameter_count == 3
    assert fit.residual_degrees_of_freedom == 15
    assert fit.initial_values == {"Plateau": 2.0, "Span": 7.0}
    assert [parameter.name for parameter in fit.parameters] == ["Plateau", "Span"]
    assert fit.parameters[0].fixed is True
    assert fit.parameters[0].estimate == 2.0
    assert fit.parameters[0].standard_error is None
    assert fit.parameters[1].estimate == pytest.approx(8.0, rel=1e-5)
    for y_result, k_value in zip(result.global_y_results, (0.5, 0.3), strict=True):
        assert [parameter.name for parameter in y_result.parameters] == ["k"]
        assert y_result.parameters[0].estimate == pytest.approx(k_value, rel=1e-5)
        assert y_result.initial_values == {"k": 0.4}


def test_global_interpolation_uses_joint_fit_uncertainty() -> None:
    noise = [0.1, -0.1, 0.05, -0.05, 0.1, -0.1]
    rows = [
        [
            str(x),
            str(2.0 + 3.0 * x + noise[x - 1]),
            str(5.0 + 3.0 * x - noise[x - 1]),
        ]
        for x in range(1, 7)
    ]
    result = compute(
        rows,
        equation="linear",
        shared_parameters=["Slope"],
        interpolation_y=[10.0],
    )
    assert result.params.interpolation_y == [10.0]
    fit = result.global_fit
    assert fit is not None and fit.available is True
    slope = fit.parameters[0].estimate
    assert slope is not None
    for y_result, intercept in zip(result.global_y_results, (2.0, 5.0), strict=True):
        estimate = y_result.parameters[0].estimate
        assert estimate is not None
        assert len(y_result.interpolations) == 1
        point = y_result.interpolations[0]
        assert point.target_y == 10.0
        assert point.x == pytest.approx((10.0 - estimate) / slope, rel=1e-4, abs=1e-3)
        assert point.x == pytest.approx((10.0 - intercept) / 3.0, rel=1e-2, abs=1e-1)
        assert point.ci_lower is not None and point.ci_upper is not None
        assert point.ci_lower < point.x < point.ci_upper
    no_targets = compute(rows, equation="linear", shared_parameters=["Slope"])
    assert no_targets.params.interpolation_y is None
    assert all(yr.interpolations == [] for yr in no_targets.global_y_results)
    json.dumps(result.model_dump(), allow_nan=False)


def test_weighted_global_fit_uses_joint_weights() -> None:
    noise = [0.1, -0.1, 0.05, -0.05, 0.1, -0.1]
    rows = [
        [
            str(x),
            str(10.0 + 2.0 * x + noise[x - 1]),
            str(5.0 + 2.0 * x - noise[x - 1]),
        ]
        for x in range(1, 7)
    ]
    result = compute(
        rows,
        equation="linear",
        shared_parameters=["Slope"],
        weight_by="inverse_y_squared",
        interpolation_y=[15.0],
    )
    assert result.params.weight_by == "inverse_y_squared"
    fit = result.global_fit
    assert fit is not None and fit.available is True
    assert fit.n == 12
    assert [yr.weighted_out_pairs for yr in result.global_y_results] == [0, 0]
    assert all(yr.prediction_band == [] for yr in result.global_y_results)
    assert fit.note is not None
    assert "Prediction bands are not available for weighted fits" in fit.note

    xs = np.arange(1.0, 7.0)
    y1 = np.asarray([row[1] for row in rows], dtype=float)
    y2 = np.asarray([row[2] for row in rows], dtype=float)
    ys = np.concatenate([y1, y2])
    weights = 1.0 / ys**2
    design = np.zeros((12, 3))
    design[:6, 0] = 1.0
    design[6:, 1] = 1.0
    design[:6, 2] = xs
    design[6:, 2] = xs
    normal = design.T @ (weights[:, None] * design)
    beta = np.linalg.solve(normal, design.T @ (weights * ys))
    predicted = design @ beta
    rss = float(np.sum(weights * (ys - predicted) ** 2))
    weighted_mean = float(np.sum(weights * ys) / np.sum(weights))
    tss = float(np.sum(weights * (ys - weighted_mean) ** 2))
    assert fit.parameters[0].estimate == pytest.approx(beta[2], rel=1e-4, abs=1e-5)
    assert fit.r_squared == pytest.approx(1.0 - rss / tss, rel=1e-4)
    for y_result, intercept in zip(result.global_y_results, (beta[0], beta[1]), strict=True):
        assert y_result.parameters[0].estimate == pytest.approx(intercept, rel=1e-4, abs=1e-5)
        assert len(y_result.interpolations) == 1
        assert y_result.interpolations[0].ci_lower is not None
    json.dumps(result.model_dump(), allow_nan=False)


def test_weighted_global_fit_excludes_invalid_rows_per_y() -> None:
    rows = [
        [str(x), "0" if x == 1 else str(2.0 + 3.0 * x), str(5.0 + 3.0 * x)] for x in range(1, 7)
    ]
    result = compute(
        rows,
        equation="linear",
        shared_parameters=["Slope"],
        weight_by="inverse_y_squared",
    )
    fit = result.global_fit
    assert fit is not None and fit.available is True
    assert fit.n == 11
    y1, y2 = result.global_y_results
    assert (y1.n_pairs, y1.weighted_out_pairs) == (6, 1)
    assert (y2.n_pairs, y2.weighted_out_pairs) == (6, 0)
    assert len(y1.residual_points) == 5
    assert len(y2.residual_points) == 6
    assert fit.note is not None
    assert "excluded" in fit.note


def test_shared_parameter_validation_errors() -> None:
    with pytest.raises(ValidationError, match="Unknown shared parameter"):
        NonlinearRegressionParams(equation="linear", shared_parameters=["Bad"])
    with pytest.raises(ValidationError, match="duplicates"):
        NonlinearRegressionParams(equation="linear", shared_parameters=["Slope", "Slope"])
    with pytest.raises(ValidationError, match="Fixed parameters cannot be shared"):
        NonlinearRegressionParams(
            equation="linear",
            fixed_values={"Slope": 2.0},
            shared_parameters=["Slope"],
        )
    with pytest.raises(NonlinearRegressionInputError, match="at least two Y columns"):
        compute_nonlinear_regression(
            make_input([["1", "2"], ["2", "3"], ["3", "4"]], y_titles=("Y",)),
            NonlinearRegressionParams(equation="linear", shared_parameters=["Slope"]),
        )


def test_global_safe_failures_return_notes() -> None:
    empty_y = compute(
        [["1", "2", ""], ["2", "3", ""], ["3", "4", ""]],
        equation="linear",
        shared_parameters=["Slope"],
        initial_values={"Intercept": 1.0, "Slope": 1.0},
    )
    fit = empty_y.global_fit
    assert fit is not None
    assert fit.available is False
    assert fit.note is not None
    assert "at least one valid X-Y pair" in fit.note
    assert "Y2" in fit.note
    assert empty_y.y_results == []
    assert [yr.n_pairs for yr in empty_y.global_y_results] == [3, 0]
    assert "not available" in empty_y.summary

    too_few = compute(
        [["1", "2", "3"]],
        equation="linear",
        shared_parameters=["Slope"],
        initial_values={"Intercept": 1.0, "Slope": 1.0},
    )
    fit = too_few.global_fit
    assert fit is not None and fit.available is False
    assert fit.note is not None
    assert "At least 4 paired observations" in fit.note

    zero_x = compute(
        [["1", "2", "3"], ["1", "3", "4"], ["1", "4", "5"]],
        equation="linear",
        shared_parameters=["Slope"],
        initial_values={"Intercept": 1.0, "Slope": 1.0},
    )
    fit = zero_x.global_fit
    assert fit is not None and fit.available is False
    assert fit.note is not None
    assert "zero variance" in fit.note


def test_global_bound_notes_and_auto_start_failure() -> None:
    rows = [[str(x), str(1.0 + 3.0 * x), str(2.0 + 3.0 * x)] for x in range(1, 6)]
    outside = compute(
        rows,
        equation="linear",
        shared_parameters=["Slope"],
        bounds={"Slope": {"upper": 1.0}},
    )
    fit = outside.global_fit
    assert fit is not None and fit.available is False
    assert fit.note is not None
    assert "outside the parameter bounds" in fit.note

    active = compute(
        rows,
        equation="linear",
        shared_parameters=["Slope"],
        initial_values={"Intercept": 2.0, "Slope": 11.0},
        bounds={"Slope": {"lower": 10.0}},
    )
    fit = active.global_fit
    assert fit is not None and fit.available is True
    slope = fit.parameters[0]
    assert slope.estimate == pytest.approx(10.0, abs=1e-5)
    assert slope.standard_error is not None and slope.standard_error > 0.0
    assert slope.ci_lower is not None and slope.ci_upper is not None
    assert fit.note is not None
    assert "Slope" in fit.note
    assert "lower bound" in fit.note
    assert "standard error" in fit.note


def _noisy_global_rows() -> list[list[str | None]]:
    rows: list[list[str | None]] = []
    for x in range(1, 7):
        noise = 0.1 if x % 2 else -0.1
        rows.append([str(x), str(2.0 + 3.0 * x + noise), str(5.0 + 3.0 * x + noise)])
    return rows


def test_profile_intervals_for_global_fit_parameters() -> None:
    result = compute(
        _noisy_global_rows(),
        equation="linear",
        shared_parameters=["Slope"],
        initial_values={"Intercept": 1.0, "Slope": 1.0},
        ci_method="profile",
    )
    assert result.params.ci_method == "profile"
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


def test_profile_interval_bounded_global_parameter_returns_null_with_note() -> None:
    result = compute(
        _noisy_global_rows(),
        equation="linear",
        shared_parameters=["Slope"],
        initial_values={"Intercept": 1.0, "Slope": 2.97},
        bounds={"Slope": {"lower": 2.96, "upper": 2.99}},
        ci_method="profile",
    )
    fit = result.global_fit
    assert fit is not None and fit.available is True
    slope = fit.parameters[0]
    assert slope.estimate is not None
    assert slope.ci_lower is None and slope.ci_upper is None
    assert fit.note is not None
    assert "Profile confidence intervals are not available for: Slope." in fit.note
    for y_result in result.global_y_results:
        intercept = y_result.parameters[0]
        assert intercept.ci_lower is not None and intercept.ci_upper is not None


def test_global_missing_and_non_numeric_counts_are_reported_per_y() -> None:
    rows = [
        ["1", "2", "5"],
        ["", "2", "5"],
        ["2", "x", "5"],
        ["3", "4", ""],
        ["4", "6", "bad"],
        ["5", "8", "10"],
        ["6", "10", "12"],
    ]
    result = compute(
        rows,
        equation="linear",
        shared_parameters=["Slope"],
        initial_values={"Intercept": 0.0, "Slope": 1.0},
    )
    assert result.y_results == []
    y1, y2 = result.global_y_results
    assert (y1.n_pairs, y1.missing_pairs, y1.non_numeric_pairs) == (5, 1, 1)
    assert (y2.n_pairs, y2.missing_pairs, y2.non_numeric_pairs) == (4, 2, 1)
    json.dumps(result.model_dump(), allow_nan=False)


def test_near_collinear_global_fit_keeps_finite_standard_errors() -> None:
    xs = np.linspace(0.0, 10.0, 12)
    ys1 = 1.0 + 5.0 * np.exp(-0.5 * xs) + 3.0 * np.exp(-(0.5 + 1e-7) * xs)
    ys2 = ys1 + np.linspace(-0.05, 0.05, 12)
    rows = [
        [repr(float(x)), repr(float(y1)), repr(float(y2))]
        for x, y1, y2 in zip(xs, ys1, ys2, strict=True)
    ]
    result = compute(
        rows,
        equation="two_phase_decay",
        shared_parameters=["Span1"],
        initial_values={
            "Plateau": 1.0,
            "Span1": 5.0,
            "k1": 0.499,
            "Span2": 3.0,
            "k2": 0.500001,
        },
    )
    fit = result.global_fit
    assert fit is not None and fit.available is True
    parameters = [
        *fit.parameters,
        *(parameter for yr in result.global_y_results for parameter in yr.parameters),
    ]
    for parameter in parameters:
        assert parameter.standard_error is not None
        assert math.isfinite(parameter.standard_error)
        assert parameter.standard_error > 0.0
    assert all(len(yr.confidence_band) == 100 for yr in result.global_y_results)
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
    first=st.lists(FLOATS, min_size=3, max_size=10),
    second=st.lists(FLOATS, min_size=3, max_size=10),
)
def test_global_column_order_does_not_change_shared_fit(
    first: list[float], second: list[float]
) -> None:
    size = min(len(first), len(second))
    rows = [[str(i + 1), str(first[i]), str(second[i])] for i in range(size)]
    swapped = [[str(i + 1), str(second[i]), str(first[i])] for i in range(size)]
    forward = compute(rows, equation="linear", shared_parameters=["Slope"])
    backward = compute(swapped, equation="linear", shared_parameters=["Slope"])
    json.dumps(forward.model_dump(), allow_nan=False)
    json.dumps(backward.model_dump(), allow_nan=False)
    forward_fit = forward.global_fit
    backward_fit = backward.global_fit
    assert forward_fit is not None and backward_fit is not None
    if not (forward_fit.available and backward_fit.available):
        return
    assert forward_fit.parameters[0].estimate == pytest.approx(
        backward_fit.parameters[0].estimate, rel=1e-5, abs=1e-6
    )
    assert forward_fit.r_squared == pytest.approx(backward_fit.r_squared, rel=1e-5, abs=1e-6)
    first_r2 = forward.global_y_results[0].r_squared
    second_r2 = backward.global_y_results[1].r_squared
    if first_r2 is not None and second_r2 is not None:
        assert first_r2 == pytest.approx(second_r2, rel=1e-5, abs=1e-6)
