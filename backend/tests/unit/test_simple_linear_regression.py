from __future__ import annotations

import json
import math

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from app.stats.simple_linear_regression import (
    SimpleLinearRegressionInput,
    SimpleLinearRegressionInputError,
    compute_simple_linear_regression,
)
from app.stats.simple_linear_regression_models import (
    SimpleLinearRegressionParams,
    SimpleLinearRegressionResult,
)


def make_input(pairs: list[tuple[float, float]]) -> SimpleLinearRegressionInput:
    return SimpleLinearRegressionInput(
        table_id=1,
        table_name="Test",
        kind="xy",
        columns=[
            {"title": "X", "role": "x"},
            {"title": "Y", "role": "y"},
        ],
        rows=[[str(x), str(y)] for x, y in pairs],
    )


def result(pairs, **params) -> SimpleLinearRegressionResult:
    return compute_simple_linear_regression(
        make_input(pairs), SimpleLinearRegressionParams(**params)
    )


def yr(pairs, **params):
    return result(pairs, **params).y_results[0]


def test_known_reference_values() -> None:
    pairs = [(1.0, 2.0), (2.0, 4.0), (3.0, 5.0), (4.0, 7.0), (5.0, 8.0)]
    r = yr(pairs)
    assert r.correlation.pearson_r == pytest.approx(0.9934, rel=1e-3)
    assert r.regression.available
    assert r.regression.slope == pytest.approx(1.5, rel=1e-6)
    assert r.regression.intercept == pytest.approx(0.7, rel=1e-6)
    assert r.regression.r_squared == pytest.approx(0.9868, rel=1e-3)
    assert r.n_pairs == 5


def test_r_squared_is_clamped_to_zero_for_rounding_noise() -> None:
    pairs = list(enumerate([1e-12, 1.5, 0.0]))
    fit = yr(pairs).regression
    assert fit.available
    assert fit.r_squared == 0.0


def test_missing_and_non_numeric_pairs() -> None:
    inp = SimpleLinearRegressionInput(
        table_id=1,
        table_name="Test",
        kind="xy",
        columns=[{"title": "X", "role": "x"}, {"title": "Y", "role": "y"}],
        rows=[["1", "2"], ["", "3"], ["a", "4"], ["2", ""]],
    )
    r = compute_simple_linear_regression(inp, SimpleLinearRegressionParams())
    y = r.y_results[0]
    assert y.n_pairs == 1
    assert y.missing_pairs == 2
    assert y.non_numeric_pairs == 1


def test_alpha_is_echoed_and_used_by_checks() -> None:
    pairs = [(1.0, 2.0), (2.0, 4.0), (3.0, 5.0), (4.0, 7.0), (5.0, 8.0)]
    low = result(pairs, alpha=0.05)
    high = result(pairs, alpha=0.5)
    assert low.params.alpha == 0.05
    assert high.params.alpha == 0.5
    low_checks = {c.name: c for c in low.checks}
    high_checks = {c.name: c for c in high.checks}
    assert low_checks["Y: residual normality"].status == "warning"
    assert low_checks["Y: residual independence"].status == "passed"
    assert high_checks["Y: residual independence"].status == "warning"
    assert "alpha = 0.5" in high_checks["Y: residual independence"].detail


def test_lack_of_fit_with_replicates() -> None:
    pairs = [
        (1.0, 1.8),
        (1.0, 2.3),
        (1.0, 2.0),
        (2.0, 4.2),
        (2.0, 3.8),
        (3.0, 5.9),
        (3.0, 5.5),
        (4.0, 8.2),
        (4.0, 7.9),
        (5.0, 9.7),
        (5.0, 10.5),
        (5.0, 10.1),
    ]
    r = yr(pairs)
    lof = r.lack_of_fit
    assert lof.available
    assert lof.distinct_x == 5
    assert lof.pure_error_df == 7
    assert lof.lack_of_fit_df == 3
    assert lof.f_statistic is not None and lof.f_statistic > 0
    assert lof.p_value is not None and 0.0 <= lof.p_value <= 1.0


def test_lack_of_fit_unavailable() -> None:
    unique_x = yr([(1.0, 2.0), (2.0, 4.0), (3.0, 5.0), (4.0, 7.0)])
    assert not unique_x.lack_of_fit.available
    assert unique_x.lack_of_fit.note is not None

    two_levels = yr([(1.0, 2.0), (1.0, 3.0), (2.0, 4.0), (2.0, 5.0)])
    assert not two_levels.lack_of_fit.available
    assert "three distinct X" in (two_levels.lack_of_fit.note or "")

    zero_pure_error = yr([(1.0, 2.0), (1.0, 2.0), (2.0, 4.0), (2.0, 4.0), (3.0, 6.0), (3.0, 6.0)])
    assert not zero_pure_error.lack_of_fit.available
    assert "Pure error is zero" in (zero_pure_error.lack_of_fit.note or "")


