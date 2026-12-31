from __future__ import annotations

import json
import math

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from app.stats.multiple_linear_regression import compute_multiple_linear_regression
from app.stats.multiple_linear_regression_models import (
    MultipleLinearRegressionInput,
    MultipleLinearRegressionInputError,
    MultipleLinearRegressionParams,
    MultipleLinearRegressionResult,
)


def make_input(
    rows: list[list[str | None]],
    x_titles: list[str] | None = None,
) -> MultipleLinearRegressionInput:
    titles = x_titles or ["X1", "X2"]
    columns = [{"title": title, "role": "x"} for title in titles]
    columns.append({"title": "Y", "role": "y"})
    return MultipleLinearRegressionInput(
        table_id=1,
        table_name="Test",
        kind="xy",
        columns=columns,
        rows=rows,
    )


def compute(rows: list[list[str | None]], **params: float) -> MultipleLinearRegressionResult:
    return compute_multiple_linear_regression(
        make_input(rows), MultipleLinearRegressionParams(**params)
    )


def sample_rows() -> list[list[str | None]]:
    return [
        ["1", "2", "3.2"],
        ["2", "1", "5.1"],
        ["3", "4", "6.8"],
        ["4", "3", "8.9"],
        ["5", "6", "9.4"],
        ["6", "5", "12.1"],
        ["7", "8", "13.0"],
        ["8", "7", "15.9"],
        ["9", "10", "16.2"],
        ["10", "9", "19.4"],
        ["11", "12", "20.1"],
        ["12", "11", "22.8"],
    ]


def test_known_plane_coefficients() -> None:
    rows = [
        [str(x1), str(x2), str(1.0 + 2.0 * x1 - 3.0 * x2)]
        for x1, x2 in [(1, 2), (2, 1), (3, 4), (4, 3), (5, 6), (6, 5)]
    ]
    result = compute(rows)
    fit = result.y_results[0].regression
    assert fit.available
    assert fit.predictor_count == 2
    assert fit.residual_degrees_of_freedom == 3
    assert [coef.term for coef in fit.coefficients] == ["Intercept", "X1", "X2"]
    assert [coef.estimate for coef in fit.coefficients] == pytest.approx(
        [1.0, 2.0, -3.0], rel=1e-9, abs=1e-9
    )
    assert fit.r_squared == pytest.approx(1.0, rel=1e-12)
    assert fit.residual_standard_error == pytest.approx(0.0, abs=1e-10)
    assert "R squared = 1" in result.summary
    assert "not available" not in result.summary
    assert all(abs(residual) < 1e-9 for residual in result.y_results[0].diagnostics.residuals)


def rounding_noise_rows() -> list[list[str | None]]:
    return [
        ["0", "1", "0.1"],
        ["1", "0", "1.5"],
        ["2", "0", "0.1"],
        ["3", "0", "1.5"],
        ["4", "-1", "0.1"],
    ]


def test_r_squared_is_clamped_to_zero_for_rounding_noise() -> None:
    fit = compute(rounding_noise_rows()).y_results[0].regression
    assert fit.available
    assert fit.r_squared == 0.0


def test_f_statistic_is_clamped_to_zero_for_rounding_noise() -> None:
    fit = compute(rounding_noise_rows()).y_results[0].regression
    assert fit.available
    assert fit.f_statistic == 0.0
    assert fit.f_p_value == 1.0


def test_near_collinear_intercept_standard_error_does_not_crash() -> None:
    rows = [
        ["26930514527.78457", "150025963344.36606", "1"],
        ["-107304561427.5513", "-597778040327.9891", "0"],
        ["27968783154.057972", "155810006226.89505", "1"],
        ["137798705814.4136", "767656465164.5173", "0"],
    ]
    fit = compute(rows).y_results[0].regression
    assert fit.available
    assert fit.residual_standard_error is not None
    assert math.isfinite(fit.residual_standard_error)
    assert fit.residual_standard_error > 0.0
    for coefficient in fit.coefficients:
        assert math.isfinite(coefficient.standard_error)
        assert coefficient.standard_error > 0.0


