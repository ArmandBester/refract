from __future__ import annotations

import json
import math
from itertools import zip_longest

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from app.stats.nemenyi import (
    NemenyiColumn,
    NemenyiInput,
    NemenyiInputError,
    NemenyiParams,
    NemenyiResult,
    compute_nemenyi,
)

Cell = float | None | str


def _cell(value: Cell) -> str | None:
    return value if value is None or isinstance(value, str) else str(value)


def _rows(columns: list[list[Cell]]) -> list[list[str | None]]:
    return [[_cell(value) for value in row] for row in zip_longest(*columns, fillvalue=None)]


def run_nemenyi(
    columns: list[list[Cell]],
    titles: list[str] | None = None,
    *,
    kind: str = "grouped",
    **params: object,
) -> NemenyiResult:
    resolved = NemenyiParams(**params)  # type: ignore[arg-type]
    if titles is None:
        titles = [f"G{index + 1}" for index in range(len(columns))]
    return compute_nemenyi(
        NemenyiInput(
            table_id=1,
            table_name="Test",
            kind=kind,
            columns=[NemenyiColumn(title=title) for title in titles],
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
        [1.0, 2.0, 3.0, 1.0],
        [2.0, 1.0, 2.0, 3.0],
        [3.0, 3.0, 1.0, 2.0],
    ]
    result = run_nemenyi(columns)
    assert result.params == NemenyiParams()
    assert result.blocks.blocks_used == 4
    assert result.blocks.excluded_rows == 0
    assert result.groups[0].title == "G1"
    assert len(result.comparisons) == 3
    comparison = result.comparisons[0]
    assert comparison.available is True
    assert comparison.p_value is not None
    assert 0.0 <= comparison.p_value <= 1.0
    assert comparison.rejected is False
    assert [check.name for check in result.checks] == [
        "Numeric data",
        "Complete blocks",
        "Nonzero rank variability",
        "Distribution shape",
        "Studentized range approximation",
        "Independent blocks",
    ]
    assert result.checks[0].status == "passed"
    assert result.checks[1].status == "passed"
    assert result.checks[3].status == "not_applicable"
    assert "Nemenyi" in result.summary
    json.dumps(result.model_dump(), allow_nan=False)


def test_wrong_kind_and_too_few_groups_are_input_errors() -> None:
    with pytest.raises(NemenyiInputError, match="Grouped tables only"):
        run_nemenyi([[1.0, 2.0], [3.0, 4.0]], kind="column")
    with pytest.raises(NemenyiInputError, match="At least two groups"):
        run_nemenyi([[1.0, 2.0, 3.0]])


def test_grouped_replicate_columns_are_rejected() -> None:
    from app.stats.nemenyi import NemenyiInput, NemenyiParams, compute_nemenyi

    input_ = NemenyiInput(
        table_id=1,
        table_name="Test",
        kind="grouped",
        columns=[
            NemenyiColumn(title="A1", group="Set A"),
            NemenyiColumn(title="A2", group="Set A"),
            NemenyiColumn(title="B", group="Set B"),
        ],
        rows=[["1.0", "2.0", "3.0"], ["2.0", "3.0", "4.0"]],
    )
    with pytest.raises(NemenyiInputError, match="one column"):
        compute_nemenyi(input_, NemenyiParams())


def test_single_complete_block_is_unavailable() -> None:
    columns = [
        [1.0, None, None],
        [2.0, None, None],
        [3.0, None, None],
    ]
    result = run_nemenyi(columns)
    assert result.blocks.blocks_used == 1
    assert all(not comparison.available for comparison in result.comparisons)
    assert result.checks[1].status == "failed"
    json.dumps(result.model_dump(), allow_nan=False)


def test_mixed_cells_counts_and_notes() -> None:
    columns = [
        [1.0, 2.0, 3.0, 4.0, 5.0],
        [2.0, None, "bad", 4.0, 6.0],
        [10.0, 11.0, 12.0, 13.0, 14.0],
    ]
    result = run_nemenyi(columns)
    assert result.blocks.blocks_used == 3
    assert result.blocks.excluded_rows == 2
    assert result.group_summaries[1].missing == 1
    assert result.group_summaries[1].non_numeric == 1
    assert result.group_summaries[1].notes
    assert result.checks[0].status == "warning"
    json.dumps(result.model_dump(), allow_nan=False)


def test_alpha_changes_rejected_flags() -> None:
    columns = [
        [1.0, 2.0, 3.0, 4.0],
        [2.0, 3.0, 4.0, 5.0],
        [3.0, 4.0, 5.0, 6.0],
    ]
    base = run_nemenyi(columns)
    assert base.comparisons[0].p_value is not None
    p_value = base.comparisons[0].p_value
    strict = run_nemenyi(columns, alpha=max(1e-9, p_value * 0.5))
    loose = run_nemenyi(columns, alpha=min(0.999999, p_value * 2.0))
    assert strict.comparisons[0].rejected is False
    assert loose.comparisons[0].rejected is True
    json.dumps(strict.model_dump(), allow_nan=False)
    json.dumps(loose.model_dump(), allow_nan=False)


def test_scale_and_translation_invariance() -> None:
    base_columns = [
        [1.0, 2.0, 2.5, 3.0],
        [5.0, 6.0, 6.5, 7.0],
        [2.0, 2.2, 2.4, 2.6],
    ]
    base = run_nemenyi(base_columns)
    scaled = run_nemenyi([[value * 8.0 for value in column] for column in base_columns])
    shifted = run_nemenyi([[value + 42.0 for value in column] for column in base_columns])
    for other in (scaled, shifted):
        for left, right in zip(base.comparisons, other.comparisons, strict=True):
            _close(left.q_statistic, right.q_statistic)
            _close(left.p_value, right.p_value)
            _close(left.mean_rank_difference, right.mean_rank_difference)


def test_extreme_and_tiny_values_keep_strict_json() -> None:
    huge = run_nemenyi(
        [
            [1e308, 1.1e308, 0.9e308],
            [-1e308, -1.1e308, -0.9e308],
            [1e307, 1.2e307, 1.1e307],
        ]
    )
    tiny = run_nemenyi(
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
                assert comparison.q_statistic is not None
                assert math.isfinite(comparison.q_statistic)
                assert comparison.p_value is not None
                assert 0.0 <= comparison.p_value <= 1.0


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
    result = run_nemenyi(columns)
    dumped = json.dumps(result.model_dump(), allow_nan=False)
    assert "NaN" not in dumped and "Infinity" not in dumped
    for comparison in result.comparisons:
        if comparison.available:
            assert comparison.q_statistic is not None
            assert comparison.q_statistic >= 0.0
            assert comparison.p_value is not None
            assert 0.0 <= comparison.p_value <= 1.0
    for group in result.group_summaries:
        for value in (group.mean, group.sd, group.median, group.rank_sum, group.mean_rank):
            assert value is None or math.isfinite(value)
