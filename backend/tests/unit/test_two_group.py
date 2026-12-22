from __future__ import annotations

import json
import math
import random
from itertools import zip_longest

import numpy as np
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from pydantic import ValidationError

from app.stats.one_sample import OneSampleInput, OneSampleParams, compute_one_sample
from app.stats.two_group import (
    TwoGroupColumn,
    TwoGroupInput,
    TwoGroupInputError,
    TwoGroupParams,
    TwoGroupResult,
    compute_two_group,
)
from app.stats.two_group_nonparametric import kolmogorov_smirnov, mann_whitney
from app.stats.two_group_tests import paired_wilcoxon, unpaired_t

Cell = float | None | str


def _cell(value: Cell) -> str | None:
    return value if value is None or isinstance(value, str) else str(value)


def _rows_from_columns(a: list[Cell], b: list[Cell]) -> list[list[str | None]]:
    return [[_cell(x), _cell(y)] for x, y in zip_longest(a, b, fillvalue=None)]


def run_two_group(a: list[Cell], b: list[Cell], **params: object) -> TwoGroupResult:
    resolved = TwoGroupParams(**params)  # type: ignore[arg-type]
    return compute_two_group(
        TwoGroupInput(
            table_id=1,
            table_name="Test",
            kind="column",
            columns=[
                TwoGroupColumn(title="A"),
                TwoGroupColumn(title="B"),
            ],
            rows=_rows_from_columns(a, b),
        ),
        resolved,
    )


def _close(left: float | None, right: float | None, *, rel: float = 1e-9) -> None:
    if left is None or right is None:
        assert left is right
        return
    assert left == pytest.approx(right, rel=rel, abs=1e-12)


def _assert_test_close(first: TwoGroupResult, second: TwoGroupResult, factor: float = 1.0) -> None:
    left = first.test
    right = second.test
    assert left.available is right.available
    for field in ("statistic", "p_value", "effect_size", "z"):
        _close(getattr(left, field), getattr(right, field))
    for field in ("estimate", "ci_lower", "ci_upper"):
        left_value = getattr(left, field)
        right_value = getattr(right, field)
        _close(
            None if left_value is None else left_value * factor,
            right_value,
        )
    assert left.method == right.method
    assert left.ci_method == right.ci_method
    _close(left.df, right.df)
    assert left.ties is right.ties
    assert left.zeros == right.zeros
    assert left.n_used == right.n_used


def test_defaults_column_groups_and_checklist() -> None:
    result = run_two_group([1.0, 2.0, 3.0], [4.0, 5.0, 6.0])
    assert result.params == TwoGroupParams()
    assert result.params.test == "student_t"
    assert result.params.group_a == 0 and result.params.group_b == 1
    assert [(group.title, group.column_indices) for group in result.groups] == [
        ("A", [0]),
        ("B", [1]),
    ]
    assert result.group_a.n == 3 and result.group_b.n == 3
    assert result.paired is None
    assert result.test.available
    assert result.test.estimate == pytest.approx(-3.0)
    assert result.test.df == 4.0
    names = [check.name for check in result.checks]
    assert names == [
        "Numeric data",
        "At least 2 numeric values per group",
        "Nonzero variability",
        "Approximately normal data",
        "Independent observations",
    ]
    assert all(
        check.status in {"passed", "warning", "failed", "not_applicable"} for check in result.checks
    )
    assert "Student two-sample t test" in result.summary
    assert "A" in result.summary and "B" in result.summary
    json.dumps(result.model_dump(), allow_nan=False)


