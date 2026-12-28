from __future__ import annotations

import json
from itertools import zip_longest

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from app.stats.repeated_measures_two_way_anova import (
    RepeatedMeasuresTwoWayAnovaColumn,
    RepeatedMeasuresTwoWayAnovaInput,
    RepeatedMeasuresTwoWayAnovaInputError,
    RepeatedMeasuresTwoWayAnovaParams,
    RepeatedMeasuresTwoWayAnovaResult,
    compute_repeated_measures_two_way_anova,
)

Cell = float | None | str

SOURCES = [
    "Factor A (between subjects)",
    "Error (Subjects within A)",
    "Factor B (within subjects)",
    "A x B interaction",
    "Error (B x Subjects within A)",
    "Total",
]


def _cell(value: Cell) -> str | None:
    return value if value is None or isinstance(value, str) else str(value)


def run_rm2(
    specs: list[tuple[str | None, str, list[Cell]]],
    *,
    kind: str = "grouped",
    **params: object,
) -> RepeatedMeasuresTwoWayAnovaResult:
    resolved = RepeatedMeasuresTwoWayAnovaParams(**params)  # type: ignore[arg-type]
    columns = [
        RepeatedMeasuresTwoWayAnovaColumn(title=title, group=group) for group, title, _ in specs
    ]
    rows = [
        [_cell(value) for value in row]
        for row in zip_longest(*[values for _, _, values in specs], fillvalue=None)
    ]
    return compute_repeated_measures_two_way_anova(
        RepeatedMeasuresTwoWayAnovaInput(
            table_id=1,
            table_name="Test",
            kind=kind,
            columns=columns,
            rows=rows,
        ),
        resolved,
    )


def balanced_specs() -> list[tuple[str, str, list[float]]]:
    g1 = [
        [10.0, 12.0, 15.0],
        [11.0, 13.0, 16.0],
        [9.0, 12.0, 14.0],
        [10.0, 11.0, 15.0],
        [12.0, 14.0, 17.0],
    ]
    g2 = [
        [8.0, 10.0, 12.0],
        [9.0, 11.0, 13.0],
        [7.0, 9.0, 12.0],
        [8.0, 10.0, 11.0],
        [10.0, 12.0, 14.0],
    ]
    specs: list[tuple[str, str, list[float]]] = []
    for group, matrix in (("G1", g1), ("G2", g2)):
        for b_index, title in enumerate(("B1", "B2", "B3")):
            specs.append((group, title, [row[b_index] for row in matrix]))
    return specs


def _close(left: float | None, right: float | None, *, rel: float = 1e-9) -> None:
    if left is None or right is None:
        assert left is right
        return
    assert left == pytest.approx(right, rel=rel, abs=1e-12)


def test_defaults_known_values_checks_and_json() -> None:
    result = run_rm2(balanced_specs())
    assert result.params == RepeatedMeasuresTwoWayAnovaParams()
    assert result.factor_a_levels == ["G1", "G2"]
    assert result.factor_b_levels == ["B1", "B2", "B3"]
    assert [(g.factor_a_index, g.title, g.column_indices) for g in result.groups] == [
        (0, "G1", [0, 1, 2]),
        (1, "G2", [3, 4, 5]),
    ]
    assert result.rows.total_rows == 5
    assert result.rows.subjects_used == 10
    assert result.rows.excluded_rows == 0
    assert [group.subjects_used for group in result.rows.groups] == [5, 5]
    assert len(result.cell_summaries) == 6
    assert [effect.source for effect in result.effects] == SOURCES
    effects = {effect.source: effect for effect in result.effects}
    assert effects["Factor A (between subjects)"].df == 1
    assert effects["Error (Subjects within A)"].df == 8
    assert effects["Factor B (within subjects)"].df == 2
    assert effects["A x B interaction"].df == 2
    assert effects["Error (B x Subjects within A)"].df == 16
    assert effects["Total"].df == 29
    for source in (
        "Factor A (between subjects)",
        "Factor B (within subjects)",
        "A x B interaction",
    ):
        effect = effects[source]
        assert effect.statistic is not None and effect.statistic > 0
        assert effect.p_value is not None and 0.0 <= effect.p_value <= 1.0
        assert effect.partial_eta_squared is not None
        assert 0.0 <= effect.partial_eta_squared <= 1.0
        assert effect.note is None
    assert [check.name for check in result.checks] == [
        "Numeric data",
        "Complete subjects",
        "Complete design",
        "Between-subjects error variance",
        "Within-subject error variance",
        "Approximately normal residuals",
        "Sphericity",
        "Independent subjects",
    ]
    assert [check.status for check in result.checks] == [
        "passed",
        "passed",
        "passed",
        "passed",
        "passed",
        result.checks[5].status,
        result.checks[6].status,
        "not_applicable",
    ]
    sphericity = result.sphericity
    assert sphericity.available is True
    assert sphericity.mauchly_available is True
    assert 0.0 < (sphericity.mauchly_w or 0.0) <= 1.0
    gg = sphericity.greenhouse_geisser
    hf = sphericity.huynh_feldt
    assert gg.epsilon is not None and hf.epsilon is not None
    assert 1 / 2 <= gg.epsilon <= hf.epsilon <= 1.0
    assert gg.df2 == pytest.approx(gg.epsilon * 16)
    assert hf.df2 == pytest.approx(hf.epsilon * 16)
    assert gg.factor_b_df1 == pytest.approx(gg.epsilon * 2)
    assert gg.interaction_df1 == pytest.approx(gg.epsilon * 2)
    assert "Repeated-measures two-way ANOVA" in result.summary
    assert "partial eta squared" in result.summary
    assert "Factor A" in result.summary and "Factor B" in result.summary
    json.dumps(result.model_dump(), allow_nan=False)