def test_missing_and_non_numeric_rows_are_listwise_per_y() -> None:
    inp = MultipleLinearRegressionInput(
        table_id=1,
        table_name="Test",
        kind="xy",
        columns=[
            {"title": "X1", "role": "x"},
            {"title": "X2", "role": "x"},
            {"title": "Y1", "role": "y"},
            {"title": "Y2", "role": "y"},
        ],
        rows=[
            ["1", "2", "3", "4"],
            ["", "2", "3", "4"],
            ["2", "x", "3", "4"],
            ["2", "3", "", "4"],
            ["3", "4", "5", "bad"],
            ["4", "1", "6", "7"],
            ["5", "8", "7", "8"],
            ["6", "3", "8", "9"],
        ],
    )
    result = compute_multiple_linear_regression(inp, MultipleLinearRegressionParams())
    y1, y2 = result.y_results
    assert y1.n_rows == 5
    assert y1.missing_rows == 2
    assert y1.non_numeric_rows == 1
    assert y2.n_rows == 5
    assert y2.missing_rows == 1
    assert y2.non_numeric_rows == 2
    assert y1.regression.n == 5
    assert len(y1.diagnostics.residuals) == 5


def test_alpha_is_echoed_and_used_by_checks() -> None:
    low = compute(sample_rows(), alpha=0.05)
    high = compute(sample_rows(), alpha=0.5)
    assert low.params.alpha == 0.05
    assert high.params.alpha == 0.5
    assert low.params.confidence_level == 0.95
    low_checks = {check.name: check for check in low.checks}
    high_checks = {check.name: check for check in high.checks}
    residual_names = {
        "Y: residual normality",
        "Y: residual independence",
    }
    assert set(low_checks) == residual_names | {"Y: predictor collinearity"}
    for name in residual_names:
        check = high_checks[name]
        assert "alpha = 0.5" in check.detail
        p_value = (
            low.y_results[0].diagnostics.shapiro_wilk_p_value
            if "normality" in name
            else low.y_results[0].diagnostics.runs_p_value
        )
        assert p_value is not None
        assert (check.status == "warning") is (p_value < 0.5)


def test_confidence_level_changes_coefficient_intervals() -> None:
    narrow = compute(sample_rows(), confidence_level=0.8).y_results[0].regression
    wide = compute(sample_rows(), confidence_level=0.99).y_results[0].regression
    assert narrow.r_squared == pytest.approx(wide.r_squared)
    for narrow_coef, wide_coef in zip(narrow.coefficients, wide.coefficients, strict=True):
        assert narrow_coef.estimate == pytest.approx(wide_coef.estimate)
        narrow_width = narrow_coef.ci_upper - narrow_coef.ci_lower  # type: ignore[operator]
        wide_width = wide_coef.ci_upper - wide_coef.ci_lower  # type: ignore[operator]
        assert wide_width > narrow_width


def test_collinear_and_constant_predictors_are_unavailable() -> None:
    collinear = [[str(x), str(2.0 * x), str(3.0 * x + 1.0)] for x in range(1, 8)]
    collinear_fit = compute(collinear).y_results[0].regression
    assert not collinear_fit.available
    assert collinear_fit.note is not None and "collinear" in collinear_fit.note
    assert collinear_fit.coefficients == []

    constant = [[str(x), "5", str(1.0 + 2.0 * x)] for x in range(1, 8)]
    constant_fit = compute(constant).y_results[0].regression
    assert not constant_fit.available
    assert constant_fit.note is not None and "zero variance" in constant_fit.note


