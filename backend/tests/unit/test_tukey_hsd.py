from __future__ import annotations

import json
import math
from itertools import zip_longest

import numpy as np
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from scipy import stats

from app.stats.tukey_hsd import (
    TukeyHsdColumn,
    TukeyHsdInput,
    TukeyHsdInputError,
    TukeyHsdParams,
    TukeyHsdResult,
    compute_tukey_hsd,
)

Cell = float | None | str


def _cell(value: Cell) -> str | None:
    return value if value is None or isinstance(value, str) else str(value)


def _rows(columns: list[list[Cell]]) -> list[list[str | None]]:
    return [[_cell(value) for value in row] for row in zip_longest(*columns, fillvalue=None)]


def run_tukey(
    columns: list[list[Cell]],
    titles: list[str] | None = None,
    *,
    kind: str = "column",
    groups: list[str | None] | None = None,
    **params: object,
) -> TukeyHsdResult:
    resolved = TukeyHsdParams(**params)  # type: ignore[arg-type]
    if titles is None:
        titles = [f"G{index + 1}" for index in range(len(columns))]
    group_labels = groups if groups is not None else [None] * len(columns)
    return compute_tukey_hsd(
        TukeyHsdInput(
            table_id=1,
            table_name="Test",
            kind=kind,
            columns=[
                TukeyHsdColumn(title=title, group=group)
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


def test_defaults_known_values_and_checklist() -> None:
    columns = [
        [1.0, 2.0, 3.0, 4.0],
        [2.0, 3.0, 4.0, 5.0],
        [3.0, 4.0, 5.0, 6.0],
    ]
    result = run_tukey(columns)
    assert result.params == TukeyHsdParams()
    assert result.params.alpha == 0.05
    assert result.params.confidence_level == 0.95
    assert [(g.group_index, g.title, g.column_indices) for g in result.groups] == [
        (0, "G1", [0]),
        (1, "G2", [1]),
        (2, "G3", [2]),
    ]
    assert [g.n for g in result.group_summaries] == [4, 4, 4]
    assert [g.mean for g in result.group_summaries] == [2.5, 3.5, 4.5]
    assert result.group_summaries[0].sd == pytest.approx(math.sqrt(5.0 / 3.0))

    mse = 15.0 / 9.0
    anova = result.anova
    assert anova.available is True
    assert anova.mse == pytest.approx(mse)
    assert anova.df == 9
    assert anova.total_n == 12
    assert anova.num_groups == 3
    q_critical = float(stats.studentized_range.isf(0.05, 3, 9))
    assert anova.q_critical == pytest.approx(q_critical)
    assert anova.note is None

    bartlett_ref = stats.bartlett(*columns)
    assert result.homogeneity.available is True
    assert result.homogeneity.statistic == pytest.approx(float(bartlett_ref.statistic))
    assert result.homogeneity.df == 2
    assert result.homogeneity.p_value == pytest.approx(float(bartlett_ref.pvalue))

    assert len(result.comparisons) == 3
    first = result.comparisons[0]
    assert (first.group_a_title, first.group_b_title) == ("G1", "G2")
    assert first.available is True
    assert first.mean_difference == pytest.approx(-1.0)
    se = math.sqrt(mse / 2.0 * (1 / 4 + 1 / 4))
    assert first.standard_error == pytest.approx(se)
    q_statistic = 1.0 / se
    assert first.q_statistic == pytest.approx(q_statistic)
    expected_p = float(stats.studentized_range.sf(q_statistic, 3, 9))
    assert first.p_value == pytest.approx(expected_p)
    assert first.rejected is (expected_p <= 0.05)
    half_width = q_critical * se
    assert first.ci_lower == pytest.approx(-1.0 - half_width)
    assert first.ci_upper == pytest.approx(-1.0 + half_width)
    assert first.note is None

    assert [check.name for check in result.checks] == [
        "Numeric data",
        "At least 2 numeric values per group",
        "Nonzero variability",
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
    assert result.checks[5].status == "not_applicable"
    assert result.checks[6].status == "not_applicable"
    assert "Tukey HSD" in result.summary
    assert "MSE" in result.summary
    json.dumps(result.model_dump(), allow_nan=False)


def test_unequal_sample_sizes_match_scipy_studentized_range() -> None:
    columns = [
        [1.0, 2.0, 3.0, 4.0, 5.0],
        [10.0, 11.0, 12.0],
        [20.0, 21.0, 22.0, 23.0],
    ]
    result = run_tukey(columns, alpha=0.05, confidence_level=0.90)
    k = 3
    df = 12 - k
    means = [float(np.mean(column)) for column in columns]
    ss_within = sum(
        float(np.sum((np.asarray(c) - m) ** 2)) for c, m in zip(columns, means, strict=True)
    )
    mse = ss_within / df
    assert result.anova.mse == pytest.approx(mse)
    assert result.anova.df == df
    q_critical = float(stats.studentized_range.isf(0.10, k, df))
    assert result.anova.q_critical == pytest.approx(q_critical)

    sizes = [len(column) for column in columns]
    pairs = [(0, 1), (0, 2), (1, 2)]
    assert len(result.comparisons) == 3
    for index, (a, b) in enumerate(pairs):
        comparison = result.comparisons[index]
        difference = means[a] - means[b]
        se = math.sqrt(mse / 2.0 * (1 / sizes[a] + 1 / sizes[b]))
        q_statistic = abs(difference) / se
        p_value = float(stats.studentized_range.sf(q_statistic, k, df))
        assert comparison.available is True
        assert comparison.group_a_index == a
        assert comparison.group_b_index == b
        assert comparison.mean_difference == pytest.approx(difference)
        assert comparison.standard_error == pytest.approx(se)
        assert comparison.q_statistic == pytest.approx(q_statistic)
        assert comparison.p_value == pytest.approx(p_value)
        assert comparison.rejected is (p_value <= 0.05)
        assert comparison.ci_lower == pytest.approx(difference - q_critical * se)
        assert comparison.ci_upper == pytest.approx(difference + q_critical * se)
        assert comparison.ci_lower is not None and comparison.ci_upper is not None
        assert comparison.mean_difference is not None
        assert comparison.ci_lower <= comparison.mean_difference <= comparison.ci_upper


def test_alpha_and_confidence_level_are_independent() -> None:
    columns = [[1.0, 2.0, 3.0, 4.0], [2.0, 4.0, 5.0, 7.0], [8.0, 9.0, 10.0, 11.0]]
    base = run_tukey(columns, alpha=0.05, confidence_level=0.95)
    wide = run_tukey(columns, alpha=0.05, confidence_level=0.99)
    strict = run_tukey(columns, alpha=0.0001, confidence_level=0.95)
    for base_c, wide_c, strict_c in zip(
        base.comparisons, wide.comparisons, strict.comparisons, strict=True
    ):
        _close(base_c.p_value, wide_c.p_value)
        _close(base_c.p_value, strict_c.p_value)
        _close(base_c.q_statistic, wide_c.q_statistic)
        _close(base_c.q_statistic, strict_c.q_statistic)
    for base_c, wide_c in zip(base.comparisons, wide.comparisons, strict=True):
        assert wide_c.ci_lower is not None and base_c.ci_lower is not None
        assert wide_c.ci_upper is not None and base_c.ci_upper is not None
        assert wide_c.ci_lower < base_c.ci_lower
        assert wide_c.ci_upper > base_c.ci_upper
    base_rejected = [c.rejected for c in base.comparisons]
    strict_rejected = [c.rejected for c in strict.comparisons]
    assert any(base_rejected)
    assert strict_rejected.count(True) <= base_rejected.count(True)
    assert strict.anova.q_critical == pytest.approx(base.anova.q_critical or 0.0)
    assert wide.anova.q_critical is not None and base.anova.q_critical is not None
    assert wide.anova.q_critical > base.anova.q_critical


def test_scale_and_shift_invariance() -> None:
    columns = [
        [1.0, 2.0, 2.5, 3.0, 3.5, 4.0],
        [5.0, 6.0, 6.5, 7.0, 7.5, 8.0],
        [2.0, 2.2, 2.4, 2.6, 2.8, 3.0],
    ]
    base = run_tukey(columns)
    scaled = run_tukey([[value * 8.0 for value in column] for column in columns])
    shifted = run_tukey([[value + 42.0 for value in column] for column in columns])
    for other in (scaled, shifted):
        for left, right in zip(base.comparisons, other.comparisons, strict=True):
            _close(left.q_statistic, right.q_statistic)
            _close(left.p_value, right.p_value)
    for left, right in zip(base.comparisons, scaled.comparisons, strict=True):
        _close(
            left.mean_difference,
            None if right.mean_difference is None else right.mean_difference / 8.0,
        )
        _close(
            left.standard_error,
            None if right.standard_error is None else right.standard_error / 8.0,
        )
    for left, right in zip(base.comparisons, shifted.comparisons, strict=True):
        _close(left.mean_difference, right.mean_difference)
        _close(left.ci_lower, right.ci_lower)
        _close(left.ci_upper, right.ci_upper)
    assert base.anova.mse is not None and scaled.anova.mse is not None
    assert scaled.anova.mse == pytest.approx(base.anova.mse * 64.0)


def test_grouped_pooling_blank_titles_and_direction() -> None:
    result = run_tukey(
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
    assert result.anova.available is True
    assert result.anova.df == 6
    assert len(result.comparisons) == 1
    comparison = result.comparisons[0]
    assert comparison.mean_difference == pytest.approx(2.5 - 11.5)
    # The CI must contain the mean difference and reject at a loose alpha.
    assert comparison.ci_lower is not None and comparison.ci_upper is not None
    assert comparison.ci_lower < -9.0 < comparison.ci_upper

    reversed_groups = run_tukey(
        [[10.0, 11.0], [12.0, 13.0], [1.0, 2.0], [3.0, 4.0]],
        titles=["B1", "B2", "A1", "A2"],
        kind="grouped",
        groups=["Set B", "Set B", "Set A", "Set A"],
    )
    reversed_comparison = reversed_groups.comparisons[0]
    assert reversed_comparison.mean_difference == pytest.approx(
        -(comparison.mean_difference or 0.0)
    )
    assert reversed_comparison.p_value == pytest.approx(comparison.p_value or 0.0)
    assert reversed_comparison.ci_lower == pytest.approx(-(comparison.ci_upper or 0.0))
    assert reversed_comparison.ci_upper == pytest.approx(-(comparison.ci_lower or 0.0))

    blank = run_tukey([[1.0, 2.0, 3.0], [4.0, 5.0, 6.0]], titles=["", " "])
    assert [g.title for g in blank.groups] == ["Column 1", "Column 2"]


def test_wrong_kinds_and_too_few_groups_are_input_errors() -> None:
    with pytest.raises(TukeyHsdInputError, match="Column and Grouped"):
        run_tukey([[1.0, 2.0], [3.0, 4.0]], kind="xy")
    with pytest.raises(TukeyHsdInputError, match="At least two groups"):
        run_tukey([[1.0, 2.0, 3.0]])


def test_unavailable_cases_and_constant_plus_varied() -> None:
    single = run_tukey([[1.0, 2.0, 3.0, 4.0], [5.0]])
    assert single.anova.available is False
    assert single.anova.note and "at least 2" in single.anova.note
    assert single.anova.mse is None
    assert single.anova.df is None
    assert single.anova.q_critical is None
    assert len(single.comparisons) == 1
    assert single.comparisons[0].available is False
    assert single.comparisons[0].p_value is None
    assert single.comparisons[0].note == single.anova.note
    assert single.checks[1].status == "warning"

    empty = run_tukey([[1.0, 2.0, 3.0], [None, None, None]])
    assert empty.anova.available is False
    assert empty.anova.note and "at least 2" in empty.anova.note
    assert empty.group_summaries[1].n == 0
    assert empty.checks[1].status == "failed"

    constant = run_tukey([[7.0] * 5, [9.0] * 5])
    assert constant.anova.available is False
    assert constant.anova.note and "Within-group variance is zero" in constant.anova.note
    assert all(not c.available for c in constant.comparisons)
    assert constant.checks[2].status == "warning"
    assert constant.homogeneity.available is False

    varied = run_tukey([[7.0] * 5, [1.0, 2.0, 3.0, 4.0, 5.0], [10.0, 11.0, 12.0, 13.0, 14.0]])
    assert varied.anova.available is True
    assert varied.anova.mse is not None and varied.anova.mse > 0.0
    assert varied.homogeneity.available is False
    assert varied.checks[4].status == "not_applicable"

    for result in (single, empty, constant, varied):
        dumped = json.dumps(result.model_dump(), allow_nan=False)
        assert "NaN" not in dumped and "Infinity" not in dumped


def test_mixed_cells_checks_and_warnings() -> None:
    result = run_tukey(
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

    heterogeneous = run_tukey(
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
    assert homogeneity_check.status == "warning"
    assert "equal variances" in homogeneity_check.detail

    non_normal = run_tukey(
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
    huge = run_tukey(
        [
            [1e308, 1.1e308, 0.9e308],
            [-1e308, -1.1e308, -0.9e308],
            [1e307, 1.2e307, 1.1e307],
        ]
    )
    tiny = run_tukey(
        [
            [1e-200, 2e-200, 3e-200, 4e-200],
            [5e-200, 6e-200, 7e-200, 8e-200],
            [9e-200, 10e-200, 11e-200, 12e-200],
        ]
    )
    for result in (huge, tiny):
        dumped = json.dumps(result.model_dump(), allow_nan=False)
        assert "NaN" not in dumped and "Infinity" not in dumped
        assert result.anova.available is True
        for comparison in result.comparisons:
            assert comparison.available is True
            assert comparison.q_statistic is not None and math.isfinite(comparison.q_statistic)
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
    result = run_tukey(columns, alpha=alpha, confidence_level=confidence_level)
    dumped = json.dumps(result.model_dump(), allow_nan=False)
    assert "NaN" not in dumped and "Infinity" not in dumped
    if result.anova.available:
        assert result.anova.mse is not None and result.anova.mse > 0.0
        assert result.anova.df is not None and result.anova.df >= 2
        assert result.anova.q_critical is not None and result.anova.q_critical > 0.0
        for comparison in result.comparisons:
            assert comparison.available is True
            assert comparison.q_statistic is not None and comparison.q_statistic >= 0.0
            assert comparison.p_value is not None and 0.0 <= comparison.p_value <= 1.0
            assert comparison.rejected is (comparison.p_value <= alpha)
            if comparison.ci_lower is not None and comparison.ci_upper is not None:
                assert comparison.ci_lower <= comparison.ci_upper
                if comparison.mean_difference is not None:
                    assert comparison.ci_lower <= comparison.mean_difference + 1e-9
                    assert comparison.mean_difference <= comparison.ci_upper + 1e-9
    else:
        assert result.anova.note
        assert all(not comparison.available for comparison in result.comparisons)
        assert all(comparison.note for comparison in result.comparisons)
    for group in result.group_summaries:
        for value in (group.mean, group.sd, group.median):
            assert value is None or math.isfinite(value)
