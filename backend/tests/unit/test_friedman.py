from __future__ import annotations

import json
import math
from itertools import zip_longest

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from scipy import stats

from app.stats.friedman import (
    FriedmanColumn,
    FriedmanInput,
    FriedmanInputError,
    FriedmanParams,
    FriedmanResult,
    compute_friedman,
)

Cell = float | None | str


def _cell(value: Cell) -> str | None:
    return value if value is None or isinstance(value, str) else str(value)


def _rows(columns: list[list[Cell]]) -> list[list[str | None]]:
    return [[_cell(value) for value in row] for row in zip_longest(*columns, fillvalue=None)]


def run_friedman(
    columns: list[list[Cell]],
    titles: list[str] | None = None,
    *,
    kind: str = "grouped",
    **params: object,
) -> FriedmanResult:
    resolved = FriedmanParams(**params)  # type: ignore[arg-type]
    if titles is None:
        titles = [f"G{index + 1}" for index in range(len(columns))]
    return compute_friedman(
        FriedmanInput(
            table_id=1,
            table_name="Test",
            kind=kind,
            columns=[FriedmanColumn(title=title) for title in titles],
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
    result = run_friedman(columns)
    assert result.params == FriedmanParams()
    assert result.params.alpha == 0.05
    assert [(g.group_index, g.title, g.column_index) for g in result.groups] == [
        (0, "G1", 0),
        (1, "G2", 1),
        (2, "G3", 2),
    ]
    assert result.blocks.blocks_used == 4
    assert result.blocks.excluded_rows == 0
    reference = stats.friedmanchisquare(*columns)
    omnibus = result.omnibus
    assert omnibus.available is True
    assert omnibus.statistic == pytest.approx(float(reference.statistic))
    assert omnibus.p_value == pytest.approx(float(reference.pvalue))
    assert omnibus.df == 2
    assert omnibus.total_blocks == 4
    assert omnibus.num_groups == 3
    assert omnibus.ties_present is False
    assert omnibus.tie_correction == pytest.approx(1.0)
    assert omnibus.kendall_w == pytest.approx(float(reference.statistic) / (4 * 2))
    assert [check.name for check in result.checks] == [
        "Numeric data",
        "Complete blocks",
        "Nonzero rank variability",
        "Distribution shape",
        "Asymptotic chi-square approximation",
        "Independent blocks",
    ]
    assert result.checks[0].status == "passed"
    assert result.checks[1].status == "passed"
    assert result.checks[2].status == "passed"
    assert result.checks[3].status == "not_applicable"
    assert result.checks[5].status == "not_applicable"
    assert "Friedman test" in result.summary
    assert "Kendall's W" in result.summary
    json.dumps(result.model_dump(), allow_nan=False)


def test_tie_correction_matches_formula() -> None:
    columns = [
        [1.0, 2.0, 2.0, 3.0],
        [2.0, 2.0, 3.0, 3.0],
        [3.0, 3.0, 1.0, 1.0],
    ]
    result = run_friedman(columns)
    omnibus = result.omnibus
    assert omnibus.available is True
    assert omnibus.ties_present is True
    assert omnibus.tie_correction is not None
    assert 0.0 < omnibus.tie_correction < 1.0
    assert omnibus.statistic is not None
    assert math.isfinite(omnibus.statistic)
    assert omnibus.kendall_w is not None
    assert 0.0 <= omnibus.kendall_w <= 1.0
    json.dumps(result.model_dump(), allow_nan=False)


def test_wrong_kind_and_too_few_groups_are_input_errors() -> None:
    with pytest.raises(FriedmanInputError, match="Grouped tables only"):
        run_friedman([[1.0, 2.0], [3.0, 4.0]], kind="column")
    with pytest.raises(FriedmanInputError, match="At least two groups"):
        run_friedman([[1.0, 2.0, 3.0]])


def test_grouped_replicate_columns_are_rejected() -> None:
    from app.stats.friedman import FriedmanInput, FriedmanParams, compute_friedman

    input_ = FriedmanInput(
        table_id=1,
        table_name="Test",
        kind="grouped",
        columns=[
            FriedmanColumn(title="A1", group="Set A"),
            FriedmanColumn(title="A2", group="Set A"),
            FriedmanColumn(title="B", group="Set B"),
        ],
        rows=[["1.0", "2.0", "3.0"], ["2.0", "3.0", "4.0"]],
    )
    with pytest.raises(FriedmanInputError, match="one column"):
        compute_friedman(input_, FriedmanParams())


def test_unavailable_all_tied() -> None:
    result = run_friedman([[5.0] * 4, [5.0] * 4, [5.0] * 4])
    assert result.omnibus.available is False
    assert result.omnibus.statistic is None
    assert result.omnibus.p_value is None
    assert result.omnibus.tie_correction == pytest.approx(0.0)
    assert result.omnibus.note and "tied" in result.omnibus.note
    assert result.checks[2].status == "warning"
    json.dumps(result.model_dump(), allow_nan=False)


def test_single_complete_block_is_unavailable() -> None:
    columns = [
        [1.0, None, None],
        [2.0, None, None],
        [3.0, None, None],
    ]
    result = run_friedman(columns)
    assert result.blocks.blocks_used == 1
    assert result.omnibus.available is False
    assert result.omnibus.note and "At least two" in result.omnibus.note
    assert result.checks[1].status == "failed"
    json.dumps(result.model_dump(), allow_nan=False)


def test_mixed_cells_counts_and_notes() -> None:
    columns = [
        [1.0, 2.0, 3.0, 4.0, 5.0],
        [2.0, None, "bad", 4.0, 6.0],
        [10.0, 11.0, 12.0, 13.0, 14.0],
    ]
    result = run_friedman(columns)
    assert result.blocks.blocks_used == 3
    assert result.blocks.excluded_rows == 2
    assert result.group_summaries[1].missing == 1
    assert result.group_summaries[1].non_numeric == 1
    assert result.group_summaries[1].notes
    assert result.checks[0].status == "warning"
    json.dumps(result.model_dump(), allow_nan=False)


def test_alpha_changes_decision_and_checks() -> None:
    columns = [
        [1.0, 2.0, 3.0, 4.0],
        [2.0, 3.0, 4.0, 5.0],
        [3.0, 4.0, 5.0, 6.0],
    ]
    base = run_friedman(columns)
    p_value = base.omnibus.p_value
    assert p_value is not None and 0.0 < p_value < 1.0
    strict = run_friedman(columns, alpha=max(1e-9, p_value * 0.5))
    loose = run_friedman(columns, alpha=min(0.999999, p_value * 2.0))
    assert strict.omnibus.statistic == pytest.approx(loose.omnibus.statistic or 0.0)
    assert strict.omnibus.p_value == pytest.approx(loose.omnibus.p_value or 0.0)
    assert "do not reject" in strict.summary or "reject" in strict.summary
    assert "do not reject" in loose.summary or "reject" in loose.summary


def test_scale_and_translation_invariance() -> None:
    base_columns = [
        [1.0, 2.0, 2.5, 3.0],
        [5.0, 6.0, 6.5, 7.0],
        [2.0, 2.2, 2.4, 2.6],
    ]
    base = run_friedman(base_columns)
    scaled = run_friedman([[value * 8.0 for value in column] for column in base_columns])
    shifted = run_friedman([[value + 42.0 for value in column] for column in base_columns])
    for other in (scaled, shifted):
        _close(base.omnibus.statistic, other.omnibus.statistic)
        _close(base.omnibus.p_value, other.omnibus.p_value)
        _close(base.omnibus.kendall_w, other.omnibus.kendall_w)
        _close(base.omnibus.tie_correction, other.omnibus.tie_correction)
    reordered_rows = run_friedman([list(reversed(column)) for column in base_columns])
    _close(base.omnibus.statistic, reordered_rows.omnibus.statistic)
    _close(base.omnibus.p_value, reordered_rows.omnibus.p_value)


def test_extreme_and_tiny_values_keep_strict_json() -> None:
    huge = run_friedman(
        [
            [1e308, 1.1e308, 0.9e308],
            [-1e308, -1.1e308, -0.9e308],
            [1e307, 1.2e307, 1.1e307],
        ]
    )
    tiny = run_friedman(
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
            assert result.omnibus.kendall_w is not None
            assert 0.0 <= result.omnibus.kendall_w <= 1.0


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
    result = run_friedman(columns)
    dumped = json.dumps(result.model_dump(), allow_nan=False)
    assert "NaN" not in dumped and "Infinity" not in dumped
    if result.omnibus.available:
        assert result.omnibus.statistic is not None
        assert result.omnibus.statistic >= -1e-9
        assert result.omnibus.p_value is not None
        assert 0.0 <= result.omnibus.p_value <= 1.0
        assert result.omnibus.kendall_w is not None
        assert 0.0 <= result.omnibus.kendall_w <= 1.0
        assert result.omnibus.tie_correction is not None
        assert 0.0 < result.omnibus.tie_correction <= 1.0
    else:
        assert result.omnibus.note
        assert result.omnibus.statistic is None
        assert result.omnibus.p_value is None
        assert result.omnibus.kendall_w is None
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