def test_design_input_errors() -> None:
    specs = balanced_specs()
    with pytest.raises(RepeatedMeasuresTwoWayAnovaInputError, match="Grouped tables only"):
        run_rm2(specs, kind="column")
    with pytest.raises(RepeatedMeasuresTwoWayAnovaInputError, match="At least two Factor A"):
        run_rm2([("G1", "B1", [1.0, 2.0]), ("G1", "B2", [3.0, 4.0])])
    with pytest.raises(RepeatedMeasuresTwoWayAnovaInputError, match="At least two Factor B"):
        run_rm2([("G1", "Value", [1.0, 2.0]), ("G2", "Value", [3.0, 4.0])])
    with pytest.raises(RepeatedMeasuresTwoWayAnovaInputError, match="same Factor B levels"):
        run_rm2(
            [
                ("G1", "B1", [1.0, 2.0]),
                ("G1", "B2", [3.0, 4.0]),
                ("G2", "B1", [2.0, 3.0]),
                ("G2", "B3", [4.0, 5.0]),
            ]
        )
    with pytest.raises(RepeatedMeasuresTwoWayAnovaInputError, match="exactly one column"):
        run_rm2(
            [
                ("G1", "B1", [1.0, 2.0]),
                ("G1", "B1", [3.0, 4.0]),
                ("G1", "B2", [3.0, 4.0]),
                ("G2", "B1", [2.0, 3.0]),
                ("G2", "B2", [4.0, 5.0]),
            ]
        )
    with pytest.raises(RepeatedMeasuresTwoWayAnovaInputError, match="no complete subjects"):
        run_rm2(
            [
                ("G1", "B1", [None, None]),
                ("G1", "B2", [None, None]),
                ("G2", "B1", [2.0, 3.0]),
                ("G2", "B2", [4.0, 5.0]),
            ]
        )


def test_scale_translation_and_row_order_invariance() -> None:
    base = run_rm2(balanced_specs())
    scaled_specs = [
        (group, title, [value * 8.0 for value in values])
        for group, title, values in balanced_specs()
    ]
    shifted_specs = [
        (group, title, [value + 42.0 for value in values])
        for group, title, values in balanced_specs()
    ]
    reversed_specs = [
        (group, title, list(reversed(values))) for group, title, values in balanced_specs()
    ]
    scaled = run_rm2(scaled_specs)
    shifted = run_rm2(shifted_specs)
    reordered = run_rm2(reversed_specs)
    for other in (scaled, shifted, reordered):
        for source in (
            "Factor A (between subjects)",
            "Factor B (within subjects)",
            "A x B interaction",
        ):
            base_effect = next(e for e in base.effects if e.source == source)
            other_effect = next(e for e in other.effects if e.source == source)
            _close(base_effect.statistic, other_effect.statistic)
            _close(base_effect.p_value, other_effect.p_value)
            _close(base_effect.partial_eta_squared, other_effect.partial_eta_squared)
        _close(base.sphericity.mauchly_w, other.sphericity.mauchly_w)
        _close(
            base.sphericity.greenhouse_geisser.epsilon,
            other.sphericity.greenhouse_geisser.epsilon,
        )
        _close(
            base.sphericity.huynh_feldt.epsilon,
            other.sphericity.huynh_feldt.epsilon,
        )
    base_ss = base.effects[0].ss or 0.0
    scaled_ss = scaled.effects[0].ss or 0.0
    assert scaled_ss == pytest.approx(base_ss * 64.0, rel=1e-9)
    assert scaled.factor_a_means[0] == pytest.approx((base.factor_a_means[0] or 0.0) * 8.0)
    assert shifted.factor_a_means[0] == pytest.approx((base.factor_a_means[0] or 0.0) + 42.0)


