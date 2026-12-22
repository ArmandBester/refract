from __future__ import annotations

import json
import math
from itertools import zip_longest

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from scipy import stats

from app.stats.one_way_anova import (
    OneWayAnovaColumn,
    OneWayAnovaInput,
    OneWayAnovaInputError,
    OneWayAnovaParams,
    OneWayAnovaResult,
    compute_one_way_anova,
)

Cell = float | None | str


def _cell(value: Cell) -> str | None:
    return value if value is None or isinstance(value, str) else str(value)


def _rows(columns: list[list[Cell]]) -> list[list[str | None]]:
    return [[_cell(value) for value in row] for row in zip_longest(*columns, fillvalue=None)]


def run_anova(
    columns: list[list[Cell]],
    titles: list[str] | None = None,
    *,
    kind: str = "column",
    groups: list[str | None] | None = None,
    **params: object,
) -> OneWayAnovaResult:
    resolved = OneWayAnovaParams(**params)  # type: ignore[arg-type]
    if titles is None:
        titles = [f"G{index + 1}" for index in range(len(columns))]
    group_labels = groups if groups is not None else [None] * len(columns)
    return compute_one_way_anova(
        OneWayAnovaInput(
            table_id=1,
            table_name="Test",
            kind=kind,
            columns=[
                OneWayAnovaColumn(title=title, group=group)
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


def test_defaults_groups_known_values_and_checklist() -> None:
    result = run_anova(
        [
            [1.0, 2.0, 3.0, 4.0],
            [2.0, 3.0, 4.0, 5.0],
            [3.0, 4.0, 5.0, 6.0],
        ]
    )
    assert result.params == OneWayAnovaParams()
    assert result.params.test == "ordinary"
    assert result.params.alpha == 0.05
    assert [(g.group_index, g.title, g.column_indices) for g in result.groups] == [
        (0, "G1", [0]),
        (1, "G2", [1]),
        (2, "G3", [2]),
    ]
    assert [g.n for g in result.group_summaries] == [4, 4, 4]
    omnibus = result.omnibus
    assert omnibus.available is True
    assert omnibus.method == "ordinary"
    assert omnibus.df1 == 2.0
    assert omnibus.df2 == 9.0
    assert omnibus.ss_between == pytest.approx(8.0)
    assert omnibus.ss_within == pytest.approx(15.0)
    assert omnibus.ss_total == pytest.approx(23.0)
    assert omnibus.ms_between == pytest.approx(4.0)
    assert omnibus.ms_within == pytest.approx(15.0 / 9.0)
    assert omnibus.statistic == pytest.approx(2.4)
    assert omnibus.p_value == pytest.approx(stats.f.sf(2.4, 2.0, 9.0))
    assert omnibus.eta_squared == pytest.approx(8.0 / 23.0)
    assert omnibus.omega_squared == pytest.approx((8.0 - 2.0 * (15.0 / 9.0)) / (23.0 + 15.0 / 9.0))
    assert omnibus.note is None
    bartlett_ref = stats.bartlett(
        [1.0, 2.0, 3.0, 4.0],
        [2.0, 3.0, 4.0, 5.0],
        [3.0, 4.0, 5.0, 6.0],
    )
    assert result.homogeneity.available is True
    assert result.homogeneity.statistic == pytest.approx(float(bartlett_ref.statistic))
    assert result.homogeneity.df == 2
    assert result.homogeneity.p_value == pytest.approx(float(bartlett_ref.pvalue))
    assert [check.name for check in result.checks] == [
        "Numeric data",
        "At least 2 numeric values per group",
        "Nonzero variability",
        "Approximately normal data",
        "Homogeneity of variance",
        "Independent observations",
    ]
    assert all(
        check.status in {"passed", "warning", "failed", "not_applicable"} for check in result.checks
    )
    assert "Ordinary one-way ANOVA" in result.summary
    assert "eta squared" in result.summary
    assert "Bartlett's test" in result.summary
    json.dumps(result.model_dump(), allow_nan=False)


def test_welch_matches_scipy_and_effect_sizes() -> None:
    columns = [
        [1.0, 2.0, 3.0, 4.0, 5.0],
        [2.0, 4.0, 8.0, 16.0, 32.0],
        [3.0, 3.1, 2.9, 3.2, 2.8],
    ]
    result = run_anova(columns, test="welch")
    omnibus = result.omnibus
    assert omnibus.available is True
    assert omnibus.method == "welch"
    assert omnibus.ss_between is None
    assert omnibus.ss_within is None
    assert omnibus.ss_total is None
    assert omnibus.ms_between is None
    assert omnibus.ms_within is None
    assert omnibus.omega_squared is None
    assert omnibus.note is not None and "Omega squared" in omnibus.note
    reference = stats.f_oneway(*columns, equal_var=False)
    assert omnibus.statistic == pytest.approx(float(reference.statistic))
    assert omnibus.p_value == pytest.approx(float(reference.pvalue))
    assert omnibus.df1 == 2.0
    assert omnibus.df2 is not None and omnibus.df2 > 0.0
    assert omnibus.eta_squared is not None
    assert 0.0 <= omnibus.eta_squared <= 1.0
    assert "Welch one-way ANOVA" in result.summary
    assert "Omega squared is not defined" in result.summary
    json.dumps(result.model_dump(), allow_nan=False)


def test_grouped_pooling_blank_titles_and_group_order() -> None:
    result = run_anova(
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
    assert result.omnibus.available is True
    assert result.omnibus.df1 == 1.0
    assert result.omnibus.df2 == 6.0

    blank = run_anova([[1.0, 2.0, 3.0], [4.0, 5.0, 6.0]], titles=["", " "])
    assert [g.title for g in blank.groups] == ["Column 1", "Column 2"]


def test_wrong_kinds_and_too_few_groups_are_input_errors() -> None:
    with pytest.raises(OneWayAnovaInputError, match="Column and Grouped"):
        run_anova([[1.0, 2.0], [3.0, 4.0]], kind="xy")
    with pytest.raises(OneWayAnovaInputError, match="At least two groups"):
        run_anova([[1.0, 2.0, 3.0]])


def test_unavailable_cases_have_notes_and_null_statistics() -> None:
    single = run_anova([[1.0, 2.0, 3.0], [5.0]])
    assert single.omnibus.available is False
    assert single.omnibus.statistic is None
    assert single.omnibus.p_value is None
    assert single.omnibus.note and "at least 2" in single.omnibus.note
    assert single.homogeneity.available is False
    assert single.homogeneity.note and "at least 2" in single.homogeneity.note
    assert single.checks[1].status == "warning"

    empty = run_anova([[1.0, 2.0, 3.0], [None, None, None]])
    assert empty.omnibus.available is False
    assert empty.group_summaries[1].n == 0
    assert empty.group_summaries[1].mean is None
    assert empty.checks[1].status == "failed"

    constant = run_anova([[7.0] * 5, [9.0] * 5], test="ordinary")
    assert constant.omnibus.available is False
    assert constant.omnibus.note and "Within-group variance is zero" in constant.omnibus.note
    assert constant.homogeneity.available is False
    assert constant.checks[2].status == "warning"

    welch_constant = run_anova([[1.0, 2.0, 3.0, 4.0], [5.0] * 4], test="welch")
    assert welch_constant.omnibus.available is False
    assert welch_constant.omnibus.note and "nonzero variance" in welch_constant.omnibus.note

    for result in (single, empty, constant, welch_constant):
        dumped = json.dumps(result.model_dump(), allow_nan=False)
        assert "NaN" not in dumped and "Infinity" not in dumped


def test_mixed_cells_counts_notes_and_homogeneity_reference() -> None:
    result = run_anova(
        [
            [1.0, 2.0, 3.0, 4.0, 5.0],
            [2.0, None, "bad", 4.0, 6.0, 8.0],
            [10.0, 11.0, 12.0, 13.0, 14.0],
        ],
        test="welch",
        alpha=0.01,
    )
    assert result.group_summaries[1].n == 4
    assert result.group_summaries[1].missing == 1
    assert result.group_summaries[1].non_numeric == 1
    assert result.group_summaries[1].notes
    assert result.checks[0].status == "warning"
    homogeneity_check = next(
        check for check in result.checks if check.name == "Homogeneity of variance"
    )
    assert homogeneity_check.status == "not_applicable"
    assert "does not assume equal variances" in homogeneity_check.detail
    assert "Bartlett's test p" in homogeneity_check.detail


def test_alpha_changes_checklist_but_not_omnibus() -> None:
    columns = [
        [1.0, 2.0, 3.0, 4.0, 5.0],
        [2.0, 3.0, 4.0, 5.0, 6.0],
    ]
    strict = run_anova(columns, alpha=0.001)
    loose = run_anova(columns, alpha=0.5)
    assert strict.omnibus.statistic == pytest.approx(loose.omnibus.statistic or 0.0)
    assert strict.omnibus.p_value == pytest.approx(loose.omnibus.p_value or 0.0)
    assert strict.omnibus.eta_squared == pytest.approx(loose.omnibus.eta_squared or 0.0)
    assert "reject" in loose.summary
    assert "do not reject" in strict.summary


def test_scale_invariance_and_extreme_values() -> None:
    base_columns = [
        [1.0, 2.0, 2.5, 3.0, 3.5, 4.0],
        [5.0, 6.0, 6.5, 7.0, 7.5, 8.0],
        [2.0, 2.2, 2.4, 2.6, 2.8, 3.0],
    ]
    base = run_anova(base_columns)
    scaled = run_anova([[value * 8.0 for value in column] for column in base_columns])
    for left, right in ((base.omnibus, scaled.omnibus),):
        _close(left.statistic, right.statistic)
        _close(left.p_value, right.p_value)
        _close(left.eta_squared, right.eta_squared)
        _close(left.omega_squared, right.omega_squared)
        _close(
            None if left.ss_between is None else left.ss_between * 64.0,
            right.ss_between,
        )
        _close(
            None if left.ss_within is None else left.ss_within * 64.0,
            right.ss_within,
        )
    _close(base.homogeneity.statistic, scaled.homogeneity.statistic)
    _close(base.homogeneity.p_value, scaled.homogeneity.p_value)
    for left, right in zip(base.group_summaries, scaled.group_summaries, strict=True):
        _close(None if left.mean is None else left.mean * 8.0, right.mean)
        _close(None if left.sd is None else left.sd * 8.0, right.sd)

    huge = run_anova(
        [
            [1e308, 1.1e308, 0.9e308],
            [-1e308, -1.1e308, -0.9e308],
            [1e307, 1.2e307, 1.1e307],
        ]
    )
    dumped = json.dumps(huge.model_dump(), allow_nan=False)
    assert "NaN" not in dumped and "Infinity" not in dumped
    for value in (
        huge.omnibus.statistic,
        huge.omnibus.p_value,
        huge.omnibus.eta_squared,
        huge.omnibus.omega_squared,
        huge.homogeneity.statistic,
        huge.homogeneity.p_value,
    ):
        assert value is None or math.isfinite(value)


def test_tiny_values_and_group_order_permutation() -> None:
    base = run_anova(
        [
            [1.0, 2.0, 3.0, 4.0],
            [5.0, 6.0, 7.0, 8.0],
        ]
    )
    tiny = run_anova(
        [
            [1e-200, 2e-200, 3e-200, 4e-200],
            [5e-200, 6e-200, 7e-200, 8e-200],
        ]
    )
    assert base.omnibus.statistic == pytest.approx(tiny.omnibus.statistic or 0.0)
    assert base.omnibus.p_value == pytest.approx(tiny.omnibus.p_value or 0.0)

    reversed_groups = run_anova(
        [
            [5.0, 6.0, 7.0, 8.0],
            [1.0, 2.0, 3.0, 4.0],
        ]
    )
    assert base.omnibus.statistic == pytest.approx(reversed_groups.omnibus.statistic or 0.0)
    assert base.omnibus.p_value == pytest.approx(reversed_groups.omnibus.p_value or 0.0)
    assert base.omnibus.eta_squared == pytest.approx(reversed_groups.omnibus.eta_squared or 0.0)


@given(
    columns=st.lists(
        st.lists(
            st.floats(
                min_value=-1e6,
                max_value=1e6,
                allow_nan=False,
                allow_infinity=False,
            ),
            min_size=3,
            max_size=8,
        ),
        min_size=2,
        max_size=5,
    )
)
@settings(max_examples=50)
def test_hypothesis_finite_bounds_and_json_safety(columns: list[list[float]]) -> None:
    result = run_anova(columns, test="ordinary")
    dumped = json.dumps(result.model_dump(), allow_nan=False)
    assert "NaN" not in dumped and "Infinity" not in dumped
    if result.omnibus.available:
        assert result.omnibus.statistic is not None
        assert result.omnibus.statistic >= 0.0
        assert result.omnibus.p_value is not None
        assert 0.0 <= result.omnibus.p_value <= 1.0
        if result.omnibus.eta_squared is not None:
            assert 0.0 <= result.omnibus.eta_squared <= 1.0
        if result.omnibus.omega_squared is not None:
            assert math.isfinite(result.omnibus.omega_squared)
    if result.homogeneity.available:
        assert result.homogeneity.p_value is not None
        assert 0.0 <= result.homogeneity.p_value <= 1.0
