"""Assumption checklist for repeated-measures simple-effects post-hoc tests."""

from __future__ import annotations

from app.stats.common import AssumptionCheck
from app.stats.repeated_measures_simple_effects_models import (
    BetweenComparison,
    RepeatedMeasuresSimpleEffectsResult,
    WithinComparison,
)

_ADJUSTMENT_LABELS: dict[str, str] = {
    "holm": "Holm",
    "bonferroni": "Bonferroni",
    "benjamini_hochberg": "Benjamini-Hochberg",
    "benjamini_krieger_yekutieli": "Benjamini-Krieger-Yekutieli",
}


def _numeric_check(result: RepeatedMeasuresSimpleEffectsResult) -> AssumptionCheck:
    total = result.rows.excluded_non_numeric_cells
    if total > 0:
        details = ", ".join(
            f'"{group.title}" ({group.excluded_non_numeric_cells})'
            for group in result.rows.groups
            if group.excluded_non_numeric_cells
        )
        return AssumptionCheck(
            name="Numeric data",
            status="warning",
            detail=(
                f"Non-numeric or non-finite cells were ignored: {details}. "
                "Subject rows with such cells in any Factor B condition were excluded."
            ),
        )
    return AssumptionCheck(
        name="Numeric data",
        status="passed",
        detail="Every non-empty cell in the selected groups was numeric and finite.",
    )


def _complete_subjects_check(result: RepeatedMeasuresSimpleEffectsResult) -> AssumptionCheck:
    rows = result.rows
    small_groups = [group for group in rows.groups if group.subjects_used < 2]
    if rows.excluded_rows > 0 or small_groups:
        parts: list[str] = []
        if rows.excluded_rows > 0:
            parts.append(
                f"{rows.excluded_rows} subject row(s) were excluded because at least "
                "one Factor B cell was missing or non-numeric "
                f"({rows.excluded_missing_cells} missing and "
                f"{rows.excluded_non_numeric_cells} non-numeric cell(s) in excluded rows)."
            )
        if small_groups:
            names = ", ".join(f'"{group.title}" ({group.subjects_used})' for group in small_groups)
            if result.params.error_term == "pooled":
                small_group_text = (
                    "Paired comparisons within these groups need at least two complete "
                    "subjects; pooled-error simple effects and unpaired comparisons can "
                    "still be computed if the pooled error term is available."
                )
            else:
                small_group_text = (
                    "Within-subject simple effects, paired comparisons, and unpaired "
                    "Factor A comparisons need at least two complete subjects per group."
                )
            parts.append(
                "These Factor A groups have fewer than two complete subjects: "
                f"{names}. {small_group_text}"
            )
        parts.append(f"{rows.subjects_used} complete subject(s) were used.")
        return AssumptionCheck(
            name="Complete subjects",
            status="warning",
            detail=" ".join(parts),
        )
    return AssumptionCheck(
        name="Complete subjects",
        status="passed",
        detail=(
            f"All {rows.subjects_used} subjects across {len(rows.groups)} Factor A "
            "group(s) were complete across the Factor B conditions."
        ),
    )


def _design_check(result: RepeatedMeasuresSimpleEffectsResult) -> AssumptionCheck:
    return AssumptionCheck(
        name="Complete design",
        status="passed",
        detail=(
            f"Factor A has {len(result.factor_a_levels)} level(s) and Factor B has "
            f"{len(result.factor_b_levels)} level(s). Every Factor A group has one "
            "column per Factor B level."
        ),
    )


def _simple_effects_check(result: RepeatedMeasuresSimpleEffectsResult) -> AssumptionCheck:
    unavailable: list[str] = []
    for effect in result.simple_effects_b:
        if not effect.available:
            unavailable.append(
                f"Factor B within '{effect.factor_a_level}': {effect.note or 'not computable'}"
            )
    for between_effect in result.simple_effects_a:
        if not between_effect.available:
            unavailable.append(
                f"Factor A at '{between_effect.factor_b_level}': "
                f"{between_effect.note or 'not computable'}"
            )
    total = len(result.simple_effects_b) + len(result.simple_effects_a)
    if unavailable:
        return AssumptionCheck(
            name="Simple effects computable",
            status="warning",
            detail=(
                f"{len(unavailable)} of {total} simple main effects could not be "
                "computed: " + "; ".join(unavailable) + "."
            ),
        )
    return AssumptionCheck(
        name="Simple effects computable",
        status="passed",
        detail=f"All {total} simple main effects are computable.",
    )