def test_two_factor_b_levels_sphericity_is_automatic() -> None:
    specs = [
        ("G1", "B1", [1.0, 2.0, 3.0, 4.0, 5.0]),
        ("G1", "B2", [2.0, 4.0, 5.0, 7.0, 8.0]),
        ("G2", "B1", [2.0, 3.0, 4.0, 5.0, 6.0]),
        ("G2", "B2", [4.0, 5.0, 6.0, 8.0, 9.0]),
    ]
    result = run_rm2(specs)
    sphericity = result.sphericity
    assert sphericity.available is True
    assert sphericity.mauchly_available is False
    assert sphericity.mauchly_w is None
    assert sphericity.greenhouse_geisser.epsilon == pytest.approx(1.0)
    assert sphericity.huynh_feldt.epsilon == pytest.approx(1.0)
    effects = {effect.source: effect for effect in result.effects}
    factor_b = effects["Factor B (within subjects)"]
    interaction = effects["A x B interaction"]
    assert sphericity.greenhouse_geisser.factor_b_p_value == pytest.approx(factor_b.p_value or 0.0)
    assert sphericity.huynh_feldt.interaction_p_value == pytest.approx(interaction.p_value or 0.0)
    check = next(check for check in result.checks if check.name == "Sphericity")
    assert check.status == "passed"
    assert "two within-subjects conditions" in check.detail
    json.dumps(result.model_dump(), allow_nan=False)


def test_sphericity_violation_detected_and_corrections_applied() -> None:
    v = [
        [1.0, 3.0, 2.0, 5.0, 4.0, 2.0, 6.0, 3.0, 5.0, 1.0, 4.0, 2.0],
        [3.0, 5.0, 1.0, 8.0, 2.0, 6.0, 9.0, 2.0, 7.0, 4.0, 2.0, 5.0],
        [2.0, 6.0, 3.0, 4.0, 7.0, 3.0, 5.0, 8.0, 4.0, 2.0, 6.0, 3.0],
        [5.0, 4.0, 6.0, 2.0, 3.0, 8.0, 4.0, 5.0, 9.0, 3.0, 7.0, 4.0],
    ]
    specs = []
    for group in ("G1", "G2"):
        for index, values in enumerate(v):
            specs.append((group, f"B{index + 1}", list(values)))
    result = run_rm2(specs)
    sphericity = result.sphericity
    assert sphericity.available is True
    assert sphericity.mauchly_available is True
    assert sphericity.mauchly_w is not None and 0 < sphericity.mauchly_w < 1
    assert sphericity.mauchly_p_value is not None and sphericity.mauchly_p_value < 0.05
    gg = sphericity.greenhouse_geisser
    hf = sphericity.huynh_feldt
    assert gg.epsilon is not None and hf.epsilon is not None
    assert 1 / 3 <= gg.epsilon <= hf.epsilon <= 1.0
    effects = {effect.source: effect for effect in result.effects}
    factor_b = effects["Factor B (within subjects)"]
    interaction = effects["A x B interaction"]
    assert factor_b.p_value is not None and gg.factor_b_p_value is not None
    assert gg.factor_b_p_value > factor_b.p_value
    assert interaction.p_value is not None and gg.interaction_p_value is not None
    assert gg.interaction_p_value >= interaction.p_value
    assert gg.factor_b_p_value >= hf.factor_b_p_value
    check = next(check for check in result.checks if check.name == "Sphericity")
    assert check.status == "warning"
    assert "Mauchly" in check.detail
    assert "Greenhouse-Geisser" in check.detail
    assert "Mauchly's test rejected sphericity" in result.summary
    json.dumps(result.model_dump(), allow_nan=False)


