from __future__ import annotations

import json
import math
from itertools import zip_longest

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from scipy import stats

from app.stats.repeated_measures_posthoc import (
    RepeatedMeasuresPosthocColumn,
    RepeatedMeasuresPosthocInput,
    RepeatedMeasuresPosthocInputError,
    RepeatedMeasuresPosthocParams,
    RepeatedMeasuresPosthocResult,
    compute_repeated_measures_posthoc,
)

Cell = float | None | str


def _cell(value: Cell) -> str | None:
    return value if value is None or isinstance(value, str) else str(value)


def _rows(columns: list[list[Cell]]) -> list[list[str | None]]:
    return [[_cell(value) for value in row] for row in zip_longest(*columns, fillvalue=None)]


def run_repeated_measures_posthoc(
    columns: list[list[Cell]],
    titles: list[str] | None = None,
    *,
    kind: str = "grouped",
    **params: object,
) -> RepeatedMeasuresPosthocResult:
    resolved = RepeatedMeasuresPosthocParams(**params)  # type: ignore[arg-type]
    if titles is None:
        titles = [f"G{index + 1}" for index in range(len(columns))]
    return compute_repeated_measures_posthoc(
        RepeatedMeasuresPosthocInput(
            table_id=1,
            table_name="Test",
            kind=kind,
            columns=[RepeatedMeasuresPosthocColumn(title=title) for title in titles],
            rows=_rows(columns),
        ),
        resolved,
    )


def _close(left: float | None, right: float | None, *, rel: float = 1e-9) -> None:
    if left is None or right is None:
        assert left is right
        return
    assert left == pytest.approx(right, rel=rel, abs=1e-12)


def test_defaults_known_values_checks_and_json() -> None:
    columns = [
        [1.0, 2.0, 3.0, 4.0, 5.0],
        [2.0, 4.0, 5.0, 7.0, 8.0],
        [5.0, 6.0, 8.0, 9.0, 11.0],
    ]
    result = run_repeated_measures_posthoc(columns)
    assert result.params == RepeatedMeasuresPosthocParams()
    assert result.params.adjustment == "holm"
    assert [(g.group_index, g.title, g.column_index) for g in result.groups] == [
        (0, "G1", 0),
        (1, "G2", 1),
        (2, "G3", 2),
    ]
    assert len(result.comparisons) == 3
    assert result.adjustment.total_comparisons == 3
    assert result.adjustment.family_size == 3
    assert [check.name for check in result.checks] == [
        "Numeric data",
        "Complete pairs",
        "Approximately normal data",
        "Multiple-comparison control",
        "Independent subjects",
    ]
    assert result.checks[0].status == "passed"
    assert result.checks[1].status == "passed"
    assert result.checks[4].status == "not_applicable"
    assert "Repeated-measures post-hoc" in result.summary
    json.dumps(result.model_dump(), allow_nan=False)


def test_pairs_match_paired_t() -> None:
    columns = [
        [1.0, 2.0, 3.0, 4.0, 5.0, 6.0],
        [2.0, 3.0, 5.0, 6.0, 8.0, 9.0],
    ]
    result = run_repeated_measures_posthoc(columns, adjustment="bonferroni")
    reference = stats.ttest_rel(columns[0], columns[1])
    assert len(result.comparisons) == 1
    comparison = result.comparisons[0]
    assert comparison.available is True
    assert comparison.n_pairs == 6
    assert comparison.mean_difference == pytest.approx(-2.0)
    assert comparison.statistic == pytest.approx(float(reference.statistic))
    assert comparison.p_value == pytest.approx(float(reference.pvalue))
    assert comparison.df == pytest.approx(5.0)
    assert comparison.p_adjusted == pytest.approx(float(reference.pvalue))
    assert comparison.rejected is True
    ci = reference.confidence_interval(confidence_level=0.95)
    assert comparison.ci_lower == pytest.approx(float(ci.low))
    assert comparison.ci_upper == pytest.approx(float(ci.high))
    json.dumps(result.model_dump(), allow_nan=False)


def test_scale_translation_and_row_order_invariance() -> None:
    base_columns = [
        [1.0, 2.0, 3.0, 4.0, 5.0],
        [2.0, 4.0, 5.0, 7.0, 8.0],
        [5.0, 6.0, 8.0, 9.0, 11.0],
    ]
    base = run_repeated_measures_posthoc(base_columns)
    scaled = run_repeated_measures_posthoc(
        [[value * 8.0 for value in column] for column in base_columns]
    )
    shifted = run_repeated_measures_posthoc(
        [[value + 42.0 for value in column] for column in base_columns]
    )
    for other in (scaled, shifted):
        for base_cmp, other_cmp in zip(base.comparisons, other.comparisons, strict=True):
            _close(base_cmp.statistic, other_cmp.statistic)
            _close(base_cmp.p_value, other_cmp.p_value)
            _close(base_cmp.p_adjusted, other_cmp.p_adjusted)
    for base_cmp, scaled_cmp in zip(base.comparisons, scaled.comparisons, strict=True):
        _close(
            base_cmp.mean_difference,
            scaled_cmp.mean_difference / 8.0 if scaled_cmp.mean_difference is not None else None,
        )
    for base_cmp, shifted_cmp in zip(base.comparisons, shifted.comparisons, strict=True):
        _close(base_cmp.mean_difference, shifted_cmp.mean_difference)
    reordered = run_repeated_measures_posthoc([list(reversed(column)) for column in base_columns])
    for base_cmp, reordered_cmp in zip(base.comparisons, reordered.comparisons, strict=True):
        _close(base_cmp.statistic, reordered_cmp.statistic)
        _close(base_cmp.p_value, reordered_cmp.p_value)


