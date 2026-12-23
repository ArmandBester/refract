"""Assumption checklist for repeated-measures two-way ANOVA (mixed design)."""

from __future__ import annotations

from app.stats.common import AssumptionCheck, CheckStatus
from app.stats.repeated_measures_two_way_anova_models import (
    RepeatedMeasuresTwoWayAnovaEffect,
    RepeatedMeasuresTwoWayAnovaResult,
)


def _numeric_check(result: RepeatedMeasuresTwoWayAnovaResult) -> AssumptionCheck:
    total = sum(cell.non_numeric for cell in result.cell_summaries)
    if total > 0:
        groups = {
            cell.factor_a_level: cell.non_numeric
            for cell in result.cell_summaries
            if cell.non_numeric
        }
        details = ", ".join(f'"{title}" ({count})' for title, count in groups.items())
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


def _complete_subjects_check(result: RepeatedMeasuresTwoWayAnovaResult) -> AssumptionCheck:
    rows = result.rows
    if rows.subjects_used == 0 or any(group.subjects_used == 0 for group in rows.groups):
        return AssumptionCheck(
            name="Complete subjects",
            status="failed",
            detail=(
                "At least one Factor A group has no complete subjects across the "
                "Factor B conditions."
            ),
        )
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
            parts.append(
                "These Factor A groups have fewer than two complete subjects: "
                f"{names}. More subjects are needed to estimate between-subject variance."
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


def _design_check(result: RepeatedMeasuresTwoWayAnovaResult) -> AssumptionCheck:
    return AssumptionCheck(
        name="Complete design",
        status="passed",
        detail=(
            f"Factor A has {len(result.factor_a_levels)} level(s) and Factor B has "
            f"{len(result.factor_b_levels)} level(s). Every Factor A group has one "
            "column per Factor B level."
        ),
    )


def _find_effect(
    result: RepeatedMeasuresTwoWayAnovaResult, source: str
) -> RepeatedMeasuresTwoWayAnovaEffect | None:
    return next((effect for effect in result.effects if effect.source == source), None)


def _between_error_check(result: RepeatedMeasuresTwoWayAnovaResult) -> AssumptionCheck:
    effect = _find_effect(result, "Factor A (between subjects)")
    if effect is not None and effect.statistic is not None and effect.p_value is not None:
        return AssumptionCheck(
            name="Between-subjects error variance",
            status="passed",
            detail=(
                "The subjects-within-A error mean square is positive and the "
                "between-subjects F statistic is computable."
            ),
        )
    note = (
        effect.note
        if effect is not None and effect.note
        else "The between-subjects F test is not computable."
    )
    return AssumptionCheck(
        name="Between-subjects error variance",
        status="warning",
        detail=note,
    )


def _within_error_check(result: RepeatedMeasuresTwoWayAnovaResult) -> AssumptionCheck:
    effect = _find_effect(result, "Factor B (within subjects)")
    interaction = _find_effect(result, "A x B interaction")
    if (
        effect is not None
        and effect.statistic is not None
        and interaction is not None
        and interaction.statistic is not None
    ):
        return AssumptionCheck(
            name="Within-subject error variance",
            status="passed",
            detail=(
                "The within-subject error mean square is positive and the Factor B "
                "and interaction F statistics are computable."
            ),
        )
    note = (
        effect.note
        if effect is not None and effect.note
        else "The within-subjects F tests are not computable."
    )
    return AssumptionCheck(
        name="Within-subject error variance",
        status="warning",
        detail=note,
    )


def _normality_check(result: RepeatedMeasuresTwoWayAnovaResult) -> AssumptionCheck:
    normality = result.residual_normality
    if not normality.available or normality.p_value is None:
        return AssumptionCheck(
            name="Approximately normal residuals",
            status="not_applicable",
            detail=(
                normality.note or "No Shapiro-Wilk normality test was available for the residuals."
            ),
        )
    if normality.p_value < result.params.alpha:
        return AssumptionCheck(
            name="Approximately normal residuals",
            status="warning",
            detail=(
                f"Shapiro-Wilk rejected normality at alpha = {result.params.alpha} "
                f"(p = {normality.p_value:.6g}). Interpret the F tests with caution."
            ),
        )
    return AssumptionCheck(
        name="Approximately normal residuals",
        status="passed",
        detail=(
            f"Shapiro-Wilk did not reject normality at alpha = {result.params.alpha} "
            f"(p = {normality.p_value:.6g})."
        ),
    )


def _format_value(value: float | None) -> str:
    return "n/a" if value is None else f"{value:.6g}"


def _sphericity_check(result: RepeatedMeasuresTwoWayAnovaResult) -> AssumptionCheck:
    sphericity = result.sphericity
    if len(result.factor_b_levels) == 2:
        return AssumptionCheck(
            name="Sphericity",
            status="passed",
            detail=(
                "With two within-subjects conditions, sphericity holds automatically; "
                "Mauchly's test is not applicable."
            ),
        )
    if not sphericity.available:
        note = sphericity.note or "Sphericity diagnostics are not available."
        status: CheckStatus = (
            "not_applicable" if "More error degrees of freedom" in note else "warning"
        )
        return AssumptionCheck(name="Sphericity", status=status, detail=note)
    if not sphericity.mauchly_available:
        return AssumptionCheck(
            name="Sphericity",
            status="not_applicable",
            detail=(
                sphericity.note
                or "Mauchly's test was not available; epsilon estimates were computed."
            ),
        )
    gg = sphericity.greenhouse_geisser
    hf = sphericity.huynh_feldt
    corrections = (
        "Factor B corrected p: Greenhouse-Geisser = "
        f"{_format_value(gg.factor_b_p_value)} (epsilon = "
        f"{_format_value(gg.epsilon)}), Huynh-Feldt = "
        f"{_format_value(hf.factor_b_p_value)} (epsilon = "
        f"{_format_value(hf.epsilon)}). Interaction corrected p: "
        f"Greenhouse-Geisser = {_format_value(gg.interaction_p_value)}, "
        f"Huynh-Feldt = {_format_value(hf.interaction_p_value)}."
    )
    if sphericity.mauchly_p_value is not None and sphericity.mauchly_p_value < result.params.alpha:
        return AssumptionCheck(
            name="Sphericity",
            status="warning",
            detail=(
                f"Mauchly's test rejected sphericity at alpha = {result.params.alpha} "
                f"(W = {_format_value(sphericity.mauchly_w)}, "
                f"p = {_format_value(sphericity.mauchly_p_value)}). "
                "The uncorrected within-subject F tests may be too liberal; prefer a "
                f"corrected p-value. {corrections}"
            ),
        )
    return AssumptionCheck(
        name="Sphericity",
        status="passed",
        detail=(
            "Mauchly's test did not reject sphericity at alpha = "
            f"{result.params.alpha} (W = {_format_value(sphericity.mauchly_w)}, "
            f"p = {_format_value(sphericity.mauchly_p_value)}). {corrections}"
        ),
    )


def _independent_subjects_check(
    result: RepeatedMeasuresTwoWayAnovaResult,
) -> AssumptionCheck:
    return AssumptionCheck(
        name="Independent subjects",
        status="not_applicable",
        detail=(
            "The mixed design assumes independent subjects within each Factor A group, "
            "with each subject measured at every Factor B level. This cannot be tested "
            "automatically; verify it matches the experimental design. Each Factor A "
            "group must have one column per Factor B level."
        ),
    )


def build_checks(result: RepeatedMeasuresTwoWayAnovaResult) -> list[AssumptionCheck]:
    return [
        _numeric_check(result),
        _complete_subjects_check(result),
        _design_check(result),
        _between_error_check(result),
        _within_error_check(result),
        _normality_check(result),
        _sphericity_check(result),
        _independent_subjects_check(result),
    ]