def test_zero_within_error_and_zero_between_error_are_unavailable() -> None:
    s = [1.0, 2.0, 4.0, 7.0]
    s2 = [2.0, 5.0, 3.0, 6.0]
    within_zero_specs = [
        ("G1", "B1", s),
        ("G1", "B2", [value + 2.0 for value in s]),
        ("G1", "B3", [value + 5.0 for value in s]),
        ("G2", "B1", [value + 1.0 for value in s2]),
        ("G2", "B2", [value + 3.0 for value in s2]),
        ("G2", "B3", [value + 7.0 for value in s2]),
    ]
    result = run_rm2(within_zero_specs)
    effects = {effect.source: effect for effect in result.effects}
    assert effects["Factor A (between subjects)"].statistic is not None
    for source in ("Factor B (within subjects)", "A x B interaction"):
        assert effects[source].statistic is None
        assert effects[source].p_value is None
        assert effects[source].note and "error variance is zero" in effects[source].note
    assert result.sphericity.available is False
    assert result.sphericity.note and "singular" in result.sphericity.note
    sphericity_check = next(c for c in result.checks if c.name == "Sphericity")
    assert sphericity_check.status in {"warning", "not_applicable"}
    json.dumps(result.model_dump(), allow_nan=False)

    between_zero_specs = [
        ("G1", "B1", [1.0, 4.0, 7.0]),
        ("G1", "B2", [4.0, 7.0, 1.0]),
        ("G1", "B3", [7.0, 1.0, 4.0]),
        ("G2", "B1", [2.0, 5.0, 8.0]),
        ("G2", "B2", [5.0, 8.0, 2.0]),
        ("G2", "B3", [8.0, 2.0, 5.0]),
    ]
    result = run_rm2(between_zero_specs)
    effects = {effect.source: effect for effect in result.effects}
    assert effects["Factor A (between subjects)"].statistic is None
    assert effects["Factor A (between subjects)"].note
    assert "Between-subjects error variance is zero" in effects["Factor A (between subjects)"].note
    assert effects["Factor B (within subjects)"].statistic == pytest.approx(0.0)
    assert effects["A x B interaction"].statistic == pytest.approx(0.0)
    assert result.sphericity.available is True
    assert result.sphericity.mauchly_available is True
    assert result.sphericity.mauchly_w == pytest.approx(1.0)
    json.dumps(result.model_dump(), allow_nan=False)


def test_single_subject_per_group_is_unavailable_with_notes() -> None:
    specs = [
        ("G1", "B1", [3.0]),
        ("G1", "B2", [7.0]),
        ("G2", "B1", [5.0]),
        ("G2", "B2", [9.0]),
    ]
    result = run_rm2(specs)
    effects = {effect.source: effect for effect in result.effects}
    assert result.rows.subjects_used == 2
    assert effects["Factor A (between subjects)"].statistic is None
    assert "More complete subjects" in (effects["Factor A (between subjects)"].note or "")
    assert effects["Factor B (within subjects)"].statistic is None
    assert "More complete subjects" in (effects["Factor B (within subjects)"].note or "")
    assert result.sphericity.available is True
    assert result.sphericity.mauchly_available is False
    complete_check = next(c for c in result.checks if c.name == "Complete subjects")
    assert complete_check.status == "warning"
    json.dumps(result.model_dump(), allow_nan=False)


def test_mixed_cells_counts_and_notes() -> None:
    specs = [
        ("G1", "B1", [1.0, 2.0, 3.0, 4.0, 5.0]),
        ("G1", "B2", [2.0, None, "bad", 4.0, 6.0]),
        ("G1", "B3", [3.0, 4.0, 5.0, 6.0, 7.0]),
        ("G2", "B1", [2.0, 3.0, 4.0, 5.0, 6.0]),
        ("G2", "B2", [4.0, 5.0, 6.0, 7.0, 8.0]),
        ("G2", "B3", [5.0, 6.0, 7.0, 8.0, 9.0]),
    ]
    result = run_rm2(specs)
    assert result.rows.subjects_used == 8
    assert result.rows.excluded_rows == 2
    assert result.rows.excluded_missing_cells == 1
    assert result.rows.excluded_non_numeric_cells == 1
    assert result.rows.groups[0].excluded_rows == 2
    assert result.rows.groups[0].subjects_used == 3
    assert result.rows.groups[1].excluded_rows == 0
    cell = next(
        c for c in result.cell_summaries if c.factor_a_level == "G1" and c.factor_b_level == "B2"
    )
    assert cell.n == 3
    assert cell.missing == 1
    assert cell.non_numeric == 1
    assert cell.notes
    assert result.checks[0].status == "warning"
    assert result.checks[1].status == "warning"
    assert "excluded" in result.summary
    json.dumps(result.model_dump(), allow_nan=False)