def test_wrong_kind_and_too_few_groups_are_input_errors() -> None:
    with pytest.raises(RepeatedMeasuresPosthocInputError, match="Grouped tables only"):
        run_repeated_measures_posthoc([[1.0, 2.0], [3.0, 4.0]], kind="column")
    with pytest.raises(RepeatedMeasuresPosthocInputError, match="At least two groups"):
        run_repeated_measures_posthoc([[1.0, 2.0, 3.0]])


def test_grouped_replicate_columns_are_rejected() -> None:
    input_ = RepeatedMeasuresPosthocInput(
        table_id=1,
        table_name="Test",
        kind="grouped",
        columns=[
            RepeatedMeasuresPosthocColumn(title="A1", group="Set A"),
            RepeatedMeasuresPosthocColumn(title="A2", group="Set A"),
            RepeatedMeasuresPosthocColumn(title="B", group="Set B"),
        ],
        rows=[["1.0", "2.0", "3.0"], ["2.0", "3.0", "4.0"]],
    )
    with pytest.raises(RepeatedMeasuresPosthocInputError, match="one column"):
        compute_repeated_measures_posthoc(input_, RepeatedMeasuresPosthocParams())


def test_unavailable_comparison_with_too_few_pairs() -> None:
    columns = [
        [1.0, 2.0, 3.0],
        [2.0, None, None],
        [5.0, 6.0, 7.0],
    ]
    result = run_repeated_measures_posthoc(columns)
    unavailable = [comparison for comparison in result.comparisons if not comparison.available]
    assert unavailable
    assert all(
        comparison.note
        in {
            "Requires at least 2 complete pairs",
            "All paired differences are identical; the t statistic is undefined",
        }
        for comparison in unavailable
    )
    assert result.checks[1].status == "warning"
    json.dumps(result.model_dump(), allow_nan=False)


def test_mixed_cells_counts_and_notes() -> None:
    columns = [
        [1.0, 2.0, 3.0, 4.0, 5.0],
        [2.0, None, "bad", 4.0, 6.0],
        [10.0, 11.0, 12.0, 13.0, 14.0],
    ]
    result = run_repeated_measures_posthoc(columns)
    assert result.group_summaries[1].missing == 1
    assert result.group_summaries[1].non_numeric == 1
    assert result.group_summaries[1].notes
    assert result.checks[0].status == "warning"
    json.dumps(result.model_dump(), allow_nan=False)


def test_alpha_changes_decision_and_summary() -> None:
    columns = [
        [1.0, 3.0, 2.0, 5.0, 4.0, 2.0, 6.0, 3.0, 5.0, 1.0, 4.0, 2.0],
        [3.0, 5.0, 1.0, 8.0, 2.0, 6.0, 9.0, 2.0, 7.0, 4.0, 2.0, 5.0],
        [2.0, 6.0, 3.0, 4.0, 7.0, 3.0, 5.0, 8.0, 4.0, 2.0, 6.0, 3.0],
    ]
    base = run_repeated_measures_posthoc(columns)
    p_values = [
        comparison.p_adjusted
        for comparison in base.comparisons
        if comparison.p_adjusted is not None
    ]
    assert p_values
    smallest = min(p_values)
    strict = run_repeated_measures_posthoc(columns, alpha=max(1e-6, smallest * 0.5))
    loose = run_repeated_measures_posthoc(columns, alpha=min(0.999, smallest * 1.5))
    assert strict.adjustment.adjusted_rejections <= loose.adjustment.adjusted_rejections
    json.dumps(strict.model_dump(), allow_nan=False)
    json.dumps(loose.model_dump(), allow_nan=False)


def test_extreme_and_tiny_values_keep_strict_json() -> None:
    huge = run_repeated_measures_posthoc(
        [
            [1e308, 1.1e308, 0.9e308],
            [-1e308, -1.1e308, -0.9e308],
            [1e307, 1.2e307, 1.1e307],
        ]
    )
    tiny = run_repeated_measures_posthoc(
        [
            [1e-200, 2e-200, 3e-200, 4e-200],
            [5e-200, 6e-200, 7e-200, 8e-200],
        ]
    )
    for result in (huge, tiny):
        dumped = json.dumps(result.model_dump(), allow_nan=False)
        assert "NaN" not in dumped and "Infinity" not in dumped
        for comparison in result.comparisons:
            if comparison.available:
                assert comparison.statistic is None or math.isfinite(comparison.statistic)
                assert comparison.p_value is None or 0.0 <= comparison.p_value <= 1.0
                assert comparison.p_adjusted is None or 0.0 <= comparison.p_adjusted <= 1.0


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
            max_size=7,
        ),
        min_size=2,
        max_size=5,
    )
)
@settings(max_examples=50)
def test_hypothesis_finite_bounds_and_json_safety(columns: list[list[float]]) -> None:
    result = run_repeated_measures_posthoc(columns)
    dumped = json.dumps(result.model_dump(), allow_nan=False)
    assert "NaN" not in dumped and "Infinity" not in dumped
    for comparison in result.comparisons:
        if comparison.available:
            assert comparison.statistic is None or math.isfinite(comparison.statistic)
            assert comparison.p_value is None or 0.0 <= comparison.p_value <= 1.0
            assert comparison.p_adjusted is None or 0.0 <= comparison.p_adjusted <= 1.0
            assert comparison.mean_difference is None or math.isfinite(comparison.mean_difference)
    for group in result.group_summaries:
        for value in (group.mean, group.sd, group.median):
            assert value is None or math.isfinite(value)
    assert result.checks
