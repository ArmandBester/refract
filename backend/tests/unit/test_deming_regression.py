from __future__ import annotations

import math

import pytest
from pydantic import ValidationError

from app.stats.deming_regression import (
    DemingRegressionInput,
    DemingRegressionInputError,
    compute_deming_regression,
)
from app.stats.deming_regression_models import (
    DemingRegressionParams,
    DemingRegressionResult,
)

REFERENCE_X = [1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0]
REFERENCE_Y = [2.1, 3.9, 6.2, 7.8, 10.1, 12.2, 13.8, 16.1]


def make_input(
    pairs: list[tuple[float, float]],
    *,
    columns: list[dict[str, str]] | None = None,
    kind: str = "xy",
) -> DemingRegressionInput:
    return DemingRegressionInput(
        table_id=1,
        table_name="Test",
        kind=kind,
        columns=columns
        or [
            {"title": "X", "role": "x"},
            {"title": "Y", "role": "y"},
        ],
        rows=[[str(x), str(y)] for x, y in pairs],
    )


def result(pairs, **params) -> DemingRegressionResult:
    return compute_deming_regression(make_input(pairs), DemingRegressionParams(**params))


def test_known_reference_values() -> None:
    pairs = list(zip(REFERENCE_X, REFERENCE_Y, strict=True))
    r = result(pairs)
    assert r.available
    assert r.n_pairs == 8
    assert r.x_column_index == 0
    assert r.y_column_index == 1
    assert r.x_column_title == "X"
    assert r.y_column_title == "Y"
    assert r.confidence_interval_method == "jackknife"
    assert r.slope == pytest.approx(1.9994755936575928, rel=1e-10)
    assert r.intercept == pytest.approx(0.027359828540832964, rel=1e-10)
    assert r.slope_standard_error == pytest.approx(0.02617848, rel=1e-5)
    assert r.intercept_standard_error == pytest.approx(0.12363935, rel=1e-5)
    assert r.slope_ci_lower == pytest.approx(1.9354192, rel=1e-5)
    assert r.slope_ci_upper == pytest.approx(2.0635320, rel=1e-5)
    assert r.intercept_ci_lower == pytest.approx(-0.2751748, rel=1e-5)
    assert r.intercept_ci_upper == pytest.approx(0.3298944, rel=1e-5)
    assert r.residual_degrees_of_freedom == 6
    assert "Deming slope = 1.999" in r.summary


def test_error_variance_ratio_changes_the_fit() -> None:
    pairs = list(zip(REFERENCE_X, REFERENCE_Y, strict=True))
    equal = result(pairs, error_variance_ratio=1.0)
    y_noisy = result(pairs, error_variance_ratio=4.0)
    x_noisy = result(pairs, error_variance_ratio=0.25)
    assert y_noisy.slope == pytest.approx(1.99877868, rel=1e-6)
    assert y_noisy.intercept == pytest.approx(0.03049594, rel=1e-6)
    assert x_noisy.slope == pytest.approx(1.99980369, rel=1e-6)
    assert x_noisy.intercept == pytest.approx(0.0258834, rel=1e-6)
    assert y_noisy.slope < equal.slope < x_noisy.slope


def test_negative_slope_and_zero_jackknife_interval() -> None:
    pairs = [(x, 10.0 - 2.0 * x) for x in range(1, 7)]
    r = result(pairs)
    assert r.available
    assert r.slope == pytest.approx(-2.0)
    assert r.intercept == pytest.approx(10.0)
    assert r.slope_standard_error == pytest.approx(0.0, abs=1e-12)
    assert r.intercept_standard_error == pytest.approx(0.0, abs=1e-12)
    assert r.slope_ci_lower == pytest.approx(-2.0)
    assert r.slope_ci_upper == pytest.approx(-2.0)


def test_parameters_are_echoed_and_alpha_drives_checks() -> None:
    pairs = list(zip(REFERENCE_X, REFERENCE_Y, strict=True))
    low = result(pairs, confidence_level=0.9, alpha=0.05, error_variance_ratio=2.5)
    high = result(pairs, confidence_level=0.9, alpha=0.5, error_variance_ratio=2.5)
    assert low.params.confidence_level == 0.9
    assert low.params.alpha == 0.05
    assert low.params.error_variance_ratio == 2.5
    low_checks = {check.name: check for check in low.checks}
    high_checks = {check.name: check for check in high.checks}
    assert set(low_checks) == {"Y: residual normality", "Y: residual independence"}
    assert "alpha = 0.05" in low_checks["Y: residual independence"].detail
    assert "alpha = 0.5" in high_checks["Y: residual independence"].detail