def test_welch_paired_t_and_one_sample_equivalence() -> None:
    wide = run_two_group(
        [-2.5, 0.4, 1.1, 2.0, 3.6, 5.2, 7.0, 9.8],
        [4.0, 4.2, 4.5, 5.0, 5.5, 5.8, 6.1, 6.4],
        test="welch_t",
        alternative="greater",
        confidence_level=0.9,
    )
    assert wide.test.available
    assert wide.test.df is not None
    df_student = run_two_group(
        [-2.5, 0.4, 1.1, 2.0, 3.6, 5.2, 7.0, 9.8],
        [4.0, 4.2, 4.5, 5.0, 5.5, 5.8, 6.1, 6.4],
    ).test.df
    assert df_student == 14.0
    assert wide.test.df != pytest.approx(df_student)
    assert wide.test.ci_lower is not None and wide.test.ci_upper is None

    paired = run_two_group(
        [5.1, 6.2, 4.8, 7.4, 6.0, 5.5, 7.1, 6.7],
        [4.8, 5.9, 4.5, 7.0, 5.7, 5.0, 6.8, 6.3],
        test="paired_t",
        confidence_level=0.9,
    )
    assert paired.paired is not None
    assert paired.paired.pairs_used == 8
    assert paired.test.df == 7.0
    differences = [
        a - b
        for a, b in zip(
            [5.1, 6.2, 4.8, 7.4, 6.0, 5.5, 7.1, 6.7],
            [4.8, 5.9, 4.5, 7.0, 5.7, 5.0, 6.8, 6.3],
            strict=True,
        )
    ]
    one = (
        compute_one_sample(
            OneSampleInput(
                table_id=0,
                table_name="diff",
                kind="column",
                column_titles=["D"],
                rows=[[str(value)] for value in differences],
            ),
            OneSampleParams(test="t", null_value=0.0, confidence_level=0.9),
        )
        .columns[0]
        .t_test
    )
    assert one is not None and one.available
    assert paired.test.statistic == pytest.approx(one.statistic)
    assert paired.test.p_value == pytest.approx(one.p_value)
    assert paired.test.estimate == pytest.approx(one.mean_difference)
    assert paired.test.ci_lower == pytest.approx(one.ci_lower)
    assert paired.test.ci_upper == pytest.approx(one.ci_upper)
    assert paired.test.effect_size == pytest.approx(one.effect_size)


def test_known_nonparametric_reference_values_and_method_selection() -> None:
    mw = run_two_group([1, 2, 3, 4, 5, 6], [7, 8, 9, 10, 11, 12], test="mann_whitney")
    assert mw.test.available
    assert mw.test.method == "exact"
    assert mw.test.ci_method == "exact"
    assert mw.test.statistic == pytest.approx(0.0)
    assert mw.test.p_value == pytest.approx(0.0021645021645021645)
    assert mw.test.estimate == pytest.approx(-6.0)
    assert mw.test.ci_lower == pytest.approx(-9.0)
    assert mw.test.ci_upper == pytest.approx(-3.0)
    assert mw.test.achieved_confidence_level == pytest.approx(0.9588744588744589)
    assert mw.test.effect_size == pytest.approx(-1.0)
    assert mw.test.ties is False

    exact_ks = run_two_group(list(range(8)), [10 + 0.5 * index for index in range(8)], test="ks")
    assert exact_ks.test.method == "exact"
    assert exact_ks.test.p_value is not None
    assert exact_ks.test.ties is False

    tied_ks = run_two_group([1, 1, 2, 3, 4, 5], [2, 2, 3, 4, 5, 6], test="ks")
    assert tied_ks.test.method == "asymptotic"
    assert tied_ks.test.ties is True
    assert tied_ks.test.p_value == pytest.approx(0.8927783372501086)

    large_ks = run_two_group(
        [float(index) for index in range(101)],
        [index + 0.5 for index in range(101)],
        test="ks",
    )
    assert large_ks.test.method == "asymptotic"

    small_paired = run_two_group(list(range(49)), [0.0] * 49, test="wilcoxon")
    assert small_paired.test.method == "exact"
    assert small_paired.test.n_used == 48
    assert small_paired.test.zeros == 1

    large_paired = run_two_group(list(range(50)), [0.0] * 50, test="wilcoxon")
    assert large_paired.test.method == "normal_approximation"
    assert large_paired.test.z is not None

    mw_exact = run_two_group(list(range(49)), [100.0 + i for i in range(10)], test="mann_whitney")
    assert mw_exact.test.method == "exact"
    mw_normal = run_two_group(list(range(50)), [100.0 + i for i in range(10)], test="mann_whitney")
    assert mw_normal.test.method == "normal_approximation"
    assert mw_normal.test.z is not None