def test_influence_diagnostics_known_values() -> None:
    pairs = [(1.0, 2.0), (2.0, 4.0), (3.0, 5.0), (4.0, 7.0), (5.0, 8.0)]
    influence = yr(pairs).influence
    assert influence.available
    assert influence.standardized_residual_threshold == 2.0
    assert influence.cooks_distance_threshold == pytest.approx(0.8811016, rel=1e-6)
    assert influence.note is not None
    assert "Cook's threshold = F(0.5; 2, n - 2)" in influence.note
    assert "No pairs are flagged." in influence.note
    assert len(influence.points) == 5
    assert sum(point.leverage or 0.0 for point in influence.points) == pytest.approx(2.0)
    for point in influence.points:
        assert point.leverage is not None and 0.0 < point.leverage < 1.0
        assert point.standardized_residual is not None and math.isfinite(
            point.standardized_residual
        )
        assert point.cooks_distance is not None and point.cooks_distance >= 0.0
        assert not point.standardized_residual_flagged
        assert not point.cooks_distance_flagged


def test_influence_flags_with_thresholds() -> None:
    pairs = [(1.0, 1.0), (2.0, 2.0), (3.0, 3.0), (4.0, 4.0), (5.0, 10.0)]
    influence = yr(pairs).influence
    assert influence.cooks_distance_threshold == pytest.approx(0.8811016, rel=1e-6)
    assert [point.standardized_residual_flagged for point in influence.points] == [
        False,
        False,
        False,
        False,
        False,
    ]
    assert [point.cooks_distance_flagged for point in influence.points] == [
        False,
        False,
        False,
        False,
        True,
    ]
    assert influence.note is not None
    assert "Flagged pairs: Cook's distance 5." in influence.note
    json.dumps(influence.model_dump(), allow_nan=False)


def test_influence_diagnostics_edge_cases() -> None:
    unavailable = yr([(1.0, 2.0), (2.0, 3.0)]).influence
    assert not unavailable.available
    assert unavailable.points == []
    assert unavailable.note is not None

    perfect = result([(1.0, 2.0), (2.0, 4.0), (3.0, 6.0)]).y_results[0].influence
    assert perfect.available
    assert perfect.note is not None and "Residual standard error is zero" in perfect.note
    assert all(point.leverage is not None for point in perfect.points)
    assert all(point.standardized_residual is None for point in perfect.points)
    assert all(point.cooks_distance is None for point in perfect.points)
    json.dumps(perfect.model_dump(), allow_nan=False)

    high_leverage = result([(1.0, 2.0), (1.0, 3.0), (1.0, 4.0), (2.0, 5.0)]).y_results[0]
    edge = high_leverage.influence
    assert edge.available
    assert edge.points[3].leverage == pytest.approx(1.0)
    assert edge.points[3].standardized_residual is None
    assert edge.points[3].cooks_distance is None
    assert edge.note is not None and "leverage 1" in edge.note
    json.dumps(high_leverage.model_dump(), allow_nan=False)


def test_prediction_at_x_with_intervals() -> None:
    pairs = [(1.0, 2.0), (2.0, 4.0), (3.0, 5.0), (4.0, 7.0), (5.0, 8.0)]
    no_prediction = yr(pairs)
    assert no_prediction.prediction is None

    r = result(pairs, predict_x=2.5, confidence_level=0.9)
    assert r.params.predict_x == 2.5
    pred = r.y_results[0].prediction
    assert pred is not None and pred.available
    reg = r.y_results[0].regression
    assert pred.fitted == pytest.approx(reg.intercept + reg.slope * 2.5, rel=1e-12)
    assert pred.confidence_lower is not None and pred.confidence_upper is not None
    assert pred.prediction_lower is not None and pred.prediction_upper is not None
    assert pred.confidence_lower < pred.fitted < pred.confidence_upper
    assert pred.prediction_lower < pred.confidence_lower
    assert pred.prediction_upper > pred.confidence_upper


def test_prediction_unavailable() -> None:
    r = yr([(1.0, 2.0), (2.0, 3.0)], predict_x=1.5)
    pred = r.prediction
    assert pred is not None and not pred.available
    assert pred.fitted is None
    assert pred.note is not None


def test_too_few_pairs() -> None:
    r = yr([(1.0, 2.0), (2.0, 3.0)])
    assert not r.regression.available
    assert r.correlation.pearson_r is None


def test_zero_variance_x() -> None:
    r = yr([(1.0, 2.0), (1.0, 3.0), (1.0, 4.0)])
    assert not r.regression.available
    assert r.correlation.pearson_r is None


def test_rejects_non_xy_tables() -> None:
    with pytest.raises(SimpleLinearRegressionInputError, match="XY tables"):
        compute_simple_linear_regression(
            SimpleLinearRegressionInput(
                table_id=1,
                table_name="Bad",
                kind="column",
                columns=[{"title": "X", "role": "x"}],
                rows=[["1"]],
            ),
            SimpleLinearRegressionParams(),
        )


