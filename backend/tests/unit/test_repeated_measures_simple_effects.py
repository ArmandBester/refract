from __future__ import annotations

import json
from itertools import zip_longest

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from app.stats.p_adjust import adjust_p_values
from app.stats.repeated_measures_simple_effects import (
    RepeatedMeasuresSimpleEffectsColumn,
    RepeatedMeasuresSimpleEffectsInput,
    RepeatedMeasuresSimpleEffectsInputError,
    RepeatedMeasuresSimpleEffectsParams,
    RepeatedMeasuresSimpleEffectsResult,
    compute_repeated_measures_simple_effects,
)

Cell = float | None | str


def _cell(value: Cell) -> str | None:
    return value if value is None or isinstance(value, str) else str(value)


def run_rms(
    specs: list[tuple[str | None, str, list[Cell]]],
    *,
    kind: str = "grouped",
    **params: object,
) -> RepeatedMeasuresSimpleEffectsResult:
    resolved = RepeatedMeasuresSimpleEffectsParams(**params)  # type: ignore[arg-type]
    columns = [
        RepeatedMeasuresSimpleEffectsColumn(title=title, group=group) for group, title, _ in specs
    ]
    rows = [
        [_cell(value) for value in row]
        for row in zip_longest(*[values for _, _, values in specs], fillvalue=None)
    ]
    return compute_repeated_measures_simple_effects(
        RepeatedMeasuresSimpleEffectsInput(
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
        [10.0, 11.0, 16.0],
        [12.0, 14.0, 17.0],
    ]
    g2 = [
        [8.0, 10.0, 12.0],
        [9.0, 12.0, 13.0],
        [7.0, 9.0, 12.0],
        [8.0, 10.0, 11.0],
        [10.0, 12.0, 14.0],
    ]
    specs: list[tuple[str, str, list[float]]] = []
    for group, matrix in (("G1", g1), ("G2", g2)):
        for b_index, title in enumerate(("B1", "B2", "B3")):
            specs.append((group, title, [row[b_index] for row in matrix]))
    return specs


def _close(left: float | None, right: float | None, *, rel: float = 1e-8) -> None:
    if left is None or right is None:
        assert left is right
        return
    assert left == pytest.approx(right, rel=rel, abs=1e-10)


def test_defaults_known_values_adjustment_families_and_json() -> None:
    result = run_rms(balanced_specs())
    assert result.params == RepeatedMeasuresSimpleEffectsParams()
    assert result.params.adjustment == "holm"
    assert result.params.alpha == 0.05
    assert result.params.confidence_level == 0.95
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

    assert [effect.factor_a_level for effect in result.simple_effects_b] == ["G1", "G2"]
    assert [effect.n for effect in result.simple_effects_b] == [5, 5]
    assert [effect.factor_b_level for effect in result.simple_effects_a] == ["B1", "B2", "B3"]
    assert [effect.n_total for effect in result.simple_effects_a] == [10, 10, 10]
    for effect in result.simple_effects_b:
        assert effect.available is True
        assert effect.df1 == 2
        assert effect.statistic is not None and effect.statistic >= 0
        assert effect.p_value is not None and 0.0 <= effect.p_value <= 1.0
        assert effect.partial_eta_squared is not None
        assert 0.0 <= effect.partial_eta_squared <= 1.0
        assert effect.note is None
    for effect in result.simple_effects_a:
        assert effect.available is True
        assert effect.df1 == 1
        assert effect.statistic is not None and effect.statistic >= 0
        assert effect.p_value is not None and 0.0 <= effect.p_value <= 1.0
        assert effect.partial_eta_squared is not None
        assert 0.0 <= effect.partial_eta_squared <= 1.0
        assert effect.note is None
    assert result.simple_effects_b[0].df2 == 8
    assert result.simple_effects_a[0].df2 == 8

    assert len(result.within_comparisons) == 6
    assert len(result.between_comparisons) == 3
    for group in result.factor_a_levels:
        family = [item for item in result.within_comparisons if item.factor_a_level == group]
        raw = [item.p_value for item in family if item.p_value is not None]
        expected = adjust_p_values(raw, "holm")
        assert [item.p_adjusted for item in family] == pytest.approx(expected)
        for item in family:
            assert item.available is True
            assert item.rejected is (item.p_adjusted is not None and item.p_adjusted <= 0.05)
            assert item.mean_difference is not None
            assert item.statistic is not None
            assert item.df == 4.0
            assert item.effect_size is not None
            assert item.effect_size_ci_lower is not None
            assert item.effect_size_ci_upper is not None
            assert item.effect_size_ci_lower < item.effect_size < item.effect_size_ci_upper
    for level in result.factor_b_levels:
        family = [item for item in result.between_comparisons if item.factor_b_level == level]
        raw = [item.p_value for item in family if item.p_value is not None]
        expected = adjust_p_values(raw, "holm")
        assert [item.p_adjusted for item in family] == pytest.approx(expected)
        for item in family:
            assert item.available is True
            assert item.n_a == 5 and item.n_b == 5
            assert item.df == 8.0
            assert item.rejected is (item.p_adjusted is not None and item.p_adjusted <= 0.05)
            assert item.effect_size is not None
            assert item.effect_size_ci_lower is not None
            assert item.effect_size_ci_upper is not None

    assert [check.name for check in result.checks] == [
        "Numeric data",
        "Complete subjects",
        "Complete design",
        "Simple effects computable",
        "Multiple-comparison control",
        "Sphericity",
        "Equal variances",
        "Independent subjects and paired design",
    ]
    statuses = {check.name: check.status for check in result.checks}
    assert statuses["Numeric data"] == "passed"
    assert statuses["Complete subjects"] == "passed"
    assert statuses["Complete design"] == "passed"
    assert statuses["Simple effects computable"] == "passed"
    assert statuses["Multiple-comparison control"] == "not_applicable"
    assert statuses["Sphericity"] == "not_applicable"
    adjustment_check = next(c for c in result.checks if c.name == "Multiple-comparison control")
    assert "Adjusted p-values use Holm" in adjustment_check.detail
    assert "Factor A group" in adjustment_check.detail
    assert "Factor B level" in adjustment_check.detail
    assert "confidence intervals are unadjusted" in adjustment_check.detail
    assert "simple-effects" in result.summary
    assert "alpha = 0.05" in result.summary
    assert "Factor B simple effect within 'G1'" in result.summary
    assert "Factor A simple effect at Factor B level 'B1'" in result.summary
    json.dumps(result.model_dump(), allow_nan=False)


def test_design_input_errors() -> None:
    specs = balanced_specs()
    with pytest.raises(RepeatedMeasuresSimpleEffectsInputError, match="Grouped tables only"):
        run_rms(specs, kind="column")
    with pytest.raises(RepeatedMeasuresSimpleEffectsInputError, match="At least two Factor A"):
        run_rms([("G1", "B1", [1.0, 2.0]), ("G1", "B2", [3.0, 4.0])])
    with pytest.raises(RepeatedMeasuresSimpleEffectsInputError, match="At least two Factor B"):
        run_rms([("G1", "Value", [1.0, 2.0]), ("G2", "Value", [3.0, 4.0])])
    with pytest.raises(RepeatedMeasuresSimpleEffectsInputError, match="same Factor B levels"):
        run_rms(
            [
                ("G1", "B1", [1.0, 2.0]),
                ("G1", "B2", [3.0, 4.0]),
                ("G2", "B1", [2.0, 3.0]),
                ("G2", "B3", [4.0, 5.0]),
            ]
        )
    with pytest.raises(RepeatedMeasuresSimpleEffectsInputError, match="exactly one column"):
        run_rms(
            [
                ("G1", "B1", [1.0, 2.0]),
                ("G1", "B1", [3.0, 4.0]),
                ("G1", "B2", [3.0, 4.0]),
                ("G2", "B1", [2.0, 3.0]),
                ("G2", "B2", [4.0, 5.0]),
            ]
        )
    with pytest.raises(RepeatedMeasuresSimpleEffectsInputError, match="no complete subjects"):
        run_rms(
            [
                ("G1", "B1", [None, None]),
                ("G1", "B2", [None, None]),
                ("G2", "B1", [2.0, 3.0]),
                ("G2", "B2", [4.0, 5.0]),
            ]
        )
    with pytest.raises(ValueError):
        RepeatedMeasuresSimpleEffectsParams(alpha=0.0)
    with pytest.raises(ValueError):
        RepeatedMeasuresSimpleEffectsParams(confidence_level=1.0)
    with pytest.raises(ValueError):
        RepeatedMeasuresSimpleEffectsParams(adjustment="tukey")  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        RepeatedMeasuresSimpleEffectsParams(error_term="mixed")  # type: ignore[arg-type]


def test_scale_translation_and_row_order_invariance() -> None:
    base = run_rms(balanced_specs())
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
    scaled = run_rms(scaled_specs)
    shifted = run_rms(shifted_specs)
    reordered = run_rms(reversed_specs)
    for other in (scaled, shifted, reordered):
        for left, right in zip(base.simple_effects_b, other.simple_effects_b, strict=True):
            _close(left.statistic, right.statistic)
            _close(left.p_value, right.p_value)
            _close(left.partial_eta_squared, right.partial_eta_squared)
        for left, right in zip(base.simple_effects_a, other.simple_effects_a, strict=True):
            _close(left.statistic, right.statistic)
            _close(left.p_value, right.p_value)
            _close(left.partial_eta_squared, right.partial_eta_squared)
        for left, right in zip(base.within_comparisons, other.within_comparisons, strict=True):
            _close(left.statistic, right.statistic)
            _close(left.p_value, right.p_value)
            _close(left.p_adjusted, right.p_adjusted)
            _close(left.effect_size, right.effect_size)
            _close(left.effect_size_ci_lower, right.effect_size_ci_lower)
            _close(left.effect_size_ci_upper, right.effect_size_ci_upper)
            assert left.rejected is right.rejected
        for left, right in zip(base.between_comparisons, other.between_comparisons, strict=True):
            _close(left.statistic, right.statistic)
            _close(left.p_value, right.p_value)
            _close(left.p_adjusted, right.p_adjusted)
            _close(left.effect_size, right.effect_size)
            _close(left.effect_size_ci_lower, right.effect_size_ci_lower)
            _close(left.effect_size_ci_upper, right.effect_size_ci_upper)
            assert left.rejected is right.rejected

    assert (scaled.simple_effects_b[0].ss_between or 0.0) == pytest.approx(
        (base.simple_effects_b[0].ss_between or 0.0) * 64.0
    )
    for left, right in zip(base.within_comparisons, scaled.within_comparisons, strict=True):
        _close(
            (left.mean_difference or 0.0) * 8.0,
            right.mean_difference,
        )
        _close((left.ci_lower or 0.0) * 8.0, right.ci_lower)
        _close((left.ci_upper or 0.0) * 8.0, right.ci_upper)
    for left, right in zip(base.between_comparisons, scaled.between_comparisons, strict=True):
        _close((left.mean_difference or 0.0) * 8.0, right.mean_difference)
        _close((left.ci_lower or 0.0) * 8.0, right.ci_lower)
        _close((left.ci_upper or 0.0) * 8.0, right.ci_upper)

    for left, right in zip(base.within_comparisons, shifted.within_comparisons, strict=True):
        _close(left.mean_difference, right.mean_difference)
        _close(left.ci_lower, right.ci_lower)
        _close(left.ci_upper, right.ci_upper)
    for left, right in zip(base.between_comparisons, shifted.between_comparisons, strict=True):
        _close(left.mean_difference, right.mean_difference)
        _close(left.ci_lower, right.ci_lower)
        _close(left.ci_upper, right.ci_upper)


def test_adjustment_methods_and_unavailable_excluded_from_family() -> None:
    results = {
        method: run_rms(balanced_specs(), adjustment=method)
        for method in (
            "holm",
            "bonferroni",
            "benjamini_hochberg",
            "benjamini_krieger_yekutieli",
            "none",
        )
    }
    base = results["holm"]
    for method, other in results.items():
        assert other.params.adjustment == method
        for left, right in zip(base.within_comparisons, other.within_comparisons, strict=True):
            _close(left.p_value, right.p_value)
        for left, right in zip(base.between_comparisons, other.between_comparisons, strict=True):
            _close(left.p_value, right.p_value)
    none = results["none"]
    for item in (*none.within_comparisons, *none.between_comparisons):
        assert item.p_adjusted == pytest.approx(item.p_value or 0.0)
        assert item.rejected is (item.p_adjusted <= none.params.alpha)
    none_check = next(c for c in none.checks if c.name == "Multiple-comparison control")
    assert "No multiple-comparison adjustment was applied" in none_check.detail
    assert "had no p-value" not in none_check.detail
    assert "No multiple-comparison adjustment was applied." in none.summary
    assert "P-values were adjusted with Holm within each simple-effect family." in base.summary
    for base_item, holm_item, bonf_item, bh_item, bky_item in zip(
        base.within_comparisons,
        results["holm"].within_comparisons,
        results["bonferroni"].within_comparisons,
        results["benjamini_hochberg"].within_comparisons,
        results["benjamini_krieger_yekutieli"].within_comparisons,
        strict=True,
    ):
        holm_p = holm_item.p_adjusted or 0.0
        bonf_p = bonf_item.p_adjusted or 0.0
        bh_p = bh_item.p_adjusted or 0.0
        bky_p = bky_item.p_adjusted or 0.0
        assert bonf_p >= holm_p - 1e-12
        assert holm_p >= bh_p - 1e-12
        assert all(0.0 <= value <= 1.0 for value in (holm_p, bonf_p, bh_p, bky_p))
        assert base_item.p_adjusted is not None

    for method in (
        "holm",
        "bonferroni",
        "benjamini_hochberg",
        "benjamini_krieger_yekutieli",
    ):
        result = results[method]
        for group in result.factor_a_levels:
            family = [item for item in result.within_comparisons if item.factor_a_level == group]
            raw = [item.p_value for item in family if item.p_value is not None]
            assert [item.p_adjusted for item in family] == pytest.approx(
                adjust_p_values(raw, method)  # type: ignore[arg-type]
            )
        for level in result.factor_b_levels:
            family = [item for item in result.between_comparisons if item.factor_b_level == level]
            raw = [item.p_value for item in family if item.p_value is not None]
            assert [item.p_adjusted for item in family] == pytest.approx(
                adjust_p_values(raw, method)  # type: ignore[arg-type]
            )

    s = [1.0, 2.0, 4.0, 7.0, 3.0]
    s2 = [2.0, 5.0, 3.0, 6.0, 4.0]
    within_unavailable_specs = [
        ("G1", "B1", s),
        ("G1", "B2", [value + 2.0 for value in s]),
        (
            "G1",
            "B3",
            [value + offset for value, offset in zip(s, [0.0, 3.0, 7.0, 2.0, 9.0], strict=True)],
        ),
        ("G2", "B1", [value + 1.0 for value in s2]),
        ("G2", "B2", [value + 3.0 for value in s2]),
        ("G2", "B3", [value + 7.0 for value in s2]),
    ]
    partial = run_rms(within_unavailable_specs)
    g1_family = [item for item in partial.within_comparisons if item.factor_a_level == "G1"]
    assert [item.available for item in g1_family] == [False, True, True]
    assert g1_family[0].p_value is None
    assert g1_family[0].p_adjusted is None
    assert g1_family[0].rejected is None
    assert g1_family[0].note and "identical" in g1_family[0].note
    available_raw = [
        item.p_value for item in g1_family if item.available and item.p_value is not None
    ]
    assert [item.p_adjusted for item in g1_family if item.available] == pytest.approx(
        adjust_p_values(available_raw, "holm")
    )
    partial_check = next(c for c in partial.checks if c.name == "Multiple-comparison control")
    unavailable_total = sum(
        1
        for item in (*partial.within_comparisons, *partial.between_comparisons)
        if not item.available
    )
    assert unavailable_total > 0
    assert (
        f"{unavailable_total} unavailable comparison(s) were excluded from adjustment"
        in partial_check.detail
    )

    between_unavailable_specs = [
        ("G1", "B1", [1.0, 2.0, 4.0]),
        ("G1", "B2", [3.0, 5.0, 6.0]),
        ("G2", "B1", [2.0, 4.0, 5.0]),
        ("G2", "B2", [5.0, 7.0, 9.0]),
        ("G3", "B1", [9.0]),
        ("G3", "B2", [11.0]),
    ]
    between_partial = run_rms(between_unavailable_specs)
    assert len(between_partial.between_comparisons) == 6
    for item in between_partial.between_comparisons:
        if "G3" in (item.factor_a_a_level, item.factor_a_b_level):
            assert item.available is False
            assert item.p_adjusted is None
            assert item.rejected is None
            assert item.note and "at least 2 complete subjects" in item.note
        else:
            assert item.available is True
            assert item.p_adjusted == pytest.approx(item.p_value or 0.0)
    between_g1g2 = [
        item
        for item in between_partial.between_comparisons
        if {item.factor_a_a_level, item.factor_a_b_level} == {"G1", "G2"}
    ]
    assert len(between_g1g2) == 2
    complete_check = next(c for c in between_partial.checks if c.name == "Complete subjects")
    assert complete_check.status == "warning"
    assert "G3" in complete_check.detail
    json.dumps(between_partial.model_dump(), allow_nan=False)


def test_unavailable_within_and_between_simple_effects() -> None:
    s = [1.0, 2.0, 4.0, 7.0]
    s2 = [2.0, 5.0, 3.0, 6.0]
    within_zero_specs = [
        ("G1", "B1", s),
        ("G1", "B2", [value + 2.0 for value in s]),
        ("G1", "B3", [value + 5.0 for value in s]),
        ("G2", "B1", [value + 1.0 for value in s2]),
        (
            "G2",
            "B2",
            [value + offset for value, offset in zip(s2, [1.0, 3.0, 2.0, 4.0], strict=True)],
        ),
        (
            "G2",
            "B3",
            [value + offset for value, offset in zip(s2, [6.0, 8.0, 9.0, 7.0], strict=True)],
        ),
    ]
    result = run_rms(within_zero_specs)
    g1_effect = result.simple_effects_b[0]
    assert g1_effect.available is False
    assert g1_effect.statistic is None and g1_effect.p_value is None
    assert g1_effect.ss_error == 0.0
    assert g1_effect.partial_eta_squared is None
    assert g1_effect.note and "error variance is zero" in g1_effect.note
    assert result.simple_effects_b[1].available is True
    assert all(effect.available for effect in result.simple_effects_a)
    g1_within = [item for item in result.within_comparisons if item.factor_a_level == "G1"]
    assert all(item.available is False for item in g1_within)
    assert all(item.note and "identical" in item.note for item in g1_within)
    assert all(item.p_adjusted is None and item.rejected is None for item in g1_within)
    g2_within = [item for item in result.within_comparisons if item.factor_a_level == "G2"]
    assert all(item.available is True for item in g2_within)
    assert all(item.available is True for item in result.between_comparisons)
    simple_check = next(c for c in result.checks if c.name == "Simple effects computable")
    assert simple_check.status == "warning"
    assert "Factor B within 'G1'" in simple_check.detail
    json.dumps(result.model_dump(), allow_nan=False)

    between_zero_specs = [
        ("G1", "B1", [1.0, 1.0, 1.0]),
        ("G1", "B2", [2.0, 3.0, 4.0]),
        ("G2", "B1", [1.0, 1.0, 1.0]),
        ("G2", "B2", [5.0, 6.0, 7.0]),
    ]
    zero_between = run_rms(between_zero_specs)
    b1_effect = zero_between.simple_effects_a[0]
    assert b1_effect.available is False
    assert b1_effect.note and "Between-subjects error variance is zero" in b1_effect.note
    assert zero_between.simple_effects_a[1].available is True
    assert zero_between.simple_effects_b[0].available is True
    b1_between = [item for item in zero_between.between_comparisons if item.factor_b_level == "B1"]
    assert all(item.available is False for item in b1_between)
    assert all(item.note and "Pooled standard error is zero" in item.note for item in b1_between)
    assert all(
        item.available is True
        for item in zero_between.between_comparisons
        if item.factor_b_level == "B2"
    )
    json.dumps(zero_between.model_dump(), allow_nan=False)

    single_specs = [
        ("G1", "B1", [1.0, 2.0, 4.0, 5.0]),
        ("G1", "B2", [3.0, 4.0, 6.0, 8.0]),
        ("G2", "B1", [9.0]),
        ("G2", "B2", [12.0]),
    ]
    single = run_rms(single_specs)
    assert single.rows.subjects_used == 5
    assert single.simple_effects_b[0].available is True
    g2_effect = single.simple_effects_b[1]
    assert g2_effect.available is False
    assert g2_effect.note and "At least two complete subjects" in g2_effect.note
    assert all(effect.available for effect in single.simple_effects_a)
    g2_within = [item for item in single.within_comparisons if item.factor_a_level == "G2"]
    assert all(item.available is False for item in g2_within)
    assert all(item.note and "at least 2 complete pairs" in item.note for item in g2_within)
    assert all(item.available is False for item in single.between_comparisons)
    assert all(
        item.note and "at least 2 complete subjects in each Factor A group" in item.note
        for item in single.between_comparisons
    )
    json.dumps(single.model_dump(), allow_nan=False)

    all_single = run_rms(
        [
            ("G1", "B1", [3.0]),
            ("G1", "B2", [7.0]),
            ("G2", "B1", [5.0]),
            ("G2", "B2", [9.0]),
        ]
    )
    assert all(not effect.available for effect in all_single.simple_effects_b)
    for effect in all_single.simple_effects_a:
        assert effect.available is False
        assert effect.note and "More complete subjects" in effect.note
    assert all(not item.available for item in all_single.within_comparisons)
    assert all(not item.available for item in all_single.between_comparisons)
    json.dumps(all_single.model_dump(), allow_nan=False)


def test_mixed_cells_counts_and_notes() -> None:
    specs = [
        ("G1", "B1", [1.0, 2.0, 3.0, 4.0, 5.0]),
        ("G1", "B2", [2.0, None, "bad", 4.0, 6.0]),
        ("G1", "B3", [3.0, 4.0, 5.0, 6.0, 7.0]),
        ("G2", "B1", [2.0, 3.0, 4.0, 5.0, 6.0]),
        ("G2", "B2", [4.0, 5.0, 6.0, 7.0, 8.0]),
        ("G2", "B3", [5.0, 6.0, 7.0, 8.0, 9.0]),
    ]
    result = run_rms(specs)
    assert result.rows.subjects_used == 8
    assert result.rows.excluded_rows == 2
    assert result.rows.excluded_missing_cells == 1
    assert result.rows.excluded_non_numeric_cells == 1
    assert result.rows.groups[0].subjects_used == 3
    assert result.rows.groups[0].excluded_rows == 2
    assert result.rows.groups[1].excluded_rows == 0
    assert [effect.n for effect in result.simple_effects_b] == [3, 5]
    assert [effect.n_total for effect in result.simple_effects_a] == [8, 8, 8]
    assert next(c for c in result.checks if c.name == "Numeric data").status == "warning"
    assert next(c for c in result.checks if c.name == "Complete subjects").status == "warning"
    assert "excluded" in result.summary
    json.dumps(result.model_dump(), allow_nan=False)


def test_alpha_and_confidence_levels_are_echoed_and_change_results() -> None:
    base = run_rms(balanced_specs())
    strict = run_rms(balanced_specs(), alpha=1e-9)
    assert strict.params.alpha == 1e-9
    for left, right in zip(base.within_comparisons, strict.within_comparisons, strict=True):
        _close(left.p_value, right.p_value)
        _close(left.p_adjusted, right.p_adjusted)
        assert right.rejected is False
    assert "alpha = 1e-09" in strict.summary

    narrow = run_rms(balanced_specs(), confidence_level=0.90)
    assert narrow.params.confidence_level == 0.90
    for left, right in zip(base.within_comparisons, narrow.within_comparisons, strict=True):
        _close(left.p_value, right.p_value)
        _close(left.statistic, right.statistic)
        assert (right.ci_upper or 0.0) - (right.ci_lower or 0.0) < (
            (left.ci_upper or 0.0) - (left.ci_lower or 0.0)
        )
        assert (right.effect_size_ci_upper or 0.0) - (right.effect_size_ci_lower or 0.0) < (
            left.effect_size_ci_upper or 0.0
        ) - (left.effect_size_ci_lower or 0.0)
    for left, right in zip(base.between_comparisons, narrow.between_comparisons, strict=True):
        _close(left.p_value, right.p_value)
        assert (right.ci_upper or 0.0) - (right.ci_lower or 0.0) < (
            (left.ci_upper or 0.0) - (left.ci_lower or 0.0)
        )
    assert "Confidence level 0.9" in narrow.summary
    json.dumps(narrow.model_dump(), allow_nan=False)


def test_extreme_values_stay_finite_and_json_safe() -> None:
    base = run_rms(balanced_specs())
    huge = run_rms(
        [
            (group, title, [value * 1e300 for value in values])
            for group, title, values in balanced_specs()
        ]
    )
    for left, right in zip(base.simple_effects_b, huge.simple_effects_b, strict=True):
        _close(left.statistic, right.statistic)
        _close(left.p_value, right.p_value)
        _close(left.partial_eta_squared, right.partial_eta_squared)
        assert right.ss_between is None or right.ss_between > 0
    for left, right in zip(base.simple_effects_a, huge.simple_effects_a, strict=True):
        _close(left.statistic, right.statistic)
        _close(left.p_value, right.p_value)
        _close(left.partial_eta_squared, right.partial_eta_squared)
    for left, right in zip(base.within_comparisons, huge.within_comparisons, strict=True):
        if not left.available:
            # A tiny absolute difference can vanish when values are scaled near the
            # floating-point limit; scaling must never turn valid output into NaN/Inf.
            assert right.note is None or "identical" in right.note or "not computable" in right.note
            continue
        assert right.available is True
        _close(left.statistic, right.statistic)
        _close(left.p_value, right.p_value)
        _close(left.effect_size, right.effect_size)
        _close(left.effect_size_ci_lower, right.effect_size_ci_lower)
        _close(left.effect_size_ci_upper, right.effect_size_ci_upper)
    for left, right in zip(base.between_comparisons, huge.between_comparisons, strict=True):
        _close(left.statistic, right.statistic)
        _close(left.p_value, right.p_value)
        _close(left.effect_size, right.effect_size)
    assert "excluded" not in huge.summary
    result = json.dumps(huge.model_dump(), allow_nan=False)
    assert "Infinity" not in result and "NaN" not in result


@given(
    st.lists(
        st.floats(min_value=-1e4, max_value=1e4, allow_nan=False, allow_infinity=False),
        min_size=18,
        max_size=18,
    )
)
@settings(max_examples=15, deadline=None)
def test_random_data_pvalues_and_effect_sizes_are_bounded(values: list[float]) -> None:
    specs: list[tuple[str, str, list[float]]] = []
    for group_index, group in enumerate(("G1", "G2")):
        offset = group_index * 9
        for b_index in range(3):
            column = [values[offset + subject * 3 + b_index] for subject in range(3)]
            specs.append((group, f"B{b_index + 1}", column))
    result = run_rms(specs)
    for effect in (*result.simple_effects_b, *result.simple_effects_a):
        if effect.p_value is not None:
            assert 0.0 <= effect.p_value <= 1.0
        if effect.partial_eta_squared is not None:
            assert 0.0 <= effect.partial_eta_squared <= 1.0
    for item in (*result.within_comparisons, *result.between_comparisons):
        if item.p_value is not None:
            assert 0.0 <= item.p_value <= 1.0
        if item.available:
            assert item.p_adjusted is not None
            assert 0.0 <= item.p_adjusted <= 1.0
            assert item.rejected is (item.p_adjusted <= 0.05)
        else:
            assert item.p_adjusted is None
            assert item.rejected is None
    json.dumps(result.model_dump(), allow_nan=False)


def test_pooled_error_terms_apply_to_simple_effects_and_comparisons() -> None:
    separate = run_rms(balanced_specs())
    pooled = run_rms(balanced_specs(), error_term="pooled")
    assert pooled.params.error_term == "pooled"
    assert separate.params.error_term == "separate"

    for effect in pooled.simple_effects_b:
        assert effect.available is True
        assert effect.df1 == 2
        assert effect.df2 == (10 - 2) * (3 - 1)
        assert effect.ss_error == pytest.approx(pooled.simple_effects_b[0].ss_error)
        assert effect.note is None
    assert pooled.simple_effects_b[0].statistic != pytest.approx(
        separate.simple_effects_b[0].statistic
    )
    for effect in pooled.simple_effects_a:
        assert effect.available is True
        assert effect.df1 == 1
        assert effect.df2 == 3 * (10 - 2)
        assert effect.ss_error == pytest.approx(pooled.simple_effects_a[0].ss_error)
        assert effect.note is None
    assert pooled.simple_effects_a[0].statistic != pytest.approx(
        separate.simple_effects_a[0].statistic
    )

    within_df = (10 - 2) * (3 - 1)
    between_df = 3 * (10 - 2)
    for item in pooled.within_comparisons:
        assert item.available is True
        assert item.df == float(within_df)
        assert item.p_value != pytest.approx(
            next(
                other.p_value
                for other in separate.within_comparisons
                if other.factor_a_index == item.factor_a_index
                and other.factor_b_a_index == item.factor_b_a_index
                and other.factor_b_b_index == item.factor_b_b_index
            )
        )
        assert item.p_adjusted is not None
        assert item.rejected is (item.p_adjusted <= pooled.params.alpha)
    for group in pooled.factor_a_levels:
        family = [item for item in pooled.within_comparisons if item.factor_a_level == group]
        raw = [item.p_value for item in family if item.p_value is not None]
        assert [item.p_adjusted for item in family] == pytest.approx(adjust_p_values(raw, "holm"))
    within_first = pooled.within_comparisons[0]
    pooled_error_ms = pooled.simple_effects_b[0].ss_error / within_df
    assert within_first.effect_size == pytest.approx(
        within_first.mean_difference / (2.0 * pooled_error_ms) ** 0.5
    )
    assert within_first.effect_size_ci_lower is not None
    assert within_first.effect_size_ci_upper is not None
    assert (
        within_first.effect_size_ci_lower
        < within_first.effect_size
        < within_first.effect_size_ci_upper
    )

    for item in pooled.between_comparisons:
        assert item.available is True
        assert item.df == float(between_df)
        assert item.p_adjusted is not None
        assert item.rejected is (item.p_adjusted <= pooled.params.alpha)
    between_first = pooled.between_comparisons[0]
    pooled_between_ms = pooled.simple_effects_a[0].ss_error / between_df
    expected_g = (between_first.mean_difference / pooled_between_ms**0.5) * (
        1.0 - 3.0 / (4.0 * between_df - 1.0)
    )
    assert between_first.effect_size == pytest.approx(expected_g)
    assert between_first.effect_size_ci_lower is not None
    assert between_first.effect_size_ci_upper is not None
    assert (
        between_first.effect_size_ci_lower
        < between_first.effect_size
        < between_first.effect_size_ci_upper
    )
    for level in pooled.factor_b_levels:
        family = [item for item in pooled.between_comparisons if item.factor_b_level == level]
        raw = [item.p_value for item in family if item.p_value is not None]
        assert [item.p_adjusted for item in family] == pytest.approx(adjust_p_values(raw, "holm"))

    assert "pooled error terms from the mixed ANOVA" in pooled.summary
    assert "separate error terms for each Factor A group" in separate.summary
    sphericity = next(c for c in pooled.checks if c.name == "Sphericity")
    assert "Pooled within-subject error also assumes equal error variance" in sphericity.detail
    equal_variance = next(c for c in pooled.checks if c.name == "Equal variances")
    assert "use the pooled error term" in equal_variance.detail
    json.dumps(pooled.model_dump(), allow_nan=False)


def test_pooled_error_unavailable_edges_and_zero_separate_error() -> None:
    single_specs = [
        ("G1", "B1", [1.0, 2.0, 4.0, 5.0]),
        ("G1", "B2", [3.0, 4.0, 6.0, 8.0]),
        ("G2", "B1", [9.0]),
        ("G2", "B2", [12.0]),
    ]
    single = run_rms(single_specs, error_term="pooled")
    assert all(effect.available for effect in single.simple_effects_b)
    assert [effect.df2 for effect in single.simple_effects_b] == [3, 3]
    assert all(effect.available for effect in single.simple_effects_a)
    assert [effect.df2 for effect in single.simple_effects_a] == [6, 6]
    g2_within = [item for item in single.within_comparisons if item.factor_a_level == "G2"]
    assert all(item.available is False for item in g2_within)
    assert all(item.note and "at least 2 complete pairs" in item.note for item in g2_within)
    for item in single.between_comparisons:
        assert item.available is True
        assert item.df == 6.0
        assert item.p_adjusted is not None
    complete_check = next(c for c in single.checks if c.name == "Complete subjects")
    assert (
        "Paired comparisons within these groups need at least two complete subjects"
        in complete_check.detail
    )
    assert (
        "pooled-error simple effects and unpaired comparisons can still be computed"
        in complete_check.detail
    )
    json.dumps(single.model_dump(), allow_nan=False)

    all_single = run_rms(
        [
            ("G1", "B1", [3.0]),
            ("G1", "B2", [7.0]),
            ("G2", "B1", [5.0]),
            ("G2", "B2", [9.0]),
        ],
        error_term="pooled",
    )
    for effect in (*all_single.simple_effects_b, *all_single.simple_effects_a):
        assert effect.available is False
        assert effect.note and "zero degrees of freedom" in effect.note
    for item in all_single.within_comparisons:
        assert item.available is False
        assert item.note and "at least 2 complete pairs" in item.note
    for item in all_single.between_comparisons:
        assert item.available is False
        assert item.note and "zero degrees of freedom" in item.note
        assert item.p_adjusted is None
        assert item.rejected is None
    json.dumps(all_single.model_dump(), allow_nan=False)

    s = [1.0, 2.0, 4.0, 7.0]
    s2 = [2.0, 5.0, 3.0, 6.0]
    zero_separate_specs = [
        ("G1", "B1", s),
        ("G1", "B2", [value + 2.0 for value in s]),
        ("G1", "B3", [value + 5.0 for value in s]),
        ("G2", "B1", [value + 1.0 for value in s2]),
        (
            "G2",
            "B2",
            [value + offset for value, offset in zip(s2, [1.0, 3.0, 2.0, 4.0], strict=True)],
        ),
        (
            "G2",
            "B3",
            [value + offset for value, offset in zip(s2, [6.0, 8.0, 9.0, 7.0], strict=True)],
        ),
    ]
    zero_separate = run_rms(zero_separate_specs)
    zero_pooled = run_rms(zero_separate_specs, error_term="pooled")
    assert zero_separate.simple_effects_b[0].available is False
    assert zero_pooled.simple_effects_b[0].available is True
    assert zero_pooled.simple_effects_b[0].df2 == (8 - 2) * (3 - 1)
    g1_within_separate = [
        item for item in zero_separate.within_comparisons if item.factor_a_level == "G1"
    ]
    g1_within_pooled = [
        item for item in zero_pooled.within_comparisons if item.factor_a_level == "G1"
    ]
    assert all(item.available is False for item in g1_within_separate)
    assert all(item.available is True for item in g1_within_pooled)
    json.dumps(zero_pooled.model_dump(), allow_nan=False)
