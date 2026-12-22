from __future__ import annotations

import json
import math
from itertools import zip_longest

import numpy as np
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from scipy import stats

from app.stats.tamhane_t2 import (
    TamhaneT2Column,
    TamhaneT2Input,
    TamhaneT2InputError,
    TamhaneT2Params,
    TamhaneT2Result,
    compute_tamhane_t2,
)

Cell = float | None | str


def _cell(value: Cell) -> str | None:
    return value if value is None or isinstance(value, str) else str(value)


def _rows(columns: list[list[Cell]]) -> list[list[str | None]]:
    return [[_cell(value) for value in row] for row in zip_longest(*columns, fillvalue=None)]


def run_tamhane_t2(
    columns: list[list[Cell]],
    titles: list[str] | None = None,
    *,
    kind: str = "column",
    groups: list[str | None] | None = None,
    **params: object,
) -> TamhaneT2Result:
    resolved = TamhaneT2Params(**params)  # type: ignore[arg-type]
    if titles is None:
        titles = [f"G{index + 1}" for index in range(len(columns))]
    group_labels = groups if groups is not None else [None] * len(columns)
    return compute_tamhane_t2(
        TamhaneT2Input(
            table_id=1,
            table_name="Test",
            kind=kind,
            columns=[
                TamhaneT2Column(title=title, group=group)
                for title, group in zip(titles, group_labels, strict=True)
            ],
            rows=_rows(columns),
        ),
        resolved,
    )


def _close(left: float | None, right: float | None, *, rel: float = 1e-9) -> None:
    if left is None or right is None:
        assert left is right
        return
    assert left == pytest.approx(right, rel=rel, abs=1e-12)


def _sidak(p_value: float, family_size: int) -> float:
    if p_value >= 1.0:
        return 1.0
    if p_value <= 0.0:
        return 0.0
    return min(1.0, max(0.0, -math.expm1(family_size * math.log1p(-p_value))))


def _expected_pair(
    columns: list[list[float]], index_a: int, index_b: int, confidence_level: float
) -> dict[str, float]:
    means = [float(np.mean(column)) for column in columns]
    variances = [float(np.var(column, ddof=1)) for column in columns]
    sizes = [len(column) for column in columns]
    k = len(columns)
    family_size = k * (k - 1) // 2
    difference = means[index_a] - means[index_b]
    component_a = variances[index_a] / sizes[index_a]
    component_b = variances[index_b] / sizes[index_b]
    se_squared = component_a + component_b
    standard_error = math.sqrt(se_squared)
    df = (
        se_squared
        * se_squared
        / (
            component_a * component_a / (sizes[index_a] - 1)
            + component_b * component_b / (sizes[index_b] - 1)
        )
    )
    t_statistic = difference / standard_error
    raw_p = min(1.0, max(0.0, float(2.0 * stats.t.sf(abs(t_statistic), df))))
    p_value = _sidak(raw_p, family_size)
    alpha_prime = -math.expm1(math.log(confidence_level) / family_size)
    t_critical = float(stats.t.isf(alpha_prime / 2.0, df))
    half_width = t_critical * standard_error
    return {
        "mean_difference": difference,
        "standard_error": standard_error,
        "df": df,
        "t_statistic": t_statistic,
        "t_critical": t_critical,
        "p_value": p_value,
        "ci_lower": difference - half_width,
        "ci_upper": difference + half_width,
    }


