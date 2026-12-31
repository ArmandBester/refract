from __future__ import annotations

import json
import math

import pytest
from scipy import stats

from app.stats.multiple_linear_regression import compute_multiple_linear_regression
from app.stats.multiple_linear_regression_fit import (
    STANDARDIZED_RESIDUAL_THRESHOLD,
    VIF_THRESHOLD,
)
from app.stats.multiple_linear_regression_models import (
    MultipleLinearRegressionColumn,
    MultipleLinearRegressionInput,
    MultipleLinearRegressionParams,
)


def compute(rows: list[list[str | None]], columns: list[tuple[str, str]] | None = None):
    specs = columns or [("X1", "x"), ("X2", "x"), ("Y", "y")]
    return compute_multiple_linear_regression(
        MultipleLinearRegressionInput(
            table_id=1,
            table_name="Test",
            kind="xy",
            columns=[
                MultipleLinearRegressionColumn(title=title, role=role) for title, role in specs
            ],
            rows=rows,
        ),
        MultipleLinearRegressionParams(),
    )


def plane_rows(seed_rows: int = 10) -> list[list[str]]:
    rows: list[list[str]] = []
    for index in range(1, seed_rows + 1):
        x1 = float(index)
        x2 = float((index * 3) % 5 + 1)
        y = 1.0 + 2.0 * x1 + 3.0 * x2 + (index % 3 - 1) * 0.4
        rows.append([str(x1), str(x2), str(y)])
    return rows


def test_influence_values_follow_rules_and_flags_outlier() -> None:
    rows = plane_rows(10)
    rows[0][2] = str(float(rows[0][2]) + 20.0)
    result = compute(rows)
    yr = result.y_results[0]
    fit = yr.regression
    assert fit.available
    assert fit.vif_threshold == VIF_THRESHOLD
    assert yr.influence.available
    assert yr.influence.standardized_residual_threshold == STANDARDIZED_RESIDUAL_THRESHOLD
    threshold = yr.influence.cooks_distance_threshold
    assert threshold == pytest.approx(stats.f.ppf(0.5, 3, 7))
    assert yr.influence.note is not None
    assert "Cook's threshold = F(0.5; 3, 7)" in yr.influence.note
    assert "Flagged pairs:" in yr.influence.note
    assert len(yr.residual_points) == len(rows)
    for point in yr.residual_points:
        if point.standardized_residual is not None:
            expected_cooks = (
                point.standardized_residual**2 * point.leverage / (3.0 * (1.0 - point.leverage))
            )
            assert point.cooks_distance == pytest.approx(expected_cooks)
            assert point.standardized_residual_flagged is (
                abs(point.standardized_residual) > STANDARDIZED_RESIDUAL_THRESHOLD
            )
            assert point.cooks_distance_flagged is (expected_cooks > threshold)
        else:
            assert point.cooks_distance is None
    standardized_flagged = [
        index
        for index, point in enumerate(yr.residual_points, start=1)
        if point.standardized_residual_flagged
    ]
    cooks_flagged = [
        index
        for index, point in enumerate(yr.residual_points, start=1)
        if point.cooks_distance_flagged
    ]
    assert standardized_flagged and cooks_flagged
    for index in standardized_flagged + cooks_flagged:
        assert str(index) in yr.influence.note
    json.dumps(result.model_dump(), allow_nan=False)


def test_constant_response_has_null_influence_but_vif_values() -> None:
    rows = [[str(x), str((x * 3) % 5 + 1), "5"] for x in range(1, 9)]
    yr = compute(rows).y_results[0]
    assert yr.regression.available
    assert yr.influence.available
    assert yr.influence.cooks_distance_threshold is not None
    assert yr.influence.leverage_threshold == pytest.approx(3.0 * 3.0 / len(rows))
    assert all(point.standardized_residual is None for point in yr.residual_points)
    assert all(point.cooks_distance is None for point in yr.residual_points)
    assert not any(point.standardized_residual_flagged for point in yr.residual_points)
    assert not any(point.cooks_distance_flagged for point in yr.residual_points)
    assert yr.influence.note is not None
    assert "Residual standard error is zero" in yr.influence.note
    assert all(
        coefficient.vif is not None and coefficient.vif > 1.0
        for coefficient in yr.regression.coefficients[1:]
    )


def test_near_collinear_predictors_warn_and_vif_is_scale_invariant() -> None:
    rows = []
    for index in range(1, 11):
        x1 = float(index)
        x2 = x1 + 0.4 * ((index % 3) - 1)
        y = 1.0 + 2.0 * x1 + 3.0 * x2 + 0.2 * (index % 2)
        rows.append([str(x1), str(x2), str(y)])
    result = compute(rows)
    yr = result.y_results[0]
    fit = yr.regression
    assert fit.available
    assert fit.coefficients[0].vif is None
    vifs = [coefficient.vif for coefficient in fit.coefficients[1:]]
    assert all(vif is not None and vif > VIF_THRESHOLD for vif in vifs)
    check = next(c for c in result.checks if c.name == "Y: predictor collinearity")
    assert check.status == "warning"
    assert "exceeds 5" in check.detail
    scaled_rows = [[str(float(row[0]) * 1000.0), row[1], row[2]] for row in rows]
    scaled = compute(scaled_rows).y_results[0].regression
    assert [coefficient.vif for coefficient in scaled.coefficients[1:]] == pytest.approx(vifs)


def test_per_y_complete_rows_drive_vif_and_count() -> None:
    rows: list[list[str | None]] = []
    for index in range(1, 11):
        x1 = float(index)
        x2 = x1 + 0.2 * (index % 2)
        if index == 10:
            x2 = 40.0
        rows.append([str(x1), str(x2), str(1.0 + 2.0 * x1 + 3.0 * x2), str(2.0 + x1 - x2)])
    rows[9][2] = None
    result = compute(
        rows,
        [
            ("X1", "x"),
            ("X2", "x"),
            ("Y1", "y"),
            ("Y2", "y"),
        ],
    )
    y1, y2 = result.y_results
    assert len(y1.residual_points) == 9
    assert len(y2.residual_points) == 10
    vif_y1 = [coefficient.vif for coefficient in y1.regression.coefficients[1:]]
    vif_y2 = [coefficient.vif for coefficient in y2.regression.coefficients[1:]]
    assert all(vif is not None for vif in vif_y1 + vif_y2)
    assert vif_y1 != pytest.approx(vif_y2)


def test_unavailable_fit_has_unavailable_influence_and_check() -> None:
    rows = [[str(x), str(2.0 * x), str(3.0 * x + 1.0)] for x in range(1, 8)]
    result = compute(rows)
    yr = result.y_results[0]
    assert not yr.regression.available
    assert not yr.influence.available
    assert yr.residual_points == []
    assert yr.influence.note is not None and "collinear" in yr.influence.note
    check = next(c for c in result.checks if c.name == "Y: predictor collinearity")
    assert check.status == "not_applicable"
    assert "collinear" in check.detail
    assert yr.regression.vif_threshold is None
    json.dumps(result.model_dump(), allow_nan=False)


def test_small_vif_passes_check() -> None:
    rows = plane_rows(12)
    result = compute(rows)
    check = next(c for c in result.checks if c.name == "Y: predictor collinearity")
    assert check.status == "passed"
    assert "No predictor VIF exceeds 5" in check.detail
    assert all(
        math.isfinite(coefficient.vif)
        for coefficient in result.y_results[0].regression.coefficients[1:]
        if coefficient.vif is not None
    )