def test_too_few_rows_and_constant_response() -> None:
    too_few = compute([["1", "2", "3"], ["2", "4", "5"], ["3", "1", "7"]])
    fit = too_few.y_results[0].regression
    assert not fit.available
    assert fit.note is not None and "At least 4 complete rows" in fit.note

    constant_response = compute([[str(x), str((x * 3) % 5 + 1), "4.5"] for x in range(1, 9)])
    fit = constant_response.y_results[0].regression
    assert fit.available
    assert fit.r_squared is None
    assert fit.adjusted_r_squared is None
    assert fit.f_statistic is None
    assert fit.f_p_value is None
    assert [coef.estimate for coef in fit.coefficients] == pytest.approx([4.5, 0.0, 0.0], abs=1e-9)
    assert all(coef.p_value is None for coef in fit.coefficients)
    json.dumps(constant_response.model_dump(), allow_nan=False)


def test_rejects_wrong_table_and_too_few_predictors() -> None:
    with pytest.raises(MultipleLinearRegressionInputError, match="XY tables"):
        compute_multiple_linear_regression(
            MultipleLinearRegressionInput(
                table_id=1,
                table_name="Bad",
                kind="column",
                columns=[
                    {"title": "X1", "role": "x"},
                    {"title": "X2", "role": "x"},
                    {"title": "Y", "role": "y"},
                ],
                rows=[["1", "2", "3"]],
            ),
            MultipleLinearRegressionParams(),
        )
    with pytest.raises(MultipleLinearRegressionInputError, match="at least two X"):
        compute_multiple_linear_regression(
            make_input([["1", "2"]], x_titles=["X1"]),
            MultipleLinearRegressionParams(),
        )
    with pytest.raises(MultipleLinearRegressionInputError, match="at least one Y"):
        compute_multiple_linear_regression(
            MultipleLinearRegressionInput(
                table_id=1,
                table_name="NoY",
                kind="xy",
                columns=[
                    {"title": "X1", "role": "x"},
                    {"title": "X2", "role": "x"},
                ],
                rows=[["1", "2"]],
            ),
            MultipleLinearRegressionParams(),
        )


def test_extreme_finite_values_stay_json_safe() -> None:
    rows = [
        [str(x * 1e150), str((x * 3 % 7) * 1e150), str((x * 2 + 1) * 1e150)] for x in range(1, 8)
    ]
    result = compute(rows)
    json.dumps(result.model_dump(), allow_nan=False)
    fit = result.y_results[0].regression
    assert fit.available
    for coef in fit.coefficients:
        for value in (coef.estimate, coef.standard_error, coef.t):
            assert value is None or math.isfinite(value)


def test_near_collinear_standard_errors_are_row_order_invariant() -> None:
    values = [1.0, 0.0, 0.0, 0.0, 0.0]
    second = [8.029662432070721e-207, 0.0, 0.0, 0.0, 0.0]
    rows = [[str(i + 1), str(second[i]), str(values[i])] for i in range(len(values))]
    forward = compute(rows).y_results[0].regression
    backward = compute(list(reversed(rows))).y_results[0].regression
    assert forward.available and backward.available
    assert forward.residual_standard_error is not None
    assert forward.residual_standard_error > 0
    assert len(forward.coefficients) == len(backward.coefficients) == 3
    for got, want in zip(forward.coefficients, backward.coefficients, strict=True):
        assert got.estimate == pytest.approx(want.estimate, rel=1e-8, abs=1e-10)
        assert got.standard_error == pytest.approx(want.standard_error, rel=1e-8, abs=1e-10)


def test_shuffled_rows_restore_per_row_outputs() -> None:
    rows = sample_rows()
    order = [7, 2, 11, 0, 5, 9, 1, 8, 3, 10, 4, 6]
    forward = compute(rows).y_results[0]
    shuffled = compute([rows[index] for index in order]).y_results[0]
    assert forward.regression.available and shuffled.regression.available
    assert len(shuffled.residual_points) == len(order)
    assert shuffled.diagnostics.residuals == pytest.approx(
        [forward.diagnostics.residuals[index] for index in order], rel=1e-8, abs=1e-10
    )
    for new_index, old_index in enumerate(order):
        got = shuffled.residual_points[new_index]
        want = forward.residual_points[old_index]
        assert got.fitted == pytest.approx(want.fitted, rel=1e-8, abs=1e-10)
        assert got.leverage == pytest.approx(want.leverage, rel=1e-8, abs=1e-10)
        assert got.residual == pytest.approx(want.residual, rel=1e-8, abs=1e-10)
        assert want.standardized_residual is not None
        assert got.standardized_residual == pytest.approx(
            want.standardized_residual, rel=1e-8, abs=1e-10
        )
        assert want.cooks_distance is not None
        assert got.cooks_distance == pytest.approx(want.cooks_distance, rel=1e-8, abs=1e-10)
        assert got.standardized_residual_flagged is want.standardized_residual_flagged
        assert got.cooks_distance_flagged is want.cooks_distance_flagged