def test_defaults_known_values_and_checklist() -> None:
    columns = [
        [1.0, 2.0, 3.0, 4.0],
        [2.0, 3.0, 4.0, 5.0],
        [3.0, 4.0, 5.0, 6.0],
    ]
    result = run_tamhane_t2(columns)
    assert result.params == TamhaneT2Params()
    assert result.params.alpha == 0.05
    assert result.params.confidence_level == 0.95
    assert [(g.group_index, g.title, g.column_indices) for g in result.groups] == [
        (0, "G1", [0]),
        (1, "G2", [1]),
        (2, "G3", [2]),
    ]
    assert [g.n for g in result.group_summaries] == [4, 4, 4]
    assert [g.mean for g in result.group_summaries] == pytest.approx([2.5, 3.5, 4.5])
    assert [g.variance for g in result.group_summaries] == pytest.approx([5 / 3] * 3)

    bartlett_ref = stats.bartlett(*columns)
    assert result.homogeneity.available is True
    assert result.homogeneity.statistic == pytest.approx(float(bartlett_ref.statistic))
    assert result.homogeneity.df == 2
    assert result.homogeneity.p_value == pytest.approx(float(bartlett_ref.pvalue))

    pairs = [(0, 1), (0, 2), (1, 2)]
    assert len(result.comparisons) == 3
    for index, (a, b) in enumerate(pairs):
        comparison = result.comparisons[index]
        assert comparison.available is True
        assert comparison.group_a_index == a
        assert comparison.group_b_index == b
        expected = _expected_pair(columns, a, b, 0.95)
        for field, value in expected.items():
            assert getattr(comparison, field) == pytest.approx(value)
        raw_p = float(2.0 * stats.t.sf(abs(expected["t_statistic"]), expected["df"]))
        assert raw_p <= expected["p_value"] <= min(1.0, 3.0 * raw_p + 1e-12)
        assert comparison.rejected is (expected["p_value"] <= 0.05)
        assert comparison.note is None

    assert [check.name for check in result.checks] == [
        "Numeric data",
        "At least 2 numeric values per group",
        "Nonzero variance in each comparison",
        "Approximately normal data",
        "Homogeneity of variance",
        "Multiple-comparison control",
        "Independent observations",
    ]
    assert all(
        check.status in {"passed", "warning", "failed", "not_applicable"} for check in result.checks
    )
    assert result.checks[0].status == "passed"
    assert result.checks[1].status == "passed"
    assert result.checks[2].status == "passed"
    assert result.checks[4].status == "not_applicable"
    assert "does not assume equal variances" in result.checks[4].detail
    assert "Bartlett's test p" in result.checks[4].detail
    assert result.checks[5].status == "not_applicable"
    assert "Dunn-Sidak" in result.checks[5].detail
    assert result.checks[6].status == "not_applicable"
    assert "Tamhane T2" in result.summary
    assert "Welch-Satterthwaite" in result.summary
    assert "Dunn-Sidak" in result.summary
    json.dumps(result.model_dump(), allow_nan=False)


def test_two_groups_sidak_reduces_to_unadjusted() -> None:
    columns = [[1.0, 2.0, 3.0, 4.0, 5.0], [10.0, 11.0, 12.0, 13.0, 14.0]]
    result = run_tamhane_t2(columns)
    assert len(result.comparisons) == 1
    comparison = result.comparisons[0]
    expected = _expected_pair(columns, 0, 1, 0.95)
    raw_p = float(2.0 * stats.t.sf(abs(expected["t_statistic"]), expected["df"]))
    assert comparison.p_value == pytest.approx(raw_p)
    assert comparison.t_critical == pytest.approx(expected["t_critical"])
    assert comparison.t_critical == pytest.approx(float(stats.t.isf(0.025, expected["df"])))
    assert comparison.rejected is (raw_p <= 0.05)


def test_unequal_sizes_and_variances_match_pairwise_welch_scipy() -> None:
    columns = [
        [1.0, 2.0, 3.0, 4.0, 5.0],
        [10.0, 20.0, 30.0],
        [100.0, 101.0, 102.0, 103.0],
    ]
    result = run_tamhane_t2(columns, alpha=0.05, confidence_level=0.90)
    pairs = [(0, 1), (0, 2), (1, 2)]
    assert len(result.comparisons) == 3
    dfs = []
    for index, (a, b) in enumerate(pairs):
        comparison = result.comparisons[index]
        expected = _expected_pair(columns, a, b, 0.90)
        dfs.append(expected["df"])
        assert comparison.available is True
        assert comparison.group_a_index == a
        assert comparison.group_b_index == b
        for field, value in expected.items():
            assert getattr(comparison, field) == pytest.approx(value)
        assert comparison.rejected is (expected["p_value"] <= 0.05)
        assert comparison.ci_lower is not None and comparison.ci_upper is not None
        assert comparison.mean_difference is not None
        assert comparison.ci_lower <= comparison.mean_difference <= comparison.ci_upper
    # Pair-specific Welch degrees of freedom are not all equal.
    assert len({round(df, 6) for df in dfs}) > 1


