from __future__ import annotations

import json
import math

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from app.stats.descriptive import (
    ColumnStats,
    DescriptiveInput,
    DescriptiveInputError,
    DescriptiveParams,
    compute_descriptive,
)


def run_values(values: list[float | None | str], **params: object) -> ColumnStats:
    resolved = DescriptiveParams(**params)  # type: ignore[arg-type]
    rows: list[list[str | None]] = []
    for value in values:
        if value is None or isinstance(value, str):
            rows.append([value])
        else:
            rows.append([str(value)])
    result = compute_descriptive(
        DescriptiveInput(
            table_id=1,
            table_name="Test",
            kind="column",
            column_titles=["Col"],
            rows=rows,
        ),
        resolved,
    )
    return result.columns[0]


def run_rows(titles: list[str], rows: list[list[str | None]], **params: object):
    return compute_descriptive(
        DescriptiveInput(
            table_id=1,
            table_name="Test",
            kind="column",
            column_titles=titles,
            rows=rows,
        ),
        DescriptiveParams(**params),  # type: ignore[arg-type]
    )


def test_empty_and_non_numeric_cells() -> None:
    column = run_values(["", None, "abc", "NaN", "inf", "-Inf", "1.5"])
    assert column.n == 1
    assert column.missing == 2
    assert column.non_numeric == 4
    assert column.mean == 1.5
    assert column.sd is None
    assert column.ci_lower is None and column.ci_upper is None
    assert column.geometric_mean == pytest.approx(1.5)
    assert column.shapiro_wilk.available is False
    assert column.grubbs.available is False
    assert any("non-numeric" in note for note in column.notes)

    result = run_rows(["Col"], [[None], ["abc"], ["1"]])
    numeric_check = result.checks[0]
    assert numeric_check.name == "Numeric data"
    assert numeric_check.status == "warning"
    assert '"Col" (1)' in numeric_check.detail
    json.dumps(result.model_dump(), allow_nan=False)


def test_empty_column_has_clear_messages() -> None:
    result = run_rows(["Empty"], [[None], [""]])
    column = result.columns[0]
    assert column.n == 0
    assert column.mean is None
    assert column.frequency == []
    assert column.qq == []
    assert column.shapiro_wilk.available is False
    assert column.shapiro_wilk.note == "No numeric values"
    assert column.grubbs.available is False
    assert "no numeric values" in result.summary
    statuses = {check.name: check.status for check in result.checks}
    assert statuses["At least 3 numeric values per column"] == "failed"
    assert statuses["At least 4 numeric values for kurtosis"] == "not_applicable"
    assert statuses["At least 8 numeric values for D'Agostino K²"] == "not_applicable"
    assert statuses["Approximately normal data for Grubbs test"] == "not_applicable"


def test_single_value_and_two_values() -> None:
    single = run_values([5])
    assert single.n == 1
    assert single.mean == 5
    assert single.sd is None
    assert single.sem is None
    assert single.ci_lower is None
    assert single.geometric_mean == pytest.approx(5.0)
    assert single.skewness is None
    assert single.kurtosis is None
    assert single.shapiro_wilk.available is False
    assert single.shapiro_wilk.note == "Requires at least 3 numeric values"
    assert single.grubbs.available is False
    assert len(single.frequency) == 1
    assert single.frequency[0].lower == 5
    assert single.frequency[0].upper == 5
    assert single.frequency[0].count == 1
    assert any("Confidence interval" in note for note in single.notes)

    pair = run_values([1, 3])
    assert pair.n == 2
    assert pair.mean == 2
    assert pair.sd == pytest.approx(math.sqrt(2))
    assert pair.sem == pytest.approx(1.0)
    assert pair.ci_lower is not None and pair.ci_lower < 2
    assert pair.ci_upper is not None and pair.ci_upper > 2
    assert pair.skewness is None
    assert pair.kurtosis is None
    assert len(pair.qq) == 2
    assert pair.shapiro_wilk.available is False
    assert pair.grubbs.available is False


def test_constant_column() -> None:
    column = run_values([4, 4, 4, 4, 4])
    assert column.n == 5
    assert column.sd == 0
    assert column.sem == 0
    assert column.ci_lower == 4 and column.ci_upper == 4
    assert column.cv_percent == 0
    assert column.skewness is None
    assert column.kurtosis is None
    assert column.geometric_mean == 4
    assert column.frequency[0].lower == 4
    assert column.frequency[0].upper == 4
    assert column.frequency[0].count == 5
    assert column.qq == []
    for test in (
        column.shapiro_wilk,
        column.d_agostino_k2,
        column.kolmogorov_smirnov,
    ):
        assert test.available is False
        assert test.statistic is None
        assert test.p_value is None
        assert test.note == "All values are identical; normality test is not meaningful"
    assert column.anderson_darling.available is False
    assert column.anderson_darling.note
    assert column.grubbs.available is False
    assert column.grubbs.note == "All values are identical; Grubbs test is undefined"
    assert any("constant" in note for note in column.notes)
    assert any("identical" in note for note in column.notes)