def test_alpha_is_echoed_and_changes_decision_text() -> None:
    base = run_rm2(balanced_specs())
    strict = run_rm2(balanced_specs(), alpha=1e-9)
    assert strict.params.alpha == 1e-9
    for source in ("Factor A (between subjects)", "Factor B (within subjects)"):
        base_effect = next(e for e in base.effects if e.source == source)
        strict_effect = next(e for e in strict.effects if e.source == source)
        _close(base_effect.statistic, strict_effect.statistic)
    assert "alpha = 0.05" in base.summary
    assert "alpha = 1e-09" in strict.summary
    json.dumps(strict.model_dump(), allow_nan=False)


def test_extreme_values_stay_finite_and_json_safe() -> None:
    base = run_rm2(balanced_specs())
    huge_specs = [
        (group, title, [value * 1e300 for value in values])
        for group, title, values in balanced_specs()
    ]
    huge = run_rm2(huge_specs)
    for source in (
        "Factor A (between subjects)",
        "Factor B (within subjects)",
        "A x B interaction",
    ):
        base_effect = next(e for e in base.effects if e.source == source)
        huge_effect = next(e for e in huge.effects if e.source == source)
        _close(base_effect.statistic, huge_effect.statistic)
        _close(base_effect.p_value, huge_effect.p_value)
        _close(base_effect.partial_eta_squared, huge_effect.partial_eta_squared)
    _close(base.sphericity.mauchly_w, huge.sphericity.mauchly_w)
    json.dumps(huge.model_dump(), allow_nan=False)



def test_near_collinear_sphericity_stays_computable() -> None:
    nc1 = [3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 11.0, 12.0, 13.0, 14.0]
    nc2 = [2.0, 5.0, 4.0, 7.0, 6.0, 9.0, 8.0, 11.0, 10.0, 13.0, 12.0, 15.0]
    nc3 = [7.0, 9.0, 8.0, 12.0, 11.0, 14.0, 13.0, 17.0, 16.0, 19.0, 18.0, 22.0]
    perturbation = [1e-3, -1e-3, 2e-3, -2e-3, 3e-3, -3e-3, 4e-3, -4e-3, 5e-3, -5e-3, 6e-3, -6e-3]
    nc4 = [
        first + second - third + offset
        for first, second, third, offset in zip(nc1, nc2, nc3, perturbation, strict=True)
    ]
    g1_cols = [nc1, nc2, nc3, nc4]
    g2_cols = [[value + 10.0 for value in column] for column in g1_cols]
    specs: list[tuple[str, str, list[float]]] = []
    for group, columns in (("G1", g1_cols), ("G2", g2_cols)):
        for b_index, title in enumerate(("B1", "B2", "B3", "B4")):
            specs.append((group, title, list(columns[b_index])))
    result = run_rm2(specs)
    sphericity = result.sphericity
    assert sphericity.available is True
    assert sphericity.mauchly_available is True
    assert sphericity.mauchly_w is not None and 0.0 < sphericity.mauchly_w < 1.0
    assert sphericity.mauchly_p_value is not None and 0.0 <= sphericity.mauchly_p_value <= 1.0
    gg = sphericity.greenhouse_geisser.epsilon
    hf = sphericity.huynh_feldt.epsilon
    assert gg is not None and hf is not None
    assert 1.0 / 3.0 <= gg <= hf <= 1.0
    assert sphericity.greenhouse_geisser.factor_b_p_value is not None
    assert sphericity.huynh_feldt.factor_b_p_value is not None
    json.dumps(result.model_dump(), allow_nan=False)


@given(
    st.lists(
        st.floats(min_value=-1e4, max_value=1e4, allow_nan=False, allow_infinity=False),
        min_size=18,
        max_size=18,
    )
)
@settings(max_examples=15, deadline=None)
def test_random_data_pvalues_and_effect_sizes_are_bounded(values: list[float]) -> None:
    # Two groups x three Factor B levels with three subjects per group.
    specs: list[tuple[str, str, list[float]]] = []
    for group_index, group in enumerate(("G1", "G2")):
        offset = group_index * 9
        for b_index in range(3):
            column = [values[offset + subject * 3 + b_index] for subject in range(3)]
            specs.append((group, f"B{b_index + 1}", column))
    result = run_rm2(specs)
    for effect in result.effects:
        if effect.p_value is not None:
            assert 0.0 <= effect.p_value <= 1.0
        if effect.partial_eta_squared is not None:
            assert 0.0 <= effect.partial_eta_squared <= 1.0
    json.dumps(result.model_dump(), allow_nan=False)