def test_alpha_and_confidence_level_are_independent() -> None:
    columns = [
        [1.0, 2.0, 3.0, 4.0],
        [2.0, 4.0, 5.0, 7.0],
        [8.0, 9.0, 10.0, 11.0],
    ]
    base = run_tamhane_t2(columns, alpha=0.05, confidence_level=0.95)
    wide = run_tamhane_t2(columns, alpha=0.05, confidence_level=0.99)
    strict = run_tamhane_t2(columns, alpha=0.0001, confidence_level=0.95)
    for base_c, wide_c, strict_c in zip(
        base.comparisons, wide.comparisons, strict.comparisons, strict=True
    ):
        _close(base_c.p_value, wide_c.p_value)
        _close(base_c.p_value, strict_c.p_value)
        _close(base_c.t_statistic, wide_c.t_statistic)
        _close(base_c.t_statistic, strict_c.t_statistic)
        _close(base_c.df, wide_c.df)
        _close(base_c.df, strict_c.df)
        _close(base_c.t_critical, strict_c.t_critical)
        assert wide_c.ci_lower is not None and base_c.ci_lower is not None
        assert wide_c.ci_upper is not None and base_c.ci_upper is not None
        assert wide_c.t_critical is not None and base_c.t_critical is not None
        assert wide_c.t_critical > base_c.t_critical
        assert wide_c.ci_lower < base_c.ci_lower
        assert wide_c.ci_upper > base_c.ci_upper
    base_rejected = [c.rejected for c in base.comparisons]
    strict_rejected = [c.rejected for c in strict.comparisons]
    assert any(base_rejected)
    assert strict_rejected.count(True) <= base_rejected.count(True)


def test_scale_and_shift_invariance() -> None:
    columns = [
        [1.0, 2.0, 2.5, 3.0, 3.5, 4.0],
        [5.0, 6.0, 6.5, 7.0, 7.5, 8.0],
        [2.0, 2.2, 2.4, 2.6, 2.8, 3.0],
    ]
    base = run_tamhane_t2(columns)
    scaled = run_tamhane_t2([[value * 8.0 for value in column] for column in columns])
    shifted = run_tamhane_t2([[value + 42.0 for value in column] for column in columns])
    for other in (scaled, shifted):
        for left, right in zip(base.comparisons, other.comparisons, strict=True):
            _close(left.df, right.df)
            _close(left.t_statistic, right.t_statistic)
            _close(left.p_value, right.p_value)
            _close(left.t_critical, right.t_critical)
    for left, right in zip(base.comparisons, scaled.comparisons, strict=True):
        _close(
            left.mean_difference,
            None if right.mean_difference is None else right.mean_difference / 8.0,
        )
        _close(
            left.standard_error,
            None if right.standard_error is None else right.standard_error / 8.0,
        )
        _close(left.ci_lower, None if right.ci_lower is None else right.ci_lower / 8.0)
        _close(left.ci_upper, None if right.ci_upper is None else right.ci_upper / 8.0)
    for left, right in zip(base.comparisons, shifted.comparisons, strict=True):
        _close(left.mean_difference, right.mean_difference)
        _close(left.ci_lower, right.ci_lower)
        _close(left.ci_upper, right.ci_upper)
    assert base.group_summaries[0].variance is not None
    assert scaled.group_summaries[0].variance is not None
    assert scaled.group_summaries[0].variance == pytest.approx(
        base.group_summaries[0].variance * 64.0
    )


def test_grouped_pooling_blank_titles_and_direction() -> None:
    result = run_tamhane_t2(
        [[1.0, 2.0], [3.0, 4.0], [10.0, 11.0], [12.0, 13.0]],
        titles=["A1", "A2", "B1", "B2"],
        kind="grouped",
        groups=["Set A", "Set A", "Set B", "Set B"],
    )
    assert [(g.title, g.column_indices) for g in result.groups] == [
        ("Set A", [0, 1]),
        ("Set B", [2, 3]),
    ]
    assert [g.n for g in result.group_summaries] == [4, 4]
    assert len(result.comparisons) == 1
    comparison = result.comparisons[0]
    assert comparison.available is True
    assert comparison.mean_difference == pytest.approx(2.5 - 11.5)
    # The CI must contain the mean difference.
    assert comparison.ci_lower is not None and comparison.ci_upper is not None
    assert comparison.ci_lower < -9.0 < comparison.ci_upper

    reversed_groups = run_tamhane_t2(
        [[10.0, 11.0], [12.0, 13.0], [1.0, 2.0], [3.0, 4.0]],
        titles=["B1", "B2", "A1", "A2"],
        kind="grouped",
        groups=["Set B", "Set B", "Set A", "Set A"],
    )
    reversed_comparison = reversed_groups.comparisons[0]
    assert reversed_comparison.mean_difference == pytest.approx(
        -(comparison.mean_difference or 0.0)
    )
    assert reversed_comparison.t_statistic == pytest.approx(-(comparison.t_statistic or 0.0))
    assert reversed_comparison.p_value == pytest.approx(comparison.p_value or 0.0)
    assert reversed_comparison.df == pytest.approx(comparison.df or 0.0)
    assert reversed_comparison.ci_lower == pytest.approx(-(comparison.ci_upper or 0.0))
    assert reversed_comparison.ci_upper == pytest.approx(-(comparison.ci_lower or 0.0))

    blank = run_tamhane_t2([[1.0, 2.0, 3.0], [4.0, 5.0, 6.0]], titles=["", " "])
    assert [g.title for g in blank.groups] == ["Column 1", "Column 2"]