def test_missing_and_non_numeric_pairs_are_counted() -> None:
    inp = DemingRegressionInput(
        table_id=1,
        table_name="Test",
        kind="xy",
        columns=[{"title": "X", "role": "x"}, {"title": "Y", "role": "y"}],
        rows=[["1", "2"], ["", "3"], ["a", "4"], ["2", ""]],
    )
    r = compute_deming_regression(inp, DemingRegressionParams())
    assert r.n_pairs == 1
    assert r.missing_pairs == 2
    assert r.non_numeric_pairs == 1
    assert not r.available
    assert r.slope is None
    assert r.intercept is None
    assert r.slope_standard_error is None
    assert r.slope_ci_lower is None
    assert "At least three paired observations are required." in (r.note or "")


def test_unavailable_cases_have_notes_and_no_estimate() -> None:
    short = result([(1.0, 2.0), (2.0, 4.0)])
    assert not short.available
    assert short.note == "At least three paired observations are required."

    zero_x = result([(1.0, 2.0), (1.0, 4.0), (1.0, 6.0)])
    assert not zero_x.available
    assert zero_x.note == "X has zero variance; Deming regression is undefined."

    zero_y = result([(1.0, 2.0), (2.0, 2.0), (3.0, 2.0)])
    assert not zero_y.available
    assert zero_y.note == "Y has zero variance; Deming regression is undefined."

    zero_covariance = result([(-1.0, 0.0), (0.0, 1.0), (1.0, 0.0)])
    assert not zero_covariance.available
    assert zero_covariance.note == (
        "The covariance of X and Y is zero; the Deming slope is undefined."
    )
    assert all(check.status == "not_applicable" for check in zero_covariance.checks)


def test_rejects_wrong_table_shape() -> None:
    column_table = make_input(
        [(1.0, 2.0)],
        columns=[{"title": "A", "role": "value"}],
        kind="column",
    )
    with pytest.raises(DemingRegressionInputError, match="XY tables"):
        compute_deming_regression(column_table, DemingRegressionParams())

    two_x = make_input(
        [(1.0, 2.0)],
        columns=[
            {"title": "X1", "role": "x"},
            {"title": "X2", "role": "x"},
            {"title": "Y", "role": "y"},
        ],
    )
    with pytest.raises(DemingRegressionInputError, match="exactly one X column"):
        compute_deming_regression(two_x, DemingRegressionParams())

    two_y = make_input(
        [(1.0, 2.0)],
        columns=[
            {"title": "X", "role": "x"},
            {"title": "Y1", "role": "y"},
            {"title": "Y2", "role": "y"},
        ],
    )
    with pytest.raises(DemingRegressionInputError, match="exactly one Y column"):
        compute_deming_regression(two_y, DemingRegressionParams())

    no_x = DemingRegressionInput(
        table_id=1,
        table_name="Test",
        kind="xy",
        columns=[{"title": "Y", "role": "y"}],
        rows=[["1"], ["2"], ["3"]],
    )
    with pytest.raises(DemingRegressionInputError, match="exactly one X column"):
        compute_deming_regression(no_x, DemingRegressionParams())


def test_invalid_parameters_are_rejected() -> None:
    with pytest.raises(ValidationError):
        DemingRegressionParams(error_variance_ratio=0.0)
    with pytest.raises(ValidationError):
        DemingRegressionParams(error_variance_ratio=-1.0)
    with pytest.raises(ValidationError):
        DemingRegressionParams(confidence_level=1.0)
    with pytest.raises(ValidationError):
        DemingRegressionParams(confidence_level=0.0)
    with pytest.raises(ValidationError):
        DemingRegressionParams(alpha=0.0)
    with pytest.raises(ValidationError):
        DemingRegressionParams(alpha=1.0)


def test_result_is_json_safe() -> None:
    import json

    pairs = list(zip(REFERENCE_X, REFERENCE_Y, strict=True))
    payload = result(pairs, error_variance_ratio=2.0).model_dump()
    text = json.dumps(payload, allow_nan=False)
    assert "slope" in text
    assert math.isfinite(payload["slope"])
