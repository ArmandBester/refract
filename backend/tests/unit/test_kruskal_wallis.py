from __future__ import annotations

import json
import math
from itertools import zip_longest

import numpy as np
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from scipy import stats

from app.stats.kruskal_wallis import (
    KruskalWallisColumn,
    KruskalWallisInput,
    KruskalWallisInputError,
    KruskalWallisParams,
    KruskalWallisResult,
    compute_kruskal_wallis,
)

Cell = float | None | str


def _cell(value: Cell) -> str | None:
    return value if value is None or isinstance(value, str) else str(value)


def _rows(columns: list[list[Cell]]) -> list[list[str | None]]:
    return [[_cell(value) for value in row] for row in zip_longest(*columns, fillvalue=None)]


def run_kruskal(
    columns: list[list[Cell]],
    titles: list[str] | None = None,
    *,
    kind: str = "column",
    groups: list[str | None] | None = None,
    **params: object,
) -> KruskalWallisResult:
    resolved = KruskalWallisParams(**params)  # type: ignore[arg-type]
    if titles is None:
        titles = [f"G{index + 1}" for index in range(len(columns))]
    group_labels = groups if groups is not None else [None] * len(columns)
    return compute_kruskal_wallis(
        KruskalWallisInput(
            table_id=1,
            table_name="Test",
            kind=kind,
            columns=[
                KruskalWallisColumn(title=title, group=group)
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


def test_defaults_known_values_summaries_and_checklist() -> None:
    result = run_kruskal(
        [
            [1.0, 2.0, 3.0, 4.0, 5.0],
            [6.0, 7.0, 8.0, 9.0, 10.0],
            [11.0, 12.0, 13.0, 14.0, 15.0],
        ]
    )
    assert result.params == KruskalWallisParams()
    assert result.params.alpha == 0.05
    assert [(g.group_index, g.title, g.column_indices) for g in result.groups] == [
        (0, "G1", [0]),
        (1, "G2", [1]),
        (2, "G3", [2]),
    ]
    assert [g.n for g in result.group_summaries] == [5, 5, 5]
    first = result.group_summaries[0]
    assert first.mean == pytest.approx(3.0)
    assert first.sd == pytest.approx(math.sqrt(2.5))
    assert first.median == pytest.approx(3.0)
    assert first.q1 == pytest.approx(2.0)
    assert first.q3 == pytest.approx(4.0)
    assert first.iqr == pytest.approx(2.0)
    assert first.rank_sum == pytest.approx(15.0)
    assert first.mean_rank == pytest.approx(3.0)

    omnibus = result.omnibus
    assert omnibus.available is True
    assert omnibus.statistic == pytest.approx(12.5)
    assert omnibus.df == 2
    assert omnibus.p_value == pytest.approx(float(stats.chi2.sf(12.5, 2)))
    assert omnibus.p_value == pytest.approx(
        float(stats.kruskal([1, 2, 3, 4, 5], [6, 7, 8, 9, 10], [11, 12, 13, 14, 15]).pvalue)
    )
    assert omnibus.total_n == 15
    assert omnibus.num_groups == 3
    assert omnibus.ties_present is False
    assert omnibus.tie_correction == pytest.approx(1.0)
    assert omnibus.epsilon_squared == pytest.approx(12.5 / 14.0)
    assert omnibus.note is None

    assert [check.name for check in result.checks] == [
        "Numeric data",
        "At least 1 numeric value per group",
        "Nonzero rank variability",
        "Distribution shape",
        "Asymptotic chi-square approximation",
        "Independent observations",
    ]
    assert all(
        check.status in {"passed", "warning", "failed", "not_applicable"} for check in result.checks
    )
    assert result.checks[0].status == "passed"
    assert result.checks[1].status == "passed"
    assert result.checks[2].status == "passed"
    assert result.checks[3].status == "not_applicable"
    assert result.checks[5].status == "not_applicable"
    assert "Kruskal-Wallis" in result.summary
    assert "epsilon squared" in result.summary
    json.dumps(result.model_dump(), allow_nan=False)


def test_tie_correction_matches_scipy_and_r() -> None:
    columns = [
        [1.0, 2.0, 2.0, 3.0, 4.0, 4.0, 5.0, 6.0],
        [2.0, 3.0, 3.0, 4.0, 5.0, 5.0, 6.0, 7.0],
        [3.0, 4.0, 4.0, 5.0, 6.0, 6.0, 7.0, 8.0],
    ]
    result = run_kruskal(columns)
    reference = stats.kruskal(*columns)
    omnibus = result.omnibus
    assert omnibus.available is True
    assert omnibus.ties_present is True
    assert omnibus.tie_correction is not None
    assert 0.0 < omnibus.tie_correction < 1.0
    # Combined tie groups: one of size 3, three of size 4, one of size 5,
    # and one of size 2 across the pooled N = 24 observations.
    tie_term = (3**3 - 3) + 3 * (4**3 - 4) + (5**3 - 5) + (2**3 - 2)
    expected_correction = 1.0 - tie_term / (24**3 - 24)
    assert omnibus.tie_correction == pytest.approx(expected_correction)
    assert omnibus.statistic == pytest.approx(float(reference.statistic))
    assert omnibus.p_value == pytest.approx(float(reference.pvalue))
    assert omnibus.epsilon_squared == pytest.approx(float(reference.statistic) / (24 - 1))


def test_grouped_pooling_blank_titles_and_group_order() -> None:
    result = run_kruskal(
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
    assert [g.rank_sum for g in result.group_summaries] == [10.0, 26.0]
    assert result.omnibus.available is True
    assert result.omnibus.df == 1

    blank = run_kruskal([[1.0, 2.0, 3.0], [4.0, 5.0, 6.0]], titles=["", " "])
    assert [g.title for g in blank.groups] == ["Column 1", "Column 2"]


def test_wrong_kinds_and_too_few_groups_are_input_errors() -> None:
    with pytest.raises(KruskalWallisInputError, match="Column and Grouped"):
        run_kruskal([[1.0, 2.0], [3.0, 4.0]], kind="xy")
    with pytest.raises(KruskalWallisInputError, match="At least two groups"):
        run_kruskal([[1.0, 2.0, 3.0]])


def test_unavailable_cases_and_single_value_groups() -> None:
    empty = run_kruskal([[1.0, 2.0, 3.0], [None, None, None]])
    assert empty.omnibus.available is False
    assert empty.omnibus.statistic is None
    assert empty.omnibus.p_value is None
    assert empty.omnibus.note and "at least one" in empty.omnibus.note
    assert empty.group_summaries[1].n == 0
    assert empty.group_summaries[1].mean is None
    assert empty.group_summaries[1].median is None
    assert empty.group_summaries[1].q1 is None
    assert empty.group_summaries[1].iqr is None
    assert empty.group_summaries[1].rank_sum is None
    assert empty.group_summaries[1].mean_rank is None
    assert empty.checks[1].status == "failed"

    all_tied = run_kruskal([[7.0] * 5, [7.0] * 5])
    assert all_tied.omnibus.available is False
    assert all_tied.omnibus.ties_present is True
    assert all_tied.omnibus.tie_correction == pytest.approx(0.0)
    assert all_tied.omnibus.statistic is None
    assert all_tied.omnibus.p_value is None
    assert all_tied.omnibus.epsilon_squared is None
    assert all_tied.omnibus.note and "tied" in all_tied.omnibus.note
    assert all_tied.checks[2].status == "warning"

    single = run_kruskal([[1.0, 2.0, 3.0, 4.0], [5.0, 6.0, 7.0, 8.0], [9.0]])
    assert single.omnibus.available is True
    assert single.group_summaries[2].n == 1
    assert single.group_summaries[2].sd is None
    assert single.group_summaries[2].q1 == pytest.approx(9.0)
    assert single.group_summaries[2].iqr == pytest.approx(0.0)
    assert single.group_summaries[2].rank_sum == pytest.approx(9.0)
    assert single.group_summaries[2].mean_rank == pytest.approx(9.0)
    assert single.checks[4].status == "warning"

    different_constants = run_kruskal([[7.0] * 5, [9.0] * 5])
    assert different_constants.omnibus.available is True
    assert different_constants.omnibus.ties_present is True

    for result in (empty, all_tied, single, different_constants):
        dumped = json.dumps(result.model_dump(), allow_nan=False)
        assert "NaN" not in dumped and "Infinity" not in dumped


def test_mixed_cells_counts_notes_and_distribution_check() -> None:
    result = run_kruskal(
        [
            [1.0, 2.0, 3.0, 4.0, 5.0],
            [2.0, None, "bad", 4.0, 6.0, 8.0],
            [10.0, 11.0, 12.0, 13.0, 14.0],
        ],
        alpha=0.01,
    )
    assert result.group_summaries[1].n == 4
    assert result.group_summaries[1].missing == 1
    assert result.group_summaries[1].non_numeric == 1
    assert result.group_summaries[1].notes
    assert result.checks[0].status == "warning"
    distribution_check = next(
        check for check in result.checks if check.name == "Distribution shape"
    )
    assert distribution_check.status == "not_applicable"
    assert "shape" in distribution_check.detail.lower()
    assert "Kruskal-Wallis" in distribution_check.detail
    assert "not require normality" in distribution_check.detail


def test_alpha_changes_decision_and_checks_but_not_omnibus() -> None:
    columns = [
        [1.0, 2.0, 3.0, 4.0, 5.0],
        [6.0, 7.0, 8.0, 9.0, 10.0],
        [11.0, 12.0, 13.0, 14.0, 15.0],
    ]
    base = run_kruskal(columns)
    p_value = base.omnibus.p_value
    assert p_value is not None and 0.0 < p_value < 1.0
    strict = run_kruskal(columns, alpha=max(1e-9, p_value * 0.5))
    loose = run_kruskal(columns, alpha=min(0.999999, p_value * 2.0))
    assert strict.omnibus.statistic == pytest.approx(loose.omnibus.statistic or 0.0)
    assert strict.omnibus.p_value == pytest.approx(loose.omnibus.p_value or 0.0)
    assert strict.omnibus.epsilon_squared == pytest.approx(loose.omnibus.epsilon_squared or 0.0)
    assert "do not reject" in strict.summary
    assert "reject the null hypothesis" in loose.summary
    assert "do not reject" not in loose.summary


def test_scale_translation_invariance_and_group_order() -> None:
    base_columns = [
        [1.0, 2.0, 2.5, 3.0, 3.5, 4.0],
        [5.0, 6.0, 6.5, 7.0, 7.5, 8.0],
        [2.0, 2.2, 2.4, 2.6, 2.8, 3.0],
    ]
    base = run_kruskal(base_columns)
    scaled = run_kruskal([[value * 8.0 for value in column] for column in base_columns])
    shifted = run_kruskal([[value + 42.0 for value in column] for column in base_columns])
    for other in (scaled, shifted):
        _close(base.omnibus.statistic, other.omnibus.statistic)
        _close(base.omnibus.p_value, other.omnibus.p_value)
        _close(base.omnibus.epsilon_squared, other.omnibus.epsilon_squared)
        _close(base.omnibus.tie_correction, other.omnibus.tie_correction)
        for left, right in zip(base.group_summaries, other.group_summaries, strict=True):
            _close(left.rank_sum, right.rank_sum)
            _close(left.mean_rank, right.mean_rank)
    first_sd = base.group_summaries[0].sd
    scaled_sd = scaled.group_summaries[0].sd
    assert first_sd is not None and scaled_sd is not None
    assert scaled_sd == pytest.approx(first_sd * 8.0)
    assert base.group_summaries[0].median is not None
    assert scaled.group_summaries[0].median == pytest.approx(
        (base.group_summaries[0].median or 0.0) * 8.0
    )

    reversed_groups = run_kruskal(list(reversed(base_columns)), titles=["G3", "G2", "G1"])
    _close(base.omnibus.statistic, reversed_groups.omnibus.statistic)
    _close(base.omnibus.p_value, reversed_groups.omnibus.p_value)
    assert [g.title for g in reversed_groups.groups] == ["G3", "G2", "G1"]
    reordered_within = run_kruskal([list(reversed(column)) for column in base_columns])
    _close(base.omnibus.statistic, reordered_within.omnibus.statistic)
    _close(base.omnibus.p_value, reordered_within.omnibus.p_value)


def test_extreme_and_tiny_values_keep_strict_json() -> None:
    huge = run_kruskal(
        [
            [1e308, 1.1e308, 0.9e308],
            [-1e308, -1.1e308, -0.9e308],
            [1e307, 1.2e307, 1.1e307],
        ]
    )
    tiny = run_kruskal(
        [
            [1e-200, 2e-200, 3e-200, 4e-200],
            [5e-200, 6e-200, 7e-200, 8e-200],
        ]
    )
    for result in (huge, tiny):
        dumped = json.dumps(result.model_dump(), allow_nan=False)
        assert "NaN" not in dumped and "Infinity" not in dumped
        if result.omnibus.available:
            assert result.omnibus.statistic is not None
            assert math.isfinite(result.omnibus.statistic)
            assert result.omnibus.p_value is not None
            assert 0.0 <= result.omnibus.p_value <= 1.0
            assert result.omnibus.epsilon_squared is not None
            assert 0.0 <= result.omnibus.epsilon_squared <= 1.0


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
            min_size=1,
            max_size=8,
        ),
        min_size=2,
        max_size=5,
    )
)
@settings(max_examples=50)
def test_hypothesis_finite_bounds_and_json_safety(columns: list[list[float]]) -> None:
    result = run_kruskal(columns)
    dumped = json.dumps(result.model_dump(), allow_nan=False)
    assert "NaN" not in dumped and "Infinity" not in dumped
    if result.omnibus.available:
        assert result.omnibus.statistic is not None
        assert result.omnibus.statistic >= -1e-9
        assert result.omnibus.p_value is not None
        assert 0.0 <= result.omnibus.p_value <= 1.0
        assert result.omnibus.epsilon_squared is not None
        assert 0.0 <= result.omnibus.epsilon_squared <= 1.0
        assert result.omnibus.tie_correction is not None
        assert 0.0 < result.omnibus.tie_correction <= 1.0
    else:
        assert result.omnibus.note
        assert result.omnibus.statistic is None
        assert result.omnibus.p_value is None
        assert result.omnibus.epsilon_squared is None
        assert result.omnibus.tie_correction is not None
        assert 0.0 <= result.omnibus.tie_correction <= 1.0
    for group in result.group_summaries:
        for value in (
            group.mean,
            group.sd,
            group.median,
            group.q1,
            group.q3,
            group.iqr,
            group.rank_sum,
            group.mean_rank,
        ):
            assert value is None or math.isfinite(value)


def test_group_summary_quartiles_match_numpy_linear() -> None:
    values = [1.0, 2.5, 3.0, 7.0, 8.5, 10.0, 12.0]
    result = run_kruskal([values, [20.0, 21.0, 22.0]])
    summary = result.group_summaries[0]
    expected = np.quantile(values, [0.25, 0.5, 0.75], method="linear")
    assert summary.q1 == pytest.approx(float(expected[0]))
    assert summary.median == pytest.approx(float(expected[1]))
    assert summary.q3 == pytest.approx(float(expected[2]))
    assert summary.iqr == pytest.approx(float(expected[2] - expected[0]))