def test_zero_mean_and_non_positive_geometric_mean() -> None:
    zero_mean = run_values([-1, 1])
    assert zero_mean.mean == 0
    assert zero_mean.cv_percent is None
    assert any("mean is zero" in note for note in zero_mean.notes)
    assert zero_mean.geometric_mean is None

    negative = run_values([-1, 2, 3])
    assert negative.geometric_mean is None
    assert any("positive" in note for note in negative.notes)

    with_zero = run_values([0, 1, 2])
    assert with_zero.geometric_mean is None

    positive = run_values([1, 2, 4])
    assert positive.geometric_mean == pytest.approx(2.0)

    result = run_rows(["Zero mean"], [["-1"], ["1"]])
    statuses = {check.name: check.status for check in result.checks}
    assert statuses["Nonzero mean for coefficient of variation"] == "warning"
    assert statuses["Positive values for geometric mean"] == "warning"


def test_ties_use_asymptotic_ks() -> None:
    series = [1, 1, 1, 2, 2, 2, 3, 3, 3, 4, 4, 5]
    column = run_values(series)
    assert column.kolmogorov_smirnov.available
    assert column.kolmogorov_smirnov.p_value == pytest.approx(0.8707623851465134, rel=1e-8)
    assert column.kolmogorov_smirnov.note is not None
    assert "Ties" in column.kolmogorov_smirnov.note
    assert any("asymptotic" in note for note in column.notes)


def test_ragged_rows_treat_missing_cells_as_missing() -> None:
    result = run_rows(["A", "B"], [["1"], ["2", "3"], ["4"]])
    first, second = result.columns
    assert first.n == 3 and first.missing == 0
    assert second.n == 1 and second.missing == 2
    assert second.mean == 3


def test_params_are_echoed_and_affect_results() -> None:
    values = [1, 2, 3, 4, 5, 6, 7, 8, 9, 100]
    narrow = run_values(values, confidence_level=0.9, frequency_bins=3, alpha=0.01)
    wide = run_values(values, confidence_level=0.99, frequency_bins=5, alpha=0.05)
    assert narrow.ci_lower is not None and narrow.ci_upper is not None
    assert wide.ci_lower is not None and wide.ci_upper is not None
    assert (narrow.ci_upper - narrow.ci_lower) < (wide.ci_upper - wide.ci_lower)
    assert len(narrow.frequency) == 3
    assert len(wide.frequency) == 5
    assert narrow.grubbs.alpha == 0.01
    assert wide.grubbs.alpha == 0.05
    assert narrow.grubbs.critical_value is not None
    assert wide.grubbs.critical_value is not None
    assert narrow.grubbs.critical_value > wide.grubbs.critical_value
    assert narrow.grubbs.p_value == pytest.approx(wide.grubbs.p_value or 0.0)

    result = run_rows(["A"], [["1"], ["2"], ["3"]], alpha=0.1)
    assert result.params == DescriptiveParams(alpha=0.1)


def test_frequency_bins_edge_cases() -> None:
    column = run_values([1, 2, 3, 4, 5], frequency_bins=1)
    assert len(column.frequency) == 1
    assert column.frequency[0].count == 5
    assert column.frequency[0].lower == 1
    assert column.frequency[0].upper == 5


def test_rejects_non_column_tables_and_empty_schema() -> None:
    for kind in ("xy", "grouped"):
        with pytest.raises(DescriptiveInputError, match="Column tables"):
            compute_descriptive(
                DescriptiveInput(
                    table_id=1,
                    table_name="Not column",
                    kind=kind,
                    column_titles=["A"],
                    rows=[["1"]],
                ),
                DescriptiveParams(),
            )
    with pytest.raises(DescriptiveInputError, match="no columns"):
        compute_descriptive(
            DescriptiveInput(
                table_id=1,
                table_name="No columns",
                kind="column",
                column_titles=[],
                rows=[],
            ),
            DescriptiveParams(),
        )