def test_continuity_correction_affects_asymptotic_results() -> None:
    shifted = [index + 0.25 for index in range(50)] + [index + 0.35 for index in range(50)]
    a = shifted[:50]
    b = shifted[50:]
    with_cc = run_two_group(a, b, test="mann_whitney", continuity_correction=True)
    without_cc = run_two_group(a, b, test="mann_whitney", continuity_correction=False)
    assert with_cc.test.method == "normal_approximation"
    assert with_cc.test.p_value != without_cc.test.p_value
    assert with_cc.test.ci_lower != without_cc.test.ci_lower

    paired_a = [float(index) for index in range(50)]
    paired_b = [0.0] * 50
    wilcoxon_cc = run_two_group(paired_a, paired_b, test="wilcoxon", continuity_correction=True)
    wilcoxon_no = run_two_group(paired_a, paired_b, test="wilcoxon", continuity_correction=False)
    assert wilcoxon_cc.test.p_value != wilcoxon_no.test.p_value
    assert wilcoxon_cc.test.z != wilcoxon_no.test.z


def test_paired_complete_rows_counts_and_summary() -> None:
    a: list[Cell] = [5.1, 6.2, 4.8, 7.4, "abc", 6.0, 5.5, None]
    b: list[Cell] = [4.8, 5.9, None, 7.0, 6.1, 5.7, 5.0, 6.4]
    result = run_two_group(a, b, test="paired_t")
    assert result.paired is not None
    paired = result.paired
    assert paired.total_rows == 8
    assert paired.pairs_used == 5
    assert paired.excluded_rows == 3
    assert paired.excluded_missing_cells == 2
    assert paired.excluded_non_numeric_cells == 1
    assert paired.mean_difference is not None and paired.sd_difference is not None
    assert result.group_a.n == 5 and result.group_b.n == 5
    assert result.group_a.missing == 1 and result.group_b.missing == 1
    assert result.group_a.non_numeric == 1 and result.group_b.non_numeric == 0
    assert any("complete pair" in note for note in result.group_a.notes)
    statuses = {check.name: check.status for check in result.checks}
    assert statuses["Numeric data"] == "warning"
    assert "paired" in result.summary.lower()
    assert "excluded" in result.summary.lower()


def test_paired_requires_single_column_per_group_and_valid_groups() -> None:
    rows = [["1", "5", "9"], ["2", "6", "10"], ["3", "7", "11"]]
    grouped = compute_two_group(
        TwoGroupInput(
            table_id=2,
            table_name="Grouped",
            kind="grouped",
            columns=[
                TwoGroupColumn(title="Replicate 1", group="Control"),
                TwoGroupColumn(title="Replicate 2", group="Control"),
                TwoGroupColumn(title="Treated", group="Treated"),
            ],
            rows=rows,
        ),
        TwoGroupParams(test="mann_whitney", group_a=0, group_b=1),
    )
    assert [(group.title, group.column_indices) for group in grouped.groups] == [
        ("Control", [0, 1]),
        ("Treated", [2]),
    ]
    assert grouped.group_a.n == 6 and grouped.group_b.n == 3

    with pytest.raises(TwoGroupInputError, match="single column"):
        compute_two_group(
            TwoGroupInput(
                table_id=2,
                table_name="Grouped",
                kind="grouped",
                columns=[
                    TwoGroupColumn(title="Replicate 1", group="Control"),
                    TwoGroupColumn(title="Replicate 2", group="Control"),
                    TwoGroupColumn(title="Treated", group="Treated"),
                ],
                rows=rows,
            ),
            TwoGroupParams(test="paired_t", group_a=0, group_b=1),
        )

    with pytest.raises(TwoGroupInputError, match="At least two groups"):
        compute_two_group(
            TwoGroupInput(
                table_id=2,
                table_name="Grouped",
                kind="grouped",
                columns=[TwoGroupColumn(title="Solo")],
                rows=[["1"]],
            ),
            TwoGroupParams(),
        )
    with pytest.raises(TwoGroupInputError, match="Column and Grouped"):
        compute_two_group(
            TwoGroupInput(
                table_id=3,
                table_name="XY",
                kind="xy",
                columns=[TwoGroupColumn(title="A"), TwoGroupColumn(title="B")],
                rows=[["1", "2"]],
            ),
            TwoGroupParams(),
        )
    with pytest.raises(ValidationError):
        TwoGroupParams(group_a=1, group_b=1)
    with pytest.raises(ValidationError):
        TwoGroupParams(confidence_level=1.0)
    with pytest.raises(ValidationError):
        TwoGroupParams(alpha=0.0)


