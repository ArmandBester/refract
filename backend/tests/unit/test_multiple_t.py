from __future__ import annotations

import json
import math
from itertools import zip_longest

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from app.stats.multiple_t import (
    MultipleTColumn,
    MultipleTInput,
    MultipleTInputError,
    MultipleTParams,
    MultipleTResult,
    compute_multiple_t,
)
from app.stats.multiple_t_adjust import adjust_p_values

Cell = float | None | str


def _cell(value: Cell) -> str | None:
    return value if value is None or isinstance(value, str) else str(value)


def _rows(columns: list[list[Cell]]) -> list[list[str | None]]:
    return [[_cell(value) for value in row] for row in zip_longest(*columns, fillvalue=None)]


def run_multiple(
    columns: list[list[Cell]],
    titles: list[str] | None = None,
    *,
    kind: str = "column",
    groups: list[str | None] | None = None,
    **params: object,
) -> MultipleTResult:
    resolved = MultipleTParams(**params)  # type: ignore[arg-type]
    if titles is None:
        titles = [f"G{index + 1}" for index in range(len(columns))]
    group_labels = groups if groups is not None else [None] * len(columns)
    return compute_multiple_t(
        MultipleTInput(
            table_id=1,
            table_name="Test",
            kind=kind,
            columns=[
                MultipleTColumn(title=title, group=group)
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


def test_defaults_all_pairs_groups_and_checklist() -> None:
    result = run_multiple(
        [
            [1.0, 2.0, 3.0, 4.0],
            [4.0, 5.0, 6.0, 7.0],
            [7.0, 8.0, 9.0, 10.0],
        ]
    )
    assert result.params == MultipleTParams()
    assert result.params.test == "student_t"
    assert result.params.comparison_mode == "all_pairs"
    assert result.params.adjustment == "benjamini_hochberg"
    assert [(g.group_index, g.title, g.column_indices) for g in result.groups] == [
        (0, "G1", [0]),
        (1, "G2", [1]),
        (2, "G3", [2]),
    ]
    assert [(c.group_a_index, c.group_b_index) for c in result.comparisons] == [
        (0, 1),
        (0, 2),
        (1, 2),
    ]
    assert result.adjustment.total_comparisons == 3
    assert result.adjustment.family_size == 3
    assert all(c.available for c in result.comparisons)
    assert all(c.p_value is not None and 0.0 <= c.p_value <= 1.0 for c in result.comparisons)
    names = [check.name for check in result.checks]
    assert names == [
        "Numeric data",
        "At least 2 numeric values per group",
        "Nonzero variability",
        "Approximately normal data",
        "Multiple-comparison control",
        "Independent observations",
    ]
    assert all(
        check.status in {"passed", "warning", "failed", "not_applicable"} for check in result.checks
    )
    assert "Student two-sample t test" in result.summary
    assert "Benjamini-Hochberg" in result.summary
    assert "unadjusted" in result.summary
    json.dumps(result.model_dump(), allow_nan=False)


def test_vs_control_order_and_out_of_range() -> None:
    result = run_multiple(
        [
            [1.0, 2.0, 2.5, 3.0],
            [5.0, 6.0, 6.5, 7.0],
            [2.0, 3.0, 3.5, 4.0],
        ],
        comparison_mode="vs_control",
        control_group=0,
        adjustment="bonferroni",
        test="welch_t",
    )
    assert result.params.control_group == 0
    assert [(c.group_a_index, c.group_b_index) for c in result.comparisons] == [
        (1, 0),
        (2, 0),
    ]
    assert all(c.group_b_title == "G1" for c in result.comparisons)
    assert result.comparisons[0].estimate is not None and result.comparisons[0].estimate > 0

    control_last = run_multiple(
        [
            [1.0, 2.0, 2.5, 3.0],
            [5.0, 6.0, 6.5, 7.0],
            [2.0, 3.0, 3.5, 4.0],
        ],
        comparison_mode="vs_control",
        control_group=2,
    )
    assert [(c.group_a_index, c.group_b_index) for c in control_last.comparisons] == [
        (0, 2),
        (1, 2),
    ]
    for mode in ("vs_control", "all_pairs"):
        with pytest.raises(MultipleTInputError, match="control_group"):
            run_multiple(
                [[1.0, 2.0], [3.0, 4.0]],
                comparison_mode=mode,
                control_group=5,
            )


def test_grouped_pooling_preserves_shared_grouping_rules() -> None:
    result = run_multiple(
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
    assert result.comparisons[0].group_a_title == "Set A"
    assert result.comparisons[0].group_b_title == "Set B"


def test_blank_titles_and_wrong_kinds_or_too_few_groups() -> None:
    result = run_multiple([[1.0, 2.0, 3.0], [4.0, 5.0, 6.0]], titles=["", " "])
    assert [g.title for g in result.groups] == ["Column 1", "Column 2"]
    with pytest.raises(MultipleTInputError, match="Column and Grouped"):
        run_multiple([[1.0, 2.0], [3.0, 4.0]], kind="xy")
    with pytest.raises(MultipleTInputError, match="At least two groups"):
        run_multiple([[1.0, 2.0, 3.0]])


def test_unavailable_comparisons_are_excluded_from_adjustment() -> None:
    result = run_multiple(
        [
            [1.0, 2.0, 3.0, 4.0],
            [5.0, 6.0, 7.0, 8.0],
            [9.0],  # n = 1 -> unavailable against everyone
            [10.0],  # n = 1
        ]
    )
    assert len(result.comparisons) == 6
    unavailable = [c for c in result.comparisons if not c.available]
    assert len(unavailable) == 5
    assert all(c.p_value is None and c.adjusted_p_value is None for c in unavailable)
    assert all(c.raw_rejected is None and c.rejected is None for c in unavailable)
    assert all(c.note for c in unavailable)
    assert result.adjustment.total_comparisons == 6
    assert result.adjustment.family_size == 1
    single = next(c for c in result.comparisons if c.available)
    assert single.adjusted_p_value == pytest.approx(single.p_value)

    constant = run_multiple(
        [
            [7.0] * 6,
            [7.0] * 6,
            [1.0, 2.0, 3.0, 4.0, 5.0, 6.0],
        ],
        adjustment="bonferroni",
    )
    zero_var_pair = next(
        c for c in constant.comparisons if c.group_a_index == 0 and c.group_b_index == 1
    )
    assert zero_var_pair.available is False
    assert zero_var_pair.note and "standard error is zero" in zero_var_pair.note
    assert constant.adjustment.family_size == 2

    all_constant = run_multiple(
        [[5.0] * 4, [5.0] * 4],
        adjustment="benjamini_krieger_yekutieli",
    )
    assert all_constant.adjustment.family_size == 0
    assert all_constant.adjustment.raw_rejections == 0
    assert all_constant.adjustment.adjusted_rejections == 0


def test_adjustment_methods_known_values_and_consistency() -> None:
    p_values = [0.01, 0.04, 0.03, 0.002]
    assert adjust_p_values(p_values, "bonferroni") == pytest.approx([0.04, 0.16, 0.12, 0.008])
    assert adjust_p_values(p_values, "benjamini_hochberg") == pytest.approx(
        [0.02, 0.04, 0.04, 0.008]
    )
    assert adjust_p_values([0.9, 0.9], "bonferroni") == pytest.approx([1.0, 1.0])
    assert adjust_p_values([], "benjamini_hochberg") == []
    for method in ("bonferroni", "benjamini_hochberg", "benjamini_krieger_yekutieli"):
        adjusted = adjust_p_values(p_values, method)
        assert len(adjusted) == len(p_values)
        assert all(0.0 <= value <= 1.0 for value in adjusted)
        # Tied p-values receive tied adjusted p-values.
        tied = adjust_p_values([0.02] * 5, method)
        assert len(set(tied)) == 1
        # Permutation of input permutes the adjusted values identically.
        permuted = list(reversed(p_values))
        assert adjust_p_values(permuted, method) == pytest.approx(list(reversed(adjusted)))


@given(
    p_values=st.lists(st.floats(min_value=0.0, max_value=1.0), min_size=0, max_size=12),
    method=st.sampled_from(["bonferroni", "benjamini_hochberg", "benjamini_krieger_yekutieli"]),
)
@settings(max_examples=80)
def test_adjustment_bounds_and_order_properties(p_values: list[float], method: str) -> None:
    adjusted = adjust_p_values(p_values, method)  # type: ignore[arg-type]
    assert len(adjusted) == len(p_values)
    assert all(math.isfinite(value) and 0.0 <= value <= 1.0 for value in adjusted)
    # Adjusted p-values preserve the ordering of raw p-values.
    for i in range(len(p_values)):
        for j in range(len(p_values)):
            if p_values[i] < p_values[j]:
                assert adjusted[i] <= adjusted[j] + 1e-12
            if p_values[i] == p_values[j]:
                assert adjusted[i] == pytest.approx(adjusted[j], abs=1e-12)
    # More comparisons can never make a Bonferroni-adjusted p smaller.
    if method == "bonferroni" and p_values:
        shorter = adjust_p_values(p_values[:-1], method)
        assert all(shorter[k] <= adjusted[k] + 1e-15 for k in range(len(shorter)))


def test_alternatives_confidence_intervals_alpha_and_beta() -> None:
    columns = [
        [1.0, 2.0, 2.5, 3.0, 3.5, 4.0],
        [5.0, 6.0, 6.5, 7.0, 7.5, 8.0],
        [2.0, 2.2, 2.4, 2.6, 2.8, 3.0],
    ]
    two_sided = run_multiple(columns, comparison_mode="vs_control", control_group=0)
    greater = run_multiple(
        columns,
        comparison_mode="vs_control",
        control_group=0,
        alternative="greater",
        confidence_level=0.9,
    )
    less = run_multiple(
        columns,
        comparison_mode="vs_control",
        control_group=0,
        alternative="less",
        confidence_level=0.9,
    )
    for a, g, less_cmp in zip(
        two_sided.comparisons, greater.comparisons, less.comparisons, strict=True
    ):
        assert g.p_value is not None and less_cmp.p_value is not None
        assert a.p_value is not None
        assert g.p_value + less_cmp.p_value == pytest.approx(1.0)
        assert g.ci_lower is not None and g.ci_upper is None
        assert less_cmp.ci_lower is None and less_cmp.ci_upper is not None

    strict = run_multiple(columns, alpha=0.01)
    loose = run_multiple(columns, alpha=0.2)
    assert [c.p_value for c in strict.comparisons] == pytest.approx(
        [c.p_value for c in loose.comparisons]
    )
    assert [c.adjusted_p_value for c in strict.comparisons] == pytest.approx(
        [c.adjusted_p_value for c in loose.comparisons]
    )
    assert loose.adjustment.raw_rejections >= strict.adjustment.raw_rejections
    assert loose.adjustment.adjusted_rejections >= strict.adjustment.adjusted_rejections


def test_scaling_extreme_values_and_json_safety() -> None:
    base_columns = [
        [1.0, 2.0, 2.5, 3.0, 3.5, 4.0],
        [10.0, 11.0, 11.5, 12.0, 12.5, 13.0],
        [-3.0, -2.0, -1.5, -1.0, -0.5, 0.0],
    ]
    base = run_multiple(base_columns)
    scaled = run_multiple([[value * 8.0 for value in col] for col in base_columns])
    for left, right in zip(base.comparisons, scaled.comparisons, strict=True):
        _close(left.statistic, right.statistic)
        _close(left.p_value, right.p_value)
        _close(left.adjusted_p_value, right.adjusted_p_value)
        _close(left.effect_size, right.effect_size)
        _close(
            None if left.estimate is None else left.estimate * 8.0,
            right.estimate,
        )
        _close(
            None if left.ci_lower is None else left.ci_lower * 8.0,
            right.ci_lower,
        )
        _close(
            None if left.ci_upper is None else left.ci_upper * 8.0,
            right.ci_upper,
        )
    for left, right in zip(base.group_summaries, scaled.group_summaries, strict=True):
        _close(
            None if left.mean is None else left.mean * 8.0,
            right.mean,
        )
        _close(
            None if left.sd is None else left.sd * 8.0,
            right.sd,
        )

    huge = run_multiple(
        [
            [1e308, 1.1e308, 0.9e308],
            [-1e308, -1.1e308, -0.9e308],
            [1e307, 1.2e307, 1.1e307],
        ]
    )
    dumped = json.dumps(huge.model_dump(), allow_nan=False)
    assert "NaN" not in dumped and "Infinity" not in dumped
    for comparison in huge.comparisons:
        for field in ("statistic", "df", "p_value", "adjusted_p_value", "estimate"):
            value = getattr(comparison, field)
            assert value is None or math.isfinite(value)


def test_small_values_preserved_and_effects_sign_flip() -> None:
    base = run_multiple(
        [
            [1.0, 2.0, 3.0, 4.0],
            [5.0, 6.0, 7.0, 8.0],
        ]
    )
    tiny = run_multiple(
        [
            [1e-200, 2e-200, 3e-200, 4e-200],
            [5e-200, 6e-200, 7e-200, 8e-200],
        ]
    )
    assert base.comparisons[0].statistic == pytest.approx(tiny.comparisons[0].statistic)
    assert base.comparisons[0].p_value == pytest.approx(tiny.comparisons[0].p_value)

    swapped = run_multiple(
        [
            [5.0, 6.0, 7.0, 8.0],
            [1.0, 2.0, 3.0, 4.0],
        ]
    )
    assert base.comparisons[0].statistic == pytest.approx(-(swapped.comparisons[0].statistic or 0))
    assert base.comparisons[0].estimate == pytest.approx(-(swapped.comparisons[0].estimate or 0))
    assert base.comparisons[0].effect_size == pytest.approx(
        -(swapped.comparisons[0].effect_size or 0)
    )
