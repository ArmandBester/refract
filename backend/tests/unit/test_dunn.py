from __future__ import annotations

import json
import math
from itertools import zip_longest

import numpy as np
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from scipy import stats

from app.stats.dunn import (
    DunnPosthocColumn,
    DunnPosthocInput,
    DunnPosthocInputError,
    DunnPosthocParams,
    DunnPosthocResult,
    compute_dunn_posthoc,
)
from app.stats.p_adjust import adjust_p_values

Cell = float | None | str


def _cell(value: Cell) -> str | None:
    return value if value is None or isinstance(value, str) else str(value)


def _rows(columns: list[list[Cell]]) -> list[list[str | None]]:
    return [[_cell(value) for value in row] for row in zip_longest(*columns, fillvalue=None)]


def run_dunn(
    columns: list[list[Cell]],
    titles: list[str] | None = None,
    *,
    kind: str = "column",
    groups: list[str | None] | None = None,
    **params: object,
) -> DunnPosthocResult:
    resolved = DunnPosthocParams(**params)  # type: ignore[arg-type]
    if titles is None:
        titles = [f"G{index + 1}" for index in range(len(columns))]
    group_labels = groups if groups is not None else [None] * len(columns)
    return compute_dunn_posthoc(
        DunnPosthocInput(
            table_id=1,
            table_name="Test",
            kind=kind,
            columns=[
                DunnPosthocColumn(title=title, group=group)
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
    result = run_dunn(
        [
            [1.0, 2.0, 3.0, 4.0, 5.0],
            [6.0, 7.0, 8.0, 9.0, 10.0],
            [11.0, 12.0, 13.0, 14.0, 15.0],
        ]
    )
    assert result.params == DunnPosthocParams()
    assert result.params.alpha == 0.05
    assert result.params.adjustment == "holm"
    assert [(g.group_index, g.title, g.column_indices) for g in result.groups] == [
        (0, "G1", [0]),
        (1, "G2", [1]),
        (2, "G3", [2]),
    ]
    assert [g.n for g in result.group_summaries] == [5, 5, 5]
    assert [g.mean_rank for g in result.group_summaries] == [3.0, 8.0, 13.0]
    assert [g.rank_sum for g in result.group_summaries] == [15.0, 40.0, 65.0]
    assert result.total_n == 15
    assert result.num_groups == 3
    assert result.ties_present is False
    assert result.tie_correction == pytest.approx(1.0)

    assert len(result.comparisons) == 3
    rank_variance = 15 * 16 / 12.0
    se = math.sqrt(rank_variance * (1 / 5 + 1 / 5))
    first = result.comparisons[0]
    assert (first.group_a_title, first.group_b_title) == ("G1", "G2")
    assert first.available is True
    assert first.mean_rank_difference == pytest.approx(-5.0)
    assert first.z_value == pytest.approx(-5.0 / se)
    raw_p = float(2.0 * stats.norm.sf(abs(-5.0 / se)))
    assert first.p_value == pytest.approx(raw_p)
    assert first.raw_rejected is False
    assert first.note is None

    raw_p_values = [c.p_value for c in result.comparisons]
    assert all(value is not None for value in raw_p_values)
    expected_adjusted = adjust_p_values([v or 0.0 for v in raw_p_values], "holm")
    for comparison, adjusted in zip(result.comparisons, expected_adjusted, strict=True):
        assert comparison.adjusted_p_value == pytest.approx(adjusted)
        assert comparison.adjusted_p_value is not None
        assert comparison.adjusted_p_value >= (comparison.p_value or 0.0) - 1e-12
    assert result.comparisons[1].rejected is True
    assert result.comparisons[0].rejected is False

    adjustment = result.adjustment
    assert adjustment.method == "holm"
    assert adjustment.total_comparisons == 3
    assert adjustment.family_size == 3
    assert adjustment.raw_rejections == 1
    assert adjustment.adjusted_rejections == 1

    assert [check.name for check in result.checks] == [
        "Numeric data",
        "At least 1 numeric value per group",
        "Nonzero rank variability",
        "Distribution shape",
        "Asymptotic normal approximation",
        "Multiple-comparison control",
        "Independent observations",
    ]
    assert result.checks[0].status == "passed"
    assert result.checks[1].status == "passed"
    assert result.checks[2].status == "passed"
    assert result.checks[3].status == "not_applicable"
    assert result.checks[4].status == "passed"
    assert "Dunn" in result.summary
    json.dumps(result.model_dump(), allow_nan=False)


def test_p_adjust_known_values_match_r() -> None:
    p_values = [0.01, 0.04, 0.03]
    assert adjust_p_values(p_values, "bonferroni") == pytest.approx([0.03, 0.12, 0.09])
    assert adjust_p_values(p_values, "holm") == pytest.approx([0.03, 0.06, 0.06])
    assert adjust_p_values(p_values, "benjamini_hochberg") == pytest.approx([0.03, 0.04, 0.04])
    assert adjust_p_values([], "holm") == []
    bky = adjust_p_values(p_values, "benjamini_krieger_yekutieli")
    assert len(bky) == 3
    assert all(0.0 <= value <= 1.0 for value in bky)
    # Ties in p-values get the same Holm value, equal to R p.adjust(method = "holm").
    tied = adjust_p_values([0.02, 0.02, 0.5, 0.01], "holm")
    assert tied == pytest.approx([0.06, 0.06, 0.5, 0.04])
    for method in ("holm", "bonferroni", "benjamini_hochberg"):
        adjusted = adjust_p_values(p_values, method)
        assert all(a >= p - 1e-12 for a, p in zip(adjusted, p_values, strict=True)), method


def test_adjustment_method_changes_decision_but_not_statistics() -> None:
    columns = [
        [1.0, 2.0, 3.0, 4.0, 5.0],
        [2.0, 3.0, 4.0, 5.0, 6.0],
        [3.0, 4.0, 5.0, 6.0, 7.0],
    ]
    bonferroni = run_dunn(columns, adjustment="bonferroni")
    holm = run_dunn(columns, adjustment="holm")
    bh = run_dunn(columns, adjustment="benjamini_hochberg")
    for other in (holm, bh):
        for left, right in zip(bonferroni.comparisons, other.comparisons, strict=True):
            _close(left.z_value, right.z_value)
            _close(left.p_value, right.p_value)
    raw = [c.p_value or 0.0 for c in holm.comparisons]
    assert [c.adjusted_p_value for c in holm.comparisons] == pytest.approx(
        adjust_p_values(raw, "holm")
    )
    assert [c.adjusted_p_value for c in bh.comparisons] == pytest.approx(
        adjust_p_values(raw, "benjamini_hochberg")
    )
    assert [c.adjusted_p_value for c in bonferroni.comparisons] == pytest.approx(
        adjust_p_values(raw, "bonferroni")
    )
    assert holm.adjustment.method == "holm"
    assert bh.adjustment.method == "benjamini_hochberg"
    assert bonferroni.adjustment.method == "bonferroni"


def test_ties_and_grouped_pooling() -> None:
    tied = run_dunn(
        [
            [1.0, 2.0, 2.0, 3.0],
            [2.0, 3.0, 3.0, 4.0],
            [4.0, 5.0, 6.0, 7.0],
        ]
    )
    assert tied.ties_present is True
    assert tied.tie_correction is not None
    assert 0.0 < tied.tie_correction < 1.0
    counts = [1, 3, 3, 2, 1, 1, 1]
    tie_term = sum(count**3 - count for count in counts)
    assert tie_term == (3**3 - 3) * 2 + (2**3 - 2)
    assert tied.tie_correction == pytest.approx(1.0 - tie_term / (12**3 - 12))
    assert tied.tie_correction != 1.0
    assert all(c.available for c in tied.comparisons)
    assert "Ties were present" in tied.summary

    grouped = run_dunn(
        [[1.0, 2.0], [3.0, 4.0], [10.0, 11.0], [12.0, 13.0]],
        titles=["A1", "A2", "B1", "B2"],
        kind="grouped",
        groups=["Set A", "Set A", "Set B", "Set B"],
    )
    assert [(g.title, g.column_indices) for g in grouped.groups] == [
        ("Set A", [0, 1]),
        ("Set B", [2, 3]),
    ]
    assert [g.n for g in grouped.group_summaries] == [4, 4]
    assert [g.mean_rank for g in grouped.group_summaries] == [2.5, 6.5]
    assert len(grouped.comparisons) == 1
    assert grouped.comparisons[0].z_value == pytest.approx(-4.0 / math.sqrt(8 * 9 / 12 * 0.5))

    blank = run_dunn([[1.0, 2.0, 3.0], [4.0, 5.0, 6.0]], titles=["", " "])
    assert [g.title for g in blank.groups] == ["Column 1", "Column 2"]


def test_confidence_interval_is_pointwise() -> None:
    columns = [
        [1.0, 2.0, 3.0, 4.0, 5.0],
        [6.0, 7.0, 8.0, 9.0, 10.0],
        [11.0, 12.0, 13.0, 14.0, 15.0],
    ]
    holm = run_dunn(columns, adjustment="holm")
    bonferroni = run_dunn(columns, adjustment="bonferroni")
    low_alpha = run_dunn(columns, alpha=0.001)
    for left, right, alpha_variant in zip(
        holm.comparisons, bonferroni.comparisons, low_alpha.comparisons, strict=True
    ):
        # The interval does not change with p-value adjustment or alpha.
        _close(left.ci_lower, right.ci_lower)
        _close(left.ci_upper, right.ci_upper)
        _close(left.ci_lower, alpha_variant.ci_lower)
        _close(left.ci_upper, alpha_variant.ci_upper)
        assert left.mean_rank_difference is not None
        assert left.ci_lower is not None and left.ci_upper is not None
        assert left.ci_lower <= left.mean_rank_difference <= left.ci_upper

    rank_variance = 15 * 16 / 12.0
    se = math.sqrt(rank_variance * (1 / 5 + 1 / 5))
    z_pointwise = float(stats.norm.isf(0.025))
    z_bonferroni = float(stats.norm.isf(0.025 / 3))
    for comparison in holm.comparisons:
        assert comparison.ci_lower == pytest.approx(
            comparison.mean_rank_difference - z_pointwise * se
        )
        assert comparison.ci_upper == pytest.approx(
            comparison.mean_rank_difference + z_pointwise * se
        )
        assert (comparison.ci_upper - comparison.ci_lower) == pytest.approx(2 * z_pointwise * se)
        # It is narrower than a Bonferroni-adjusted family-wise interval.
        assert (comparison.ci_upper - comparison.ci_lower) < 2 * z_bonferroni * se


def test_wrong_kinds_and_too_few_groups_are_input_errors() -> None:
    with pytest.raises(DunnPosthocInputError, match="Column and Grouped"):
        run_dunn([[1.0, 2.0], [3.0, 4.0]], kind="xy")
    with pytest.raises(DunnPosthocInputError, match="At least two groups"):
        run_dunn([[1.0, 2.0, 3.0]])


def test_unavailable_cases_are_excluded_from_family() -> None:
    empty = run_dunn(
        [
            [1.0, 2.0, 3.0, 4.0],
            [5.0, 6.0, 7.0, 8.0],
            [None, None, None, None],
        ]
    )
    assert len(empty.comparisons) == 3
    unavailable = [c for c in empty.comparisons if not c.available]
    assert len(unavailable) == 2
    for comparison in unavailable:
        assert comparison.p_value is None
        assert comparison.adjusted_p_value is None
        assert comparison.note
        assert comparison.rejected is None
    available = [c for c in empty.comparisons if c.available]
    assert len(available) == 1
    assert available[0].adjusted_p_value == pytest.approx(available[0].p_value)
    assert empty.adjustment.total_comparisons == 3
    assert empty.adjustment.family_size == 1
    assert empty.checks[1].status == "failed"
    assert "excluded from the adjustment family" in empty.summary

    all_tied = run_dunn([[7.0] * 5, [7.0] * 5])
    assert all_tied.ties_present is True
    assert all_tied.tie_correction == pytest.approx(0.0)
    assert all(c.available is False for c in all_tied.comparisons)
    assert all(c.z_value is None and c.p_value is None for c in all_tied.comparisons)
    assert all(c.note and "tied" in c.note for c in all_tied.comparisons)
    assert all_tied.adjustment.family_size == 0
    assert all_tied.adjustment.adjusted_rejections == 0
    assert all_tied.checks[2].status == "warning"
    assert "No Dunn comparison could be computed" in all_tied.summary

    different_constants = run_dunn([[7.0] * 5, [9.0] * 5])
    assert different_constants.comparisons[0].available is True
    assert different_constants.comparisons[0].z_value is not None
    assert different_constants.ties_present is True
    assert different_constants.group_summaries[0].sd == pytest.approx(0.0)

    for result in (empty, all_tied, different_constants):
        dumped = json.dumps(result.model_dump(), allow_nan=False)
        assert "NaN" not in dumped and "Infinity" not in dumped


def test_mixed_cells_single_value_groups_and_alpha() -> None:
    result = run_dunn(
        [
            [1.0, 2.0, 3.0, 4.0, 5.0],
            [2.0, None, "bad", 4.0, 6.0, 8.0],
            [9.0],
        ],
        alpha=0.001,
    )
    summary = result.group_summaries[1]
    assert summary.n == 4
    assert summary.missing == 1
    assert summary.non_numeric == 1
    assert summary.notes
    assert result.group_summaries[2].n == 1
    assert result.group_summaries[2].sd is None
    assert result.group_summaries[2].mean == pytest.approx(9.0)
    assert result.checks[0].status == "warning"
    assert result.checks[1].status == "warning"
    assert result.checks[4].status == "warning"
    assert all(c.rejected is False for c in result.comparisons)
    assert "rejected = no" in result.summary

    loose = run_dunn(
        [
            [1.0, 2.0, 3.0, 4.0, 5.0],
            [6.0, 7.0, 8.0, 9.0, 10.0],
            [11.0, 12.0, 13.0, 14.0, 15.0],
        ],
        alpha=0.5,
    )
    assert all(c.rejected is True for c in loose.comparisons)
    assert "rejected = yes" in loose.summary


def test_scale_translation_invariance_and_group_order() -> None:
    base_columns = [
        [1.0, 2.0, 2.5, 3.0, 3.5, 4.0],
        [5.0, 6.0, 6.5, 7.0, 7.5, 8.0],
        [2.0, 2.2, 2.4, 2.6, 2.8, 3.0],
    ]
    base = run_dunn(base_columns)
    scaled = run_dunn([[value * 8.0 for value in column] for column in base_columns])
    shifted = run_dunn([[value + 42.0 for value in column] for column in base_columns])
    for other in (scaled, shifted):
        for left, right in zip(base.comparisons, other.comparisons, strict=True):
            _close(left.z_value, right.z_value)
            _close(left.p_value, right.p_value)
            _close(left.adjusted_p_value, right.adjusted_p_value)
        for left, right in zip(base.group_summaries, other.group_summaries, strict=True):
            _close(left.mean_rank, right.mean_rank)
            _close(left.rank_sum, right.rank_sum)

    reversed_groups = run_dunn(list(reversed(base_columns)), titles=["G3", "G2", "G1"])
    p_values = sorted(c.p_value or 0.0 for c in base.comparisons)
    reversed_p_values = sorted(c.p_value or 0.0 for c in reversed_groups.comparisons)
    assert p_values == pytest.approx(reversed_p_values)
    assert [g.title for g in reversed_groups.groups] == ["G3", "G2", "G1"]
    reordered_within = run_dunn([list(reversed(column)) for column in base_columns])
    for left, right in zip(base.comparisons, reordered_within.comparisons, strict=True):
        _close(left.z_value, right.z_value)
        _close(left.p_value, right.p_value)


def test_extreme_and_tiny_values_keep_strict_json() -> None:
    huge = run_dunn(
        [
            [1e308, 1.1e308, 0.9e308],
            [-1e308, -1.1e308, -0.9e308],
            [1e307, 1.2e307, 1.1e307],
        ]
    )
    tiny = run_dunn(
        [
            [1e-200, 2e-200, 3e-200, 4e-200],
            [5e-200, 6e-200, 7e-200, 8e-200],
        ]
    )
    for result in (huge, tiny):
        dumped = json.dumps(result.model_dump(), allow_nan=False)
        assert "NaN" not in dumped and "Infinity" not in dumped
        for comparison in result.comparisons:
            assert comparison.available is True
            assert comparison.z_value is not None and math.isfinite(comparison.z_value)
            assert comparison.p_value is not None and 0.0 <= comparison.p_value <= 1.0
            assert comparison.adjusted_p_value is not None
            assert 0.0 <= comparison.adjusted_p_value <= 1.0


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
    ),
    adjustment=st.sampled_from(
        ["holm", "bonferroni", "benjamini_hochberg", "benjamini_krieger_yekutieli"]
    ),
)
@settings(max_examples=50)
def test_hypothesis_finite_bounds_and_json_safety(
    columns: list[list[float]], adjustment: str
) -> None:
    result = run_dunn(columns, adjustment=adjustment)
    dumped = json.dumps(result.model_dump(), allow_nan=False)
    assert "NaN" not in dumped and "Infinity" not in dumped
    p_values = [
        (index, c.p_value)
        for index, c in enumerate(result.comparisons)
        if c.available and c.p_value is not None
    ]
    assert len(p_values) == result.adjustment.family_size
    for index, p_value in p_values:
        comparison = result.comparisons[index]
        assert 0.0 <= p_value <= 1.0
        assert comparison.adjusted_p_value is not None
        assert 0.0 <= comparison.adjusted_p_value <= 1.0
        if adjustment in ("holm", "bonferroni", "benjamini_hochberg"):
            assert p_value - 1e-12 <= comparison.adjusted_p_value
        assert comparison.z_value is not None and math.isfinite(comparison.z_value)
    for group in result.group_summaries:
        for value in (group.mean, group.sd, group.median, group.rank_sum, group.mean_rank):
            assert value is None or math.isfinite(value)
    if result.total_n > 0:
        assert result.group_summaries
    assert np.all(np.isfinite([c.z_value for c in result.comparisons if c.z_value is not None]))