def test_grouped_paired_single_column_groups_and_ungrouped_columns() -> None:
    rows = [["1", "4", "7"], ["2", "5", "8"], ["3", "9", "7"]]
    result = compute_two_group(
        TwoGroupInput(
            table_id=4,
            table_name="Grouped paired",
            kind="grouped",
            columns=[
                TwoGroupColumn(title="Left", group="Pair A"),
                TwoGroupColumn(title="Right", group="Pair B"),
                TwoGroupColumn(title="Extra", group=None),
            ],
            rows=rows,
        ),
        TwoGroupParams(test="paired_t", group_a=0, group_b=1),
    )
    assert result.paired is not None
    assert result.paired.pairs_used == 3
    assert result.test.available
    assert result.test.df == 2.0


def test_empty_constant_single_and_all_tied_edge_cases() -> None:
    empty = run_two_group([None, None], [None, None])
    assert empty.group_a.n == 0 and empty.group_b.n == 0
    assert not empty.test.available and empty.test.note
    statuses = {check.name: check.status for check in empty.checks}
    assert statuses["At least 2 numeric values per group"] == "failed"
    assert statuses["Numeric data"] == "passed"

    constant = run_two_group([4, 4, 4], [5, 5, 5])
    assert not constant.test.available
    assert "undefined" in (constant.test.note or "")
    statuses = {check.name: check.status for check in constant.checks}
    assert statuses["Nonzero variability"] == "warning"

    paired_constant = run_two_group([5, 7, 9], [4, 6, 8], test="paired_t")
    assert paired_constant.paired is not None
    assert not paired_constant.test.available
    assert "identical" in (paired_constant.test.note or "")

    all_tied_mw = run_two_group([2, 2], [2, 2], test="mann_whitney")
    assert all_tied_mw.test.available
    assert all_tied_mw.test.p_value == pytest.approx(1.0)
    assert all_tied_mw.test.ci_lower is None and all_tied_mw.test.ci_upper is None
    assert all_tied_mw.test.ties is True

    constant_ks = run_two_group([4, 4, 4], [5, 5, 5], test="ks")
    assert constant_ks.test.available
    assert constant_ks.test.statistic == pytest.approx(1.0)
    assert constant_ks.test.ties is True
    statuses = {check.name: check.status for check in constant_ks.checks}
    assert statuses["No ties for exact Kolmogorov-Smirnov"] == "warning"

    all_zero_wilcoxon = run_two_group([2, 2, 2], [2, 2, 2], test="wilcoxon")
    assert all_zero_wilcoxon.test.available
    assert all_zero_wilcoxon.test.n_used == 0
    assert all_zero_wilcoxon.test.zeros == 3
    assert all_zero_wilcoxon.test.p_value == pytest.approx(1.0)
    statuses = {check.name: check.status for check in all_zero_wilcoxon.checks}
    assert statuses["Nonzero paired differences"] == "warning"

    no_pairs = run_two_group([1, None], [None, 2], test="wilcoxon")
    assert not no_pairs.test.available
    assert no_pairs.paired is not None and no_pairs.paired.pairs_used == 0
    statuses = {check.name: check.status for check in no_pairs.checks}
    assert statuses["At least 1 complete pair"] == "failed"

    single_mw = run_two_group([3], [5], test="mann_whitney")
    assert single_mw.test.available
    assert single_mw.test.p_value == pytest.approx(1.0)
    single_t = run_two_group([3], [5])
    assert not single_t.test.available
    statuses = {check.name: check.status for check in single_t.checks}
    assert statuses["At least 2 numeric values per group"] == "warning"


FLOATS = st.floats(
    min_value=-1e100,
    max_value=1e100,
    allow_nan=False,
    allow_infinity=False,
    width=64,
)