FLOATS = st.floats(
    min_value=-50,
    max_value=50,
    allow_nan=False,
    allow_infinity=False,
    allow_subnormal=False,
)


@settings(max_examples=25, deadline=None)
@given(
    values=st.lists(FLOATS, min_size=5, max_size=12),
    second=st.lists(FLOATS, min_size=5, max_size=12),
)
def test_row_permutation_invariance(values: list[float], second: list[float]) -> None:
    size = min(len(values), len(second))
    rows = [[str(i + 1), str(second[i]), str(values[i])] for i in range(size)]
    forward = compute(rows).y_results[0]
    backward = compute(list(reversed(rows))).y_results[0]
    if not (forward.regression.available and backward.regression.available):
        return
    assert forward.regression.r_squared == pytest.approx(
        backward.regression.r_squared, rel=1e-8, abs=1e-10
    )
    for got, want in zip(
        forward.regression.coefficients,
        backward.regression.coefficients,
        strict=True,
    ):
        assert got.estimate == pytest.approx(want.estimate, rel=1e-8, abs=1e-10)
        assert got.standard_error == pytest.approx(want.standard_error, rel=1e-8, abs=1e-10)


@settings(max_examples=25, deadline=None)
@given(values=st.lists(FLOATS, min_size=5, max_size=12))
def test_p_values_bounded_and_json_safe(values: list[float]) -> None:
    rows = [[str(i + 1), str((i * 3) % 5 + (i % 2)), str(value)] for i, value in enumerate(values)]
    result = compute(rows)
    json.dumps(result.model_dump(), allow_nan=False)
    fit = result.y_results[0].regression
    for p_value in (
        fit.f_p_value,
        *(coef.p_value for coef in fit.coefficients),
    ):
        if p_value is not None:
            assert 0.0 <= p_value <= 1.0
    if fit.r_squared is not None:
        assert 0.0 <= fit.r_squared <= 1.0


def test_fit_returns_unavailable_for_non_finite_input() -> None:
    import numpy as np

    from app.stats.multiple_linear_regression_fit import fit_multiple_linear

    predictors = np.array([[1.0, 2.0], [3.0, 4.0], [5.0, float("nan")], [7.0, 8.0]])
    response = np.array([1.0, 2.0, 3.0, 4.0])
    fit = fit_multiple_linear(predictors, response, 0.95)
    assert fit.available is False


def test_fit_returns_unavailable_for_collinear_predictors() -> None:
    import numpy as np

    from app.stats.multiple_linear_regression_fit import fit_multiple_linear

    predictors = np.array([[1.0, 2.0], [3.0, 6.0], [5.0, 10.0], [7.0, 14.0]])
    response = np.array([1.0, 2.0, 3.0, 4.0])
    fit = fit_multiple_linear(predictors, response, 0.95)
    assert fit.available is False
    assert fit.note is not None and "collinear" in fit.note


def test_fit_returns_unavailable_for_zero_variance_predictor() -> None:
    import numpy as np

    from app.stats.multiple_linear_regression_fit import fit_multiple_linear

    predictors = np.array([[1.0, 5.0], [2.0, 5.0], [3.0, 5.0], [4.0, 5.0]])
    response = np.array([1.0, 2.0, 3.0, 4.0])
    fit = fit_multiple_linear(predictors, response, 0.95)
    assert fit.available is False
    assert fit.note is not None and "zero variance" in fit.note