def test_wrong_kinds_and_too_few_groups_are_input_errors() -> None:
    with pytest.raises(TamhaneT2InputError, match="Column and Grouped"):
        run_tamhane_t2([[1.0, 2.0], [3.0, 4.0]], kind="xy")
    with pytest.raises(TamhaneT2InputError, match="At least two groups"):
        run_tamhane_t2([[1.0, 2.0, 3.0]])


def test_unavailable_cases_and_mixed_pair_availability() -> None:
    single = run_tamhane_t2([[1.0, 2.0, 3.0, 4.0], [5.0]])
    assert len(single.comparisons) == 1
    assert single.comparisons[0].available is False
    assert single.comparisons[0].p_value is None
    assert single.comparisons[0].df is None
    assert single.comparisons[0].note == "Every group requires at least 2 numeric values"
    assert single.checks[1].status == "warning"
    assert single.checks[2].status == "warning"
    assert "could not compute any pairwise comparisons" in single.summary

    empty = run_tamhane_t2([[1.0, 2.0, 3.0], [None, None, None]])
    assert empty.group_summaries[1].n == 0
    assert empty.comparisons[0].available is False
    assert empty.comparisons[0].note == "Every group requires at least 2 numeric values"
    assert empty.checks[1].status == "failed"

    constant = run_tamhane_t2([[7.0] * 5, [9.0] * 5])
    assert constant.comparisons[0].available is False
    assert constant.comparisons[0].note == (
        "Both groups have zero variance; Tamhane T2 comparison is undefined"
    )
    assert constant.homogeneity.available is False
    assert constant.checks[2].status == "warning"

    varied = run_tamhane_t2([[7.0] * 5, [1.0, 2.0, 3.0, 4.0], [10.0, 11.0, 12.0, 13.0, 14.0]])
    assert all(comparison.available for comparison in varied.comparisons)
    # Pairs with a constant group use the varied group's n - 1 degrees of freedom.
    assert varied.comparisons[0].df == pytest.approx(3.0)
    assert varied.comparisons[1].df == pytest.approx(4.0)
    assert varied.homogeneity.available is False
    assert varied.checks[4].status == "not_applicable"

    mixed = run_tamhane_t2([[7.0] * 5, [9.0] * 4, [1.0, 2.0, 3.0, 4.0]])
    assert [comparison.available for comparison in mixed.comparisons] == [
        False,
        True,
        True,
    ]
    assert mixed.comparisons[0].note == (
        "Both groups have zero variance; Tamhane T2 comparison is undefined"
    )
    assert mixed.comparisons[1].df == pytest.approx(3.0)
    assert mixed.comparisons[2].df == pytest.approx(3.0)
    # The Dunn-Sidak family still counts all k(k - 1) / 2 pairs.
    available = mixed.comparisons[1]
    assert available.t_statistic is not None and available.df is not None
    raw_p = float(2.0 * stats.t.sf(abs(available.t_statistic), available.df))
    assert available.p_value == pytest.approx(_sidak(raw_p, 3))
    assert mixed.checks[2].status == "warning"
    assert "2 pairwise comparison(s) were computed" in mixed.summary
    assert "1 comparison(s) were unavailable" in mixed.summary

    for result in (single, empty, constant, varied, mixed):
        dumped = json.dumps(result.model_dump(), allow_nan=False)
        assert "NaN" not in dumped and "Infinity" not in dumped


def test_mixed_cells_checks_and_warnings() -> None:
    result = run_tamhane_t2(
        [
            [1.0, 2.0, 3.0, 4.0, 5.0],
            [2.0, None, "bad", 4.0, 6.0, 8.0],
            [10.0, 11.0, 12.0, 13.0, 14.0],
        ],
        alpha=0.01,
    )
    summary = result.group_summaries[1]
    assert summary.n == 4
    assert summary.missing == 1
    assert summary.non_numeric == 1
    assert summary.notes
    assert result.checks[0].status == "warning"
    adjustment_check = next(
        check for check in result.checks if check.name == "Multiple-comparison control"
    )
    assert adjustment_check.status == "not_applicable"
    assert "family-wise" in adjustment_check.detail

    heterogeneous = run_tamhane_t2(
        [
            [10.0, 10.05, 9.95, 10.0],
            [0.0, 100.0, 200.0, 300.0],
            [50.0, 55.0, 60.0, 65.0],
        ]
    )
    homogeneity_check = next(
        check for check in heterogeneous.checks if check.name == "Homogeneity of variance"
    )
    assert heterogeneous.homogeneity.p_value is not None
    assert heterogeneous.homogeneity.p_value < 0.05
    assert homogeneity_check.status == "not_applicable"
    assert "does not assume equal variances" in homogeneity_check.detail
    assert "Bartlett's test p" in homogeneity_check.detail

    non_normal = run_tamhane_t2(
        [
            [0.0, 0.0, 0.0, 100.0],
            [1.0, 2.0, 3.0, 4.0],
            [10.0, 11.0, 12.0, 13.0],
        ]
    )
    distribution_check = next(
        check for check in non_normal.checks if check.name == "Approximately normal data"
    )
    assert non_normal.group_summaries[0].normality.available is True
    assert non_normal.group_summaries[0].normality.p_value is not None
    assert non_normal.group_summaries[0].normality.p_value < 0.05
    assert distribution_check.status == "warning"