@settings(max_examples=25, deadline=None)
@given(
    a=st.lists(FLOATS, min_size=2, max_size=8),
    b=st.lists(FLOATS, min_size=2, max_size=8),
    seed=st.integers(min_value=0, max_value=10_000),
    test_name=st.sampled_from(["student_t", "welch_t", "mann_whitney", "ks"]),
)
def test_properties_unpaired_permutation_and_json_safety(
    a: list[float], b: list[float], seed: int, test_name: str
) -> None:
    base = run_two_group(a, b, test=test_name)
    rows = _rows_from_columns(a, b)
    shuffled = list(rows)
    random.Random(seed).shuffle(shuffled)
    shuffled_result = compute_two_group(
        TwoGroupInput(
            table_id=1,
            table_name="Test",
            kind="column",
            columns=[TwoGroupColumn(title="A"), TwoGroupColumn(title="B")],
            rows=shuffled,
        ),
        TwoGroupParams(test=test_name),  # type: ignore[arg-type]
    )
    _assert_test_close(base, shuffled_result)
    assert 0.0 <= (base.test.p_value or 0.0) <= 1.0
    if base.test.available:
        assert base.test.p_value is not None
        assert 0.0 <= base.test.p_value <= 1.0
    if base.test.ci_lower is not None and base.test.ci_upper is not None:
        assert base.test.ci_lower <= base.test.ci_upper
    if test_name in {"student_t", "welch_t"} and base.test.available:
        assert base.test.ci_lower is not None and base.test.ci_upper is not None
        assert base.test.estimate is not None
        assert base.test.ci_lower <= base.test.estimate <= base.test.ci_upper
    json.dumps(base.model_dump(), allow_nan=False)


@settings(max_examples=25, deadline=None)
@given(
    a=st.lists(FLOATS, min_size=2, max_size=8),
    b=st.lists(FLOATS, min_size=2, max_size=8),
    multiplier=st.sampled_from([2.0, 4.0, 0.5]),
    test_name=st.sampled_from(
        ["student_t", "welch_t", "paired_t", "mann_whitney", "wilcoxon", "ks"]
    ),
)
def test_properties_scale_equivariance(
    a: list[float], b: list[float], multiplier: float, test_name: str
) -> None:
    base = run_two_group(a, b, test=test_name)
    scaled = run_two_group(
        [value * multiplier for value in a],
        [value * multiplier for value in b],
        test=test_name,
    )
    _assert_test_close(base, scaled, factor=multiplier)
    _close(
        None if base.group_a.mean is None else base.group_a.mean * multiplier,
        scaled.group_a.mean,
    )
    _close(
        None if base.group_b.sd is None else base.group_b.sd * multiplier,
        scaled.group_b.sd,
    )
    json.dumps(scaled.model_dump(), allow_nan=False)


@pytest.mark.parametrize(
    "test_name",
    ["student_t", "welch_t", "paired_t", "mann_whitney", "wilcoxon", "ks"],
)
def test_extreme_finite_values_are_json_safe(test_name: str) -> None:
    a = [1e308, 5e307, -8e307, 2e307]
    b = [-1e308, 4e307, 6e307, -2e307]
    result = run_two_group(a, b, test=test_name)
    assert result.table_id == 1
    dumped = result.model_dump()
    json.dumps(dumped, allow_nan=False)
    if result.test.available:
        for field in (
            "statistic",
            "df",
            "p_value",
            "estimate",
            "ci_lower",
            "ci_upper",
            "effect_size",
            "z",
        ):
            value = getattr(result.test, field)
            assert value is None or math.isfinite(value), field


def test_low_level_test_functions_handle_direct_arrays() -> None:
    a = [1.0, 2.0, 3.0, 4.0]
    b = [2.0, 4.0, 6.0, 8.0, 10.0]
    params = TwoGroupParams(test="mann_whitney")
    mw = mann_whitney(np.asarray(a), np.asarray(b), params)
    assert mw.available and mw.p_value is not None and 0.0 <= mw.p_value <= 1.0
    ks = kolmogorov_smirnov(np.asarray(a), np.asarray(b), params)
    assert ks.available and ks.p_value is not None and 0.0 <= ks.p_value <= 1.0
    t_result = unpaired_t(np.asarray(a), np.asarray(b), TwoGroupParams())
    assert t_result.available and t_result.p_value is not None
    paired = paired_wilcoxon(np.asarray(a), TwoGroupParams(test="wilcoxon"))
    assert paired.available and paired.p_value is not None
