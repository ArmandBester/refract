from __future__ import annotations

import json
import math
from itertools import zip_longest

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from scipy import stats

from app.stats.repeated_measures_anova import (
    RepeatedMeasuresAnovaColumn,
    RepeatedMeasuresAnovaInput,
    RepeatedMeasuresAnovaInputError,
    RepeatedMeasuresAnovaParams,
    RepeatedMeasuresAnovaResult,
    compute_repeated_measures_anova,
)

Cell = float | None | str


def _cell(value: Cell) -> str | None:
    return value if value is None or isinstance(value, str) else str(value)


def _rows(columns: list[list[Cell]]) -> list[list[str | None]]:
    return [[_cell(value) for value in row] for row in zip_longest(*columns, fillvalue=None)]


def run_repeated_measures_anova(
    columns: list[list[Cell]],
    titles: list[str] | None = None,
    *,
    kind: str = "grouped",
    **params: object,
) -> RepeatedMeasuresAnovaResult:
    resolved = RepeatedMeasuresAnovaParams(**params)  # type: ignore[arg-type]
    if titles is None:
        titles = [f"G{index + 1}" for index in range(len(columns))]
    return compute_repeated_measures_anova(
        RepeatedMeasuresAnovaInput(
            table_id=1,
            table_name="Test",
            kind=kind,
            columns=[RepeatedMeasuresAnovaColumn(title=title) for title in titles],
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
    result = run_repeated_measures_anova(columns)
    assert result.params == RepeatedMeasuresAnovaParams()
    assert result.params.alpha == 0.05
    assert [(g.group_index, g.title, g.column_index) for g in result.groups] == [
        (0, "G1", 0),
        (1, "G2", 1),
        (2, "G3", 2),
    ]
    assert result.rows.subjects_used == 5
    assert result.rows.excluded_rows == 0
    omnibus = result.omnibus
    assert omnibus.available is True
    assert omnibus.df1 == 2
    assert omnibus.df2 == 8
    assert omnibus.subjects == 5
    assert omnibus.num_groups == 3
    assert omnibus.statistic is not None and omnibus.statistic > 0
    assert omnibus.p_value is not None and 0.0 <= omnibus.p_value <= 1.0
    assert omnibus.partial_eta_squared is not None
    assert 0.0 <= omnibus.partial_eta_squared <= 1.0
    assert [effect.source for effect in result.effects] == [
        "Conditions",
        "Subjects",
        "Error (Subjects x Conditions)",
        "Total",
    ]
    assert [check.name for check in result.checks] == [
        "Numeric data",
        "Complete subjects",
        "Error variance",
        "Approximately normal residuals",
        "Sphericity",
        "Independent subjects",
    ]
    assert result.checks[0].status == "passed"
    assert result.checks[1].status == "passed"
    assert result.checks[2].status == "passed"
    assert result.checks[5].status == "not_applicable"
    assert result.sphericity.available is True
    assert result.sphericity.mauchly_available is True
    assert result.sphericity.greenhouse_geisser_epsilon is not None
    assert result.sphericity.huynh_feldt_epsilon is not None
    assert 1 / 2 <= result.sphericity.greenhouse_geisser_epsilon <= 1
    assert (
        result.sphericity.greenhouse_geisser_epsilon <= result.sphericity.huynh_feldt_epsilon <= 1
    )
    assert "repeated-measures ANOVA" in result.summary
    assert "partial eta squared" in result.summary
    json.dumps(result.model_dump(), allow_nan=False)


def test_two_conditions_match_paired_t() -> None:
    columns = [
        [1.0, 2.0, 3.0, 4.0, 5.0, 6.0],
        [2.0, 3.0, 5.0, 6.0, 8.0, 9.0],
    ]
    result = run_repeated_measures_anova(columns)
    reference = stats.ttest_rel(columns[0], columns[1])
    assert result.omnibus.available is True
    assert result.omnibus.statistic == pytest.approx(float(reference.statistic) ** 2)
    assert result.omnibus.p_value == pytest.approx(float(reference.pvalue))
    assert result.omnibus.df1 == 1
    assert result.omnibus.df2 == 5
    sphericity = result.sphericity
    assert sphericity.available is True
    assert sphericity.mauchly_available is False
    assert sphericity.mauchly_w is None
    assert sphericity.greenhouse_geisser_epsilon == pytest.approx(1.0)
    assert sphericity.huynh_feldt_epsilon == pytest.approx(1.0)
    assert sphericity.greenhouse_geisser_p_value == pytest.approx(result.omnibus.p_value or 0.0)
    assert "paired t" in result.summary
    json.dumps(result.model_dump(), allow_nan=False)


def test_scale_translation_and_row_order_invariance() -> None:
    base_columns = [
        [1.0, 2.0, 3.0, 4.0, 5.0],
        [2.0, 4.0, 5.0, 7.0, 8.0],
        [5.0, 6.0, 8.0, 9.0, 11.0],
    ]
    base = run_repeated_measures_anova(base_columns)
    scaled = run_repeated_measures_anova(
        [[value * 8.0 for value in column] for column in base_columns]
    )
    shifted = run_repeated_measures_anova(
        [[value + 42.0 for value in column] for column in base_columns]
    )
    for other in (scaled, shifted):
        _close(base.omnibus.statistic, other.omnibus.statistic)
        _close(base.omnibus.p_value, other.omnibus.p_value)
        _close(base.omnibus.partial_eta_squared, other.omnibus.partial_eta_squared)
        _close(base.sphericity.mauchly_w, other.sphericity.mauchly_w)
        _close(
            base.sphericity.greenhouse_geisser_epsilon,
            other.sphericity.greenhouse_geisser_epsilon,
        )
        _close(base.sphericity.huynh_feldt_epsilon, other.sphericity.huynh_feldt_epsilon)
    _close(
        base.effects[0].ss,
        scaled.effects[0].ss / 64.0 if scaled.effects[0].ss is not None else None,
    )
    assert scaled.group_summaries[0].mean == pytest.approx(
        (base.group_summaries[0].mean or 0.0) * 8.0
    )
    assert shifted.group_summaries[0].mean == pytest.approx(
        (base.group_summaries[0].mean or 0.0) + 42.0
    )
    reordered = run_repeated_measures_anova([list(reversed(col)) for col in base_columns])
    _close(base.omnibus.statistic, reordered.omnibus.statistic)
    _close(base.omnibus.p_value, reordered.omnibus.p_value)
    _close(base.sphericity.mauchly_w, reordered.sphericity.mauchly_w)


def test_sphericity_violation_detected() -> None:
    columns = [
        [1.0, 3.0, 2.0, 5.0, 4.0, 2.0, 6.0, 3.0, 5.0, 1.0, 4.0, 2.0],
        [3.0, 5.0, 1.0, 8.0, 2.0, 6.0, 9.0, 2.0, 7.0, 4.0, 2.0, 5.0],
        [2.0, 6.0, 3.0, 4.0, 7.0, 3.0, 5.0, 8.0, 4.0, 2.0, 6.0, 3.0],
        [5.0, 4.0, 6.0, 2.0, 3.0, 8.0, 4.0, 5.0, 9.0, 3.0, 7.0, 4.0],
    ]
    result = run_repeated_measures_anova(columns)
    sphericity = result.sphericity
    assert result.omnibus.available is True
    assert sphericity.available is True
    assert sphericity.mauchly_available is True
    assert sphericity.mauchly_w is not None and 0 < sphericity.mauchly_w < 1
    assert sphericity.mauchly_p_value is not None and sphericity.mauchly_p_value < 0.05
    gg = sphericity.greenhouse_geisser_epsilon
    hf = sphericity.huynh_feldt_epsilon
    assert gg is not None and hf is not None
    assert 1 / 3 <= gg <= hf <= 1
    assert sphericity.greenhouse_geisser_df1 == pytest.approx(gg * 3)
    assert sphericity.huynh_feldt_df1 == pytest.approx(hf * 3)
    assert result.omnibus.p_value is not None
    assert sphericity.greenhouse_geisser_p_value is not None
    assert sphericity.huynh_feldt_p_value is not None
    assert sphericity.greenhouse_geisser_p_value > result.omnibus.p_value
    assert sphericity.huynh_feldt_p_value > result.omnibus.p_value
    assert sphericity.greenhouse_geisser_p_value >= sphericity.huynh_feldt_p_value
    sphericity_check = next(check for check in result.checks if check.name == "Sphericity")
    assert sphericity_check.status == "warning"
    assert "Mauchly" in sphericity_check.detail
    json.dumps(result.model_dump(), allow_nan=False)


def test_near_collinear_sphericity_stays_computable() -> None:
    nc1 = [3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 11.0, 12.0, 13.0, 14.0]
    nc2 = [2.0, 5.0, 4.0, 7.0, 6.0, 9.0, 8.0, 11.0, 10.0, 13.0, 12.0, 15.0]
    nc3 = [7.0, 9.0, 8.0, 12.0, 11.0, 14.0, 13.0, 17.0, 16.0, 19.0, 18.0, 22.0]
    perturbation = [1e-3, -1e-3, 2e-3, -2e-3, 3e-3, -3e-3, 4e-3, -4e-3, 5e-3, -5e-3, 6e-3, -6e-3]
    nc4 = [
        first + second - third + offset
        for first, second, third, offset in zip(nc1, nc2, nc3, perturbation, strict=True)
    ]
    result = run_repeated_measures_anova([nc1, nc2, nc3, nc4])
    sphericity = result.sphericity
    assert sphericity.available is True
    assert sphericity.mauchly_available is True
    assert sphericity.mauchly_w is not None and 0.0 < sphericity.mauchly_w < 1.0
    assert sphericity.mauchly_p_value is not None and 0.0 <= sphericity.mauchly_p_value <= 1.0
    gg = sphericity.greenhouse_geisser_epsilon
    hf = sphericity.huynh_feldt_epsilon
    assert gg is not None and hf is not None
    assert 1.0 / 3.0 <= gg <= hf <= 1.0
    assert sphericity.greenhouse_geisser_p_value is not None
    assert sphericity.huynh_feldt_p_value is not None
    json.dumps(result.model_dump(), allow_nan=False)


def test_wrong_kind_and_too_few_groups_are_input_errors() -> None:
    with pytest.raises(RepeatedMeasuresAnovaInputError, match="Grouped tables only"):
        run_repeated_measures_anova([[1.0, 2.0], [3.0, 4.0]], kind="column")
    with pytest.raises(RepeatedMeasuresAnovaInputError, match="At least two groups"):
        run_repeated_measures_anova([[1.0, 2.0, 3.0]])


def test_grouped_replicate_columns_are_rejected() -> None:
    input_ = RepeatedMeasuresAnovaInput(
        table_id=1,
        table_name="Test",
        kind="grouped",
        columns=[
            RepeatedMeasuresAnovaColumn(title="A1", group="Set A"),
            RepeatedMeasuresAnovaColumn(title="A2", group="Set A"),
            RepeatedMeasuresAnovaColumn(title="B", group="Set B"),
        ],
        rows=[["1.0", "2.0", "3.0"], ["2.0", "3.0", "4.0"]],
    )
    with pytest.raises(RepeatedMeasuresAnovaInputError, match="one column"):
        compute_repeated_measures_anova(input_, RepeatedMeasuresAnovaParams())


def test_zero_error_variance_is_unavailable() -> None:
    base = [10.0, 12.0, 9.0, 11.0, 13.0, 8.0]
    columns = [base, [value + 3.0 for value in base], [value + 7.0 for value in base]]
    result = run_repeated_measures_anova(columns)
    assert result.omnibus.available is False
    assert result.omnibus.statistic is None
    assert result.omnibus.p_value is None
    assert result.omnibus.note and "error variance is zero" in result.omnibus.note
    error_effect = next(effect for effect in result.effects if effect.source.startswith("Error"))
    assert error_effect.ss == 0
    assert error_effect.ms == 0
    assert result.sphericity.available is False
    assert result.sphericity.note and "singular" in result.sphericity.note
    sphericity_check = next(check for check in result.checks if check.name == "Sphericity")
    assert sphericity_check.status in {"warning", "not_applicable"}
    json.dumps(result.model_dump(), allow_nan=False)


def test_single_complete_subject_is_unavailable() -> None:
    columns = [
        [1.0, None, None],
        [2.0, None, None],
        [3.0, None, None],
    ]
    result = run_repeated_measures_anova(columns)
    assert result.rows.subjects_used == 1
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
    result = run_repeated_measures_anova(columns)
    assert result.rows.subjects_used == 3
    assert result.rows.excluded_rows == 2
    assert result.rows.excluded_missing_cells == 1
    assert result.rows.excluded_non_numeric_cells == 1
    assert result.group_summaries[1].missing == 1
    assert result.group_summaries[1].non_numeric == 1
    assert result.group_summaries[1].notes
    assert result.checks[0].status == "warning"
    json.dumps(result.model_dump(), allow_nan=False)


def test_insufficient_subjects_for_sphericity_is_reported() -> None:
    result = run_repeated_measures_anova([[1.0, 2.0, 3.0], [2.0, 4.0, 1.0], [4.0, 2.0, 3.0]])
    assert result.omnibus.available is True
    assert result.sphericity.available is False
    assert result.sphericity.note and "More subjects than conditions" in result.sphericity.note
    sphericity_check = next(check for check in result.checks if check.name == "Sphericity")
    assert sphericity_check.status == "not_applicable"
    json.dumps(result.model_dump(), allow_nan=False)


def test_alpha_changes_decision_and_summary() -> None:
    columns = [
        [1.0, 3.0, 2.0, 5.0, 4.0, 2.0, 6.0, 3.0, 5.0, 1.0, 4.0, 2.0],
        [3.0, 5.0, 1.0, 8.0, 2.0, 6.0, 9.0, 2.0, 7.0, 4.0, 2.0, 5.0],
        [2.0, 6.0, 3.0, 4.0, 7.0, 3.0, 5.0, 8.0, 4.0, 2.0, 6.0, 3.0],
        [5.0, 4.0, 6.0, 2.0, 3.0, 8.0, 4.0, 5.0, 9.0, 3.0, 7.0, 4.0],
    ]
    base = run_repeated_measures_anova(columns)
    p_value = base.omnibus.p_value
    assert p_value is not None and 0.0 < p_value < 1.0
    strict = run_repeated_measures_anova(columns, alpha=max(1e-6, p_value * 0.5))
    loose = run_repeated_measures_anova(columns, alpha=min(0.999, p_value * 1.5))
    assert strict.omnibus.p_value == pytest.approx(loose.omnibus.p_value or 0.0)
    assert "do not reject" in strict.summary
    assert "reject" in loose.summary


def test_extreme_and_tiny_values_keep_strict_json() -> None:
    huge = run_repeated_measures_anova(
        [
            [1e308, 1.1e308, 0.9e308],
            [-1e308, -1.1e308, -0.9e308],
            [1e307, 1.2e307, 1.1e307],
        ]
    )
    tiny = run_repeated_measures_anova(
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
            assert result.sphericity.available is False
        else:
            assert result.omnibus.note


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
    result = run_repeated_measures_anova(columns)
    dumped = json.dumps(result.model_dump(), allow_nan=False)
    assert "NaN" not in dumped and "Infinity" not in dumped
    if result.omnibus.available:
        assert result.omnibus.statistic is not None
        assert result.omnibus.statistic >= 0.0
        assert result.omnibus.p_value is not None
        assert 0.0 <= result.omnibus.p_value <= 1.0
        if result.omnibus.partial_eta_squared is not None:
            assert 0.0 <= result.omnibus.partial_eta_squared <= 1.0
    else:
        assert result.omnibus.note
        assert result.omnibus.statistic is None
        assert result.omnibus.p_value is None
    if result.sphericity.available:
        k = len(result.groups)
        epsilon = result.sphericity.greenhouse_geisser_epsilon
        assert epsilon is not None
        assert 1.0 / (k - 1) - 1e-9 <= epsilon <= 1.0 + 1e-9
        if result.sphericity.mauchly_p_value is not None:
            assert 0.0 <= result.sphericity.mauchly_p_value <= 1.0
        for value in (
            result.sphericity.greenhouse_geisser_p_value,
            result.sphericity.huynh_feldt_p_value,
        ):
            assert value is None or 0.0 <= value <= 1.0
    for group in result.group_summaries:
        for value in (group.mean, group.sd, group.median, group.q1, group.q3, group.iqr):
            assert value is None or math.isfinite(value)