def test_extreme_and_tiny_values_keep_strict_json() -> None:
    huge = run_tamhane_t2(
        [
            [1e308, 1.1e308, 0.9e308],
            [-1e308, -1.1e308, -0.9e308],
            [1e307, 1.2e307, 1.1e307],
        ]
    )
    tiny = run_tamhane_t2(
        [
            [1e-200, 2e-200, 3e-200, 4e-200],
            [5e-200, 6e-200, 7e-200, 8e-200],
            [9e-200, 10e-200, 11e-200, 12e-200],
        ]
    )
    for result in (huge, tiny):
        dumped = json.dumps(result.model_dump(), allow_nan=False)
        assert "NaN" not in dumped and "Infinity" not in dumped
        for comparison in result.comparisons:
            assert comparison.available is True
            assert comparison.t_statistic is not None and math.isfinite(comparison.t_statistic)
            assert comparison.df is not None and math.isfinite(comparison.df)
            assert comparison.t_critical is not None and math.isfinite(comparison.t_critical)
            assert comparison.p_value is not None and 0.0 <= comparison.p_value <= 1.0
            for value in (
                comparison.mean_difference,
                comparison.standard_error,
                comparison.ci_lower,
                comparison.ci_upper,
            ):
                assert value is None or math.isfinite(value)


@given(
    columns=st.lists(
        st.lists(
            st.floats(
                min_value=-1e6,
                max_value=1e6,
                allow_nan=False,
                allow_infinity=False,
                width=32,
            ),
            min_size=2,
            max_size=8,
        ),
        min_size=2,
        max_size=5,
    ),
    alpha=st.sampled_from([0.001, 0.01, 0.05, 0.1]),
    confidence_level=st.sampled_from([0.8, 0.9, 0.95, 0.99]),
)
@settings(max_examples=50, deadline=None)
def test_hypothesis_finite_bounds_and_json_safety(
    columns: list[list[float]], alpha: float, confidence_level: float
) -> None:
    result = run_tamhane_t2(columns, alpha=alpha, confidence_level=confidence_level)
    dumped = json.dumps(result.model_dump(), allow_nan=False)
    assert "NaN" not in dumped and "Infinity" not in dumped
    family_size = len(columns) * (len(columns) - 1) // 2
    for comparison in result.comparisons:
        if comparison.available:
            assert comparison.note is None
            assert comparison.df is not None and comparison.df > 0.0
            assert comparison.t_critical is not None and comparison.t_critical > 0.0
            assert comparison.t_statistic is not None and math.isfinite(comparison.t_statistic)
            assert comparison.p_value is not None and 0.0 <= comparison.p_value <= 1.0
            assert comparison.rejected is (comparison.p_value <= alpha)
            raw_p = float(2.0 * stats.t.sf(abs(comparison.t_statistic), comparison.df))
            assert raw_p <= comparison.p_value + 1e-9
            assert comparison.p_value <= min(1.0, family_size * raw_p) + 1e-9
            if comparison.ci_lower is not None and comparison.ci_upper is not None:
                assert comparison.ci_lower <= comparison.ci_upper
                if comparison.mean_difference is not None:
                    tolerance = 1e-9 * max(1.0, abs(comparison.mean_difference))
                    assert comparison.ci_lower <= comparison.mean_difference + tolerance
                    assert comparison.mean_difference <= comparison.ci_upper + tolerance
        else:
            assert comparison.note
            assert comparison.df is None
            assert comparison.t_statistic is None
            assert comparison.t_critical is None
            assert comparison.p_value is None
            assert comparison.rejected is None
    for group in result.group_summaries:
        for value in (group.mean, group.sd, group.variance, group.median):
            assert value is None or math.isfinite(value)