def test_extreme_finite_values_remain_json_safe() -> None:
    constant = run_values([1e308, 1e308])
    assert constant.mean == pytest.approx(1e308)
    assert constant.sd == 0
    assert constant.ci_lower == constant.ci_upper == pytest.approx(1e308)

    symmetric = run_values([1e308, -1e308])
    assert symmetric.mean == 0
    assert symmetric.sd == pytest.approx(math.sqrt(2) * 1e308)
    assert symmetric.ci_lower is None and symmetric.ci_upper is None
    assert symmetric.cv_percent is None
    assert any("Confidence interval exceeds" in note for note in symmetric.notes)

    overflow_sd = run_values([1.7e308, -1.7e308, 1.7e308])
    assert overflow_sd.sd is None
    assert overflow_sd.sem is not None and math.isfinite(overflow_sd.sem)
    assert overflow_sd.cv_percent == pytest.approx(346.4101615137755)
    assert overflow_sd.shapiro_wilk.available
    assert overflow_sd.grubbs.available
    assert overflow_sd.grubbs.statistic == pytest.approx(2 / math.sqrt(3))
    assert any("Standard deviation exceeds" in note for note in overflow_sd.notes)
    # Available results remain finite even when some statistics are unrepresentable.
    for value in (
        overflow_sd.mean,
        overflow_sd.sem,
        overflow_sd.cv_percent,
        overflow_sd.skewness,
        overflow_sd.grubbs.statistic,
        overflow_sd.grubbs.p_value,
    ):
        assert value is None or math.isfinite(value)

    tiny = run_values([5e-324, 2e-320, 3e-320, 4])
    assert tiny.mean == pytest.approx(1.0)
    assert tiny.sd == pytest.approx(2.0)
    assert tiny.geometric_mean is not None
    assert math.isfinite(tiny.geometric_mean)

    result = run_rows(
        ["Extreme"],
        [["1.7e308"], ["-1.7e308"], ["1.7e308"]],
        alpha=5e-324,
    )
    json.dumps(result.model_dump(), allow_nan=False)
    assert result.columns[0].grubbs.available is False
    assert result.columns[0].grubbs.note is not None
    assert all(bin_.count >= 0 for bin_ in result.columns[0].frequency)
    assert sum(bin_.count for bin_ in result.columns[0].frequency) == 3


def test_cv_is_stable_under_cancellation() -> None:
    values = [1.0, -1.0, 1.401298464324817e-45]
    forward = run_values(values)
    backward = run_values(list(reversed(values)))
    assert forward.cv_percent == pytest.approx(2.14087153905894e47, rel=1e-8)
    assert backward.cv_percent is not None
    assert backward.cv_percent == pytest.approx(forward.cv_percent, rel=1e-8)


def test_checks_and_plain_language_summary() -> None:
    normal = [2.1, 3.4, 1.8, 2.9, 3.2, 2.5, 4.1, 2.2, 3.0, 2.7, 1.9, 3.8, 2.4, 3.1, 2.8]
    normal_result = run_rows(["Normal"], [[str(v)] for v in normal])
    assert all(check.status == "passed" for check in normal_result.checks)
    assert '"Normal"' in normal_result.summary
    assert "n = 15" in normal_result.summary
    assert "Shapiro-Wilk" in normal_result.summary
    assert "Grubbs test" in normal_result.summary

    skewed = [1.0, 1.1, 1.2, 1.3, 1.4, 1.5, 1.6, 1.7, 1.8, 1.9, 2.0, 25.0]
    skewed_result = run_rows(["Skewed"], [[str(v)] for v in skewed])
    normality_check = next(
        c for c in skewed_result.checks if c.name == "Approximately normal data for Grubbs test"
    )
    assert normality_check.status == "warning"
    assert '"Skewed"' in normality_check.detail
    assert "outlier detected" in skewed_result.summary
    assert "evidence of non-normality" in skewed_result.summary


SCALARS = (
    "min",
    "q1",
    "median",
    "q3",
    "max",
    "mean",
    "sd",
    "sem",
    "ci_lower",
    "ci_upper",
    "cv_percent",
    "skewness",
    "kurtosis",
    "geometric_mean",
)


def _optional_close(
    left: float | None,
    right: float | None,
    *,
    rel: float = 1e-8,
    abs_: float = 1e-9,
) -> None:
    if left is None or right is None:
        assert left is right
        return
    assert left == pytest.approx(right, rel=rel, abs=abs_)


def _p_close(left: float | None, right: float | None) -> None:
    # Tail probabilities can be very sensitive to tiny summation-order differences.
    _optional_close(left, right, rel=1e-4, abs_=1e-6)