def _adjustment_check(result: RepeatedMeasuresSimpleEffectsResult) -> AssumptionCheck:
    all_comparisons: list[WithinComparison | BetweenComparison] = [
        *result.within_comparisons,
        *result.between_comparisons,
    ]
    unavailable = sum(1 for item in all_comparisons if not item.available)
    families: list[str] = []
    if result.within_comparisons:
        families.append("per Factor A group for paired Factor B comparisons")
    if result.between_comparisons:
        families.append("per Factor B level for unpaired Factor A comparisons")
    family_text = " and ".join(families) if families else "per simple-effect family"
    if result.params.adjustment == "none":
        detail = (
            f"No multiple-comparison adjustment was applied (simple-effect families: {family_text})"
        )
    else:
        label = _ADJUSTMENT_LABELS[result.params.adjustment]
        detail = f"Adjusted p-values use {label} within each simple-effect family ({family_text})"
    detail += (
        f". {len(all_comparisons) - unavailable} available comparison(s) were compared"
        + (
            f"; {unavailable} unavailable comparison(s) were excluded from adjustment."
            if unavailable and result.params.adjustment != "none"
            else f"; {unavailable} unavailable comparison(s) had no p-value."
            if unavailable
            else "."
        )
        + " Reported confidence intervals are unadjusted for multiple comparisons."
    )
    return AssumptionCheck(
        name="Multiple-comparison control",
        status="not_applicable",
        detail=detail,
    )


def _sphericity_check(result: RepeatedMeasuresSimpleEffectsResult) -> AssumptionCheck:
    if len(result.factor_b_levels) == 2:
        detail = (
            "With two Factor B levels, sphericity holds automatically for the "
            "within-subject simple effects."
        )
    else:
        detail = (
            "The within-subject simple effects and paired comparisons assume "
            "sphericity across Factor B levels. Sphericity is not recomputed here; "
            "see the repeated-measures two-way ANOVA panel for pooled sphericity "
            "diagnostics."
        )
    if result.params.error_term == "pooled":
        detail += (
            " Pooled within-subject error also assumes equal error variance across Factor A groups."
        )
    return AssumptionCheck(
        name="Sphericity",
        status="not_applicable",
        detail=detail,
    )


def _equal_variance_check(result: RepeatedMeasuresSimpleEffectsResult) -> AssumptionCheck:
    if result.params.error_term == "pooled":
        detail = (
            "The between-subjects simple effects and unpaired Factor A comparisons "
            "use the pooled error term and assume equal variances across Factor A "
            "groups. This is not tested here; see the two-way ANOVA panel for "
            "Bartlett's test as a reference."
        )
    else:
        detail = (
            "The between-subjects simple effects and unpaired Factor A comparisons "
            "assume equal variances across Factor A groups. This is not tested here; "
            "see the two-way ANOVA panel for Bartlett's test as a reference."
        )
    return AssumptionCheck(
        name="Equal variances",
        status="not_applicable",
        detail=detail,
    )


def _design_assumption_check() -> AssumptionCheck:
    return AssumptionCheck(
        name="Independent subjects and paired design",
        status="not_applicable",
        detail=(
            "The analysis assumes independent subjects within each Factor A group and "
            "one measurement per subject at every Factor B level. This cannot be "
            "tested automatically; verify it matches the experimental design."
        ),
    )


def build_checks(result: RepeatedMeasuresSimpleEffectsResult) -> list[AssumptionCheck]:
    return [
        _numeric_check(result),
        _complete_subjects_check(result),
        _design_check(result),
        _simple_effects_check(result),
        _adjustment_check(result),
        _sphericity_check(result),
        _equal_variance_check(result),
        _design_assumption_check(),
    ]