def test_json_safe_extreme_values() -> None:
    pairs = [(1e150, 2e150), (2e150, 4e150), (3e150, 5e150)]
    r = result(pairs)
    json.dumps(r.model_dump(), allow_nan=False)
    for y in r.y_results:
        for value in (y.correlation.pearson_r, y.regression.slope):
            assert value is None or math.isfinite(value)


FLOATS = st.floats(
    min_value=-50,
    max_value=50,
    allow_nan=False,
    allow_infinity=False,
    allow_subnormal=False,
)


@settings(max_examples=30, deadline=None)
@given(values=st.lists(FLOATS, min_size=3, max_size=12))
def test_permutation_invariance(values: list[float]) -> None:
    pairs = list(enumerate(values))
    a = yr(pairs)
    b = yr(list(reversed(pairs)))
    if a.correlation.pearson_r is not None and b.correlation.pearson_r is not None:
        assert a.correlation.pearson_r == pytest.approx(b.correlation.pearson_r, rel=1e-9)
    if a.regression.slope is not None and b.regression.slope is not None:
        assert a.regression.slope == pytest.approx(b.regression.slope, rel=1e-9)
    assert a.n_pairs == b.n_pairs


@settings(max_examples=30, deadline=None)
@given(values=st.lists(FLOATS, min_size=3, max_size=12))
def test_p_values_bounded(values: list[float]) -> None:
    pairs = list(enumerate(values))
    r = yr(pairs)
    for p in (
        r.correlation.pearson_p_value,
        r.correlation.spearman_p_value,
        r.regression.slope_p_value,
    ):
        if p is not None:
            assert 0.0 <= p <= 1.0
    if r.regression.r_squared is not None:
        assert 0.0 <= r.regression.r_squared <= 1.0


def test_simple_linear_regression_refit_omitting_flagged() -> None:
    pairs = [(float(x), 2.0 * x + 1.0) for x in range(1, 11)] + [(5.0, 100.0)]
    r = yr(pairs, refit_omitting_flagged=True)
    assert r.refit_omitted_indices
    assert r.refit_regression is not None
    assert r.refit_regression.available
    assert any("Refit omitting flagged points" in n for n in r.notes)


def test_simple_linear_regression_refit_no_flagged_points_note() -> None:
    pairs = [(float(x), 2.0 * x + 1.0) for x in range(1, 6)]
    r = yr(pairs, refit_omitting_flagged=True)
    assert r.refit_regression is None
    assert any("No points are flagged; refit omitted." in n for n in r.notes)


def test_simple_linear_regression_refit_unavailable_influence_note() -> None:
    pairs = [(1.0, 2.0), (2.0, 4.0)]
    r = yr(pairs, refit_omitting_flagged=True)
    assert any(
        "Refit not possible: influence diagnostics are unavailable." in n
        for n in r.notes
    )


def test_simple_linear_regression_refit_iterative_multi_round(monkeypatch) -> None:
    from app.stats import simple_linear_regression as slr
    from app.stats.simple_linear_regression_models import (
        InfluenceDiagnostics,
        InfluencePoint,
    )

    calls = {"n": 0}

    def fake(fit, xs, reg_note):
        calls["n"] += 1
        n = len(xs) if xs is not None else 0
        pts = [InfluencePoint(leverage=0.1) for _ in range(n)]
        if calls["n"] <= 2:
            if n > 0:
                pts[-1] = InfluencePoint(leverage=0.1, leverage_flagged=True)
        return InfluenceDiagnostics(
            available=True,
            points=pts,
            standardized_residual_threshold=2.0,
            cooks_distance_threshold=1.0,
            leverage_threshold=0.5,
        )

    monkeypatch.setattr(slr, "compute_influence_diagnostics", fake)
    pairs = [(float(x), 2.0 * x + 1.0) for x in range(1, 7)]
    r = yr(pairs, refit_omitting_flagged=True, refit_max_rounds=5)
    assert any("Refit completed in 2 round(s)." in n for n in r.notes)


def test_simple_linear_regression_refit_round_cap_exhaustion(monkeypatch) -> None:
    from app.stats import simple_linear_regression as slr
    from app.stats.simple_linear_regression_models import (
        InfluenceDiagnostics,
        InfluencePoint,
    )

    def fake(fit, xs, reg_note):
        n = len(xs) if xs is not None else 0
        pts = [InfluencePoint(leverage=0.1) for _ in range(n)]
        if n > 0:
            pts[-1] = InfluencePoint(leverage=0.1, leverage_flagged=True)
        return InfluenceDiagnostics(
            available=True,
            points=pts,
            standardized_residual_threshold=2.0,
            cooks_distance_threshold=1.0,
            leverage_threshold=0.5,
        )

    monkeypatch.setattr(slr, "compute_influence_diagnostics", fake)
    pairs = [(float(x), 2.0 * x + 1.0) for x in range(1, 7)]
    r = yr(pairs, refit_omitting_flagged=True, refit_max_rounds=2)
    assert any(
        "Refit stopped after reaching the round cap of 2." in n
        for n in r.notes
    )