def test_multiple_linear_regression_refit_omitting_flagged() -> None:
    rows = sample_rows() + [["5", "5", "100"]]
    result = compute(rows, refit_omitting_flagged=True)
    y = result.y_results[0]
    assert y.refit_omitted_indices
    assert y.refit_regression is not None
    assert y.refit_regression.available
    assert any("Refit omitting flagged points" in n for n in y.notes)


def test_multiple_linear_regression_refit_no_flagged_points_note() -> None:
    result = compute(sample_rows(), refit_omitting_flagged=True)
    y = result.y_results[0]
    assert y.refit_regression is None
    assert any("No points are flagged; refit omitted." in n for n in y.notes)


def test_multiple_linear_regression_refit_unavailable_influence_note() -> None:
    rows = [["1", "2", "3"], ["2", "3", "5"]]
    result = compute(rows, refit_omitting_flagged=True)
    y = result.y_results[0]
    assert any(
        "Refit not possible: influence diagnostics are unavailable." in n
        for n in y.notes
    )


def test_multiple_linear_regression_refit_iterative_multi_round(monkeypatch) -> None:
    from app.stats import multiple_linear_regression as mlr
    from app.stats.multiple_linear_regression_models import (
        MultipleLinearInfluenceDiagnostics,
        MultipleLinearResidualPoint,
    )

    calls = {"n": 0}

    def fake(fit):
        calls["n"] += 1
        n = len(fit.residuals) if getattr(fit, "available", False) else 0
        # fit may be unavailable; fall back to row count unknown; use residuals length
        if n == 0:
            # try n from fit.n
            n = getattr(fit, "n", 0)
        pts = [
            MultipleLinearResidualPoint(
                fitted=0.0, leverage=0.1, residual=0.0, standardized_residual=0.0
            )
            for _ in range(n)
        ]
        if calls["n"] <= 2 and n > 0:
            pts[-1] = MultipleLinearResidualPoint(
                fitted=0.0,
                leverage=0.1,
                residual=0.0,
                standardized_residual=0.0,
                leverage_flagged=True,
            )
        infl = MultipleLinearInfluenceDiagnostics(
            available=True,
            standardized_residual_threshold=2.0,
            cooks_distance_threshold=1.0,
            leverage_threshold=0.5,
        )
        return pts, infl

    monkeypatch.setattr(mlr, "_influence_results", fake)
    rows = sample_rows()
    result = compute(rows, refit_omitting_flagged=True, refit_max_rounds=5)
    y = result.y_results[0]
    assert any("Refit completed in 2 round(s)." in n for n in y.notes)


def test_multiple_linear_regression_refit_round_cap_exhaustion(monkeypatch) -> None:
    from app.stats import multiple_linear_regression as mlr
    from app.stats.multiple_linear_regression_models import (
        MultipleLinearInfluenceDiagnostics,
        MultipleLinearResidualPoint,
    )

    def fake(fit):
        n = getattr(fit, "n", 0)
        if n == 0:
            n = len(getattr(fit, "residuals", []))
        pts = [
            MultipleLinearResidualPoint(
                fitted=0.0, leverage=0.1, residual=0.0, standardized_residual=0.0
            )
            for _ in range(n)
        ]
        if n > 0:
            pts[-1] = MultipleLinearResidualPoint(
                fitted=0.0,
                leverage=0.1,
                residual=0.0,
                standardized_residual=0.0,
                leverage_flagged=True,
            )
        infl = MultipleLinearInfluenceDiagnostics(
            available=True,
            standardized_residual_threshold=2.0,
            cooks_distance_threshold=1.0,
            leverage_threshold=0.5,
        )
        return pts, infl

    monkeypatch.setattr(mlr, "_influence_results", fake)
    rows = sample_rows()
    result = compute(rows, refit_omitting_flagged=True, refit_max_rounds=2)
    y = result.y_results[0]
    assert any(
        "Refit stopped after reaching the round cap of 2." in n for n in y.notes
    )