FLOATS = st.floats(
    min_value=-1000,
    max_value=1000,
    allow_nan=False,
    allow_infinity=False,
    allow_subnormal=False,
)


@settings(max_examples=50, deadline=None)
@given(values=st.lists(FLOATS, min_size=3, max_size=20))
def test_properties_permutation_invariance(values: list[float]) -> None:
    first = run_values(values)
    second = run_values(list(reversed(values)))
    for field in SCALARS:
        _optional_close(getattr(first, field), getattr(second, field))
    assert [b.count for b in first.frequency] == [b.count for b in second.frequency]
    for a_bin, b_bin in zip(first.frequency, second.frequency, strict=True):
        _optional_close(a_bin.lower, b_bin.lower)
        _optional_close(a_bin.upper, b_bin.upper)
    assert len(first.qq) == len(second.qq)
    for a_point, b_point in zip(first.qq, second.qq, strict=True):
        _optional_close(a_point.theoretical, b_point.theoretical)
        _optional_close(a_point.sample, b_point.sample)

    assert first.shapiro_wilk.available == second.shapiro_wilk.available
    if first.shapiro_wilk.available:
        _optional_close(first.shapiro_wilk.statistic, second.shapiro_wilk.statistic)
        _p_close(first.shapiro_wilk.p_value, second.shapiro_wilk.p_value)
    assert first.d_agostino_k2.available == second.d_agostino_k2.available
    if first.d_agostino_k2.available:
        _optional_close(first.d_agostino_k2.statistic, second.d_agostino_k2.statistic)
        _p_close(first.d_agostino_k2.p_value, second.d_agostino_k2.p_value)
    assert first.kolmogorov_smirnov.available == second.kolmogorov_smirnov.available
    if first.kolmogorov_smirnov.available:
        _optional_close(first.kolmogorov_smirnov.statistic, second.kolmogorov_smirnov.statistic)
        _optional_close(first.kolmogorov_smirnov.p_value, second.kolmogorov_smirnov.p_value)
    assert first.anderson_darling.available == second.anderson_darling.available
    if first.anderson_darling.available:
        _optional_close(first.anderson_darling.statistic, second.anderson_darling.statistic)
    assert first.grubbs.available == second.grubbs.available
    if first.grubbs.available:
        _optional_close(first.grubbs.statistic, second.grubbs.statistic)
        _optional_close(first.grubbs.critical_value, second.grubbs.critical_value)
        _p_close(first.grubbs.p_value, second.grubbs.p_value)
        # Tied maximum deviations may select a different tied row/value.
        if first.grubbs.value is not None and second.grubbs.value is not None:
            if first.mean is not None and second.mean is not None:
                _optional_close(
                    abs(first.grubbs.value - first.mean),
                    abs(second.grubbs.value - second.mean),
                )
        assert first.grubbs.is_outlier is second.grubbs.is_outlier


@settings(max_examples=80, deadline=None)
@given(values=st.lists(FLOATS, min_size=2, max_size=25))
def test_properties_p_values_ci_and_counts(values: list[float]) -> None:
    column = run_values(values)
    assert column.n == len(values)
    if column.mean is not None and column.ci_lower is not None and column.ci_upper is not None:
        epsilon = 1e-9 * max(1.0, abs(column.mean))
        assert column.ci_lower - epsilon <= column.mean <= column.ci_upper + epsilon
    for test in (
        column.shapiro_wilk,
        column.d_agostino_k2,
        column.kolmogorov_smirnov,
    ):
        if test.available:
            assert test.statistic is not None
            assert test.p_value is not None
            assert 0.0 <= test.p_value <= 1.0
            assert test.statistic >= 0.0 or test is column.shapiro_wilk
        else:
            assert test.statistic is None
            assert test.p_value is None
            assert test.note
    if column.anderson_darling.available:
        assert column.anderson_darling.statistic is not None
        assert column.anderson_darling.statistic >= 0.0
    if column.grubbs.available:
        assert column.grubbs.p_value is not None
        assert 0.0 <= column.grubbs.p_value <= 1.0
        assert column.grubbs.statistic is not None
        assert column.grubbs.critical_value is not None
        assert column.grubbs.is_outlier == (column.grubbs.statistic > column.grubbs.critical_value)
    assert sum(bin_.count for bin_ in column.frequency) == column.n
    assert len(column.qq) in (0, column.n)
    if column.sd is not None and column.sd > 0:
        assert len(column.qq) == column.n
    json.dumps(column.model_dump(), allow_nan=False)
