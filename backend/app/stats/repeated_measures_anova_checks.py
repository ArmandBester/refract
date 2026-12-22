"""Assumption checklist for one-way repeated-measures ANOVA."""

from __future__ import annotations

from app.stats.common import AssumptionCheck, CheckStatus
from app.stats.repeated_measures_anova_models import RepeatedMeasuresAnovaResult


def _numeric_check(result: RepeatedMeasuresAnovaResult) -> AssumptionCheck:
    total = sum(group.non_numeric for group in result.group_summaries)
    if total > 0:
        details = ", ".join(
            f'"{group.title}" ({group.non_numeric})'
            for group in result.group_summaries
            if group.non_numeric
        )
        return AssumptionCheck(
            name="Numeric data",
            status="warning",
            detail=(
                f"Non-numeric or non-finite cells were ignored in: {details}. "
                "Rows with such cells in any condition were excluded."
            ),
        )
    return AssumptionCheck(
        name="Numeric data",
        status="passed",
        detail="Every non-empty cell in the selected groups was numeric and finite.",
    )


def _complete_subjects_check(result: RepeatedMeasuresAnovaResult) -> AssumptionCheck:
    rows = result.rows
    if rows.subjects_used < 2:
        return AssumptionCheck(
            name="Complete subjects",
            status="failed",
            detail=(
                f"Only {rows.subjects_used} complete row(s) of {rows.total_rows} were "
                "available. Repeated-measures ANOVA requires at least two complete subjects."
            ),
        )
    if rows.excluded_rows > 0:
        return AssumptionCheck(
            name="Complete subjects",
            status="warning",
            detail=(
                f"{rows.excluded_rows} of {rows.total_rows} rows were excluded "
                "because at least one condition cell was missing or non-numeric "
                f"({rows.excluded_missing_cells} missing and "
                f"{rows.excluded_non_numeric_cells} non-numeric cell(s) in excluded "
                f"rows). {rows.subjects_used} complete rows were used."
            ),
        )
    return AssumptionCheck(
        name="Complete subjects",
        status="passed",
        detail=f"All {rows.subjects_used} rows were complete across the selected conditions.",
    )


def _error_variance_check(result: RepeatedMeasuresAnovaResult) -> AssumptionCheck:
    if result.omnibus.available:
        return AssumptionCheck(
            name="Error variance",
            status="passed",
            detail=(
                "The within-subject error mean square is positive and the F statistic "
                "is computable."
            ),
        )
    note = result.omnibus.note or "The repeated-measures ANOVA is not computable."
    return AssumptionCheck(
        name="Error variance",
        status="warning",
        detail=note,
    )


def _normality_check(result: RepeatedMeasuresAnovaResult) -> AssumptionCheck:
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
                f"(p = {normality.p_value:.6g}). Interpret the F test with caution."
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


def _format_p(value: float | None) -> str:
    return "n/a" if value is None else f"{value:.6g}"


def _sphericity_check(result: RepeatedMeasuresAnovaResult) -> AssumptionCheck:
    sphericity = result.sphericity
    if sphericity.available and len(result.groups) == 2:
        return AssumptionCheck(
            name="Sphericity",
            status="passed",
            detail=(
                "With two conditions, sphericity holds automatically; Mauchly's test "
                "is not applicable."
            ),
        )
    if not sphericity.available:
        note = sphericity.note or "Sphericity diagnostics are not available."
        status: CheckStatus = (
            "not_applicable" if "More subjects than conditions" in note else "warning"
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
    if sphericity.mauchly_p_value is not None and sphericity.mauchly_p_value < result.params.alpha:
        return AssumptionCheck(
            name="Sphericity",
            status="warning",
            detail=(
                f"Mauchly's test rejected sphericity at alpha = {result.params.alpha} "
                f"(W = {_format_p(sphericity.mauchly_w)}, "
                f"p = {_format_p(sphericity.mauchly_p_value)}). "
                "The uncorrected F test may be too liberal; report a Greenhouse-Geisser "
                f"(epsilon = {_format_p(sphericity.greenhouse_geisser_epsilon)}, "
                f"p = {_format_p(sphericity.greenhouse_geisser_p_value)}) or "
                "Huynh-Feldt "
                f"(epsilon = {_format_p(sphericity.huynh_feldt_epsilon)}, "
                f"p = {_format_p(sphericity.huynh_feldt_p_value)}) corrected p-value."
            ),
        )
    return AssumptionCheck(
        name="Sphericity",
        status="passed",
        detail=(
            "Mauchly's test did not reject sphericity at alpha = "
            f"{result.params.alpha} (W = {_format_p(sphericity.mauchly_w)}, "
            f"p = {_format_p(sphericity.mauchly_p_value)}). "
            f"Greenhouse-Geisser epsilon = {_format_p(sphericity.greenhouse_geisser_epsilon)}; "
            f"Huynh-Feldt epsilon = {_format_p(sphericity.huynh_feldt_epsilon)}."
        ),
    )


def _design_check(result: RepeatedMeasuresAnovaResult) -> AssumptionCheck:
    two_group_note = (
        " With two conditions, the F test is equivalent to a paired t test."
        if len(result.groups) == 2
        else ""
    )
    return AssumptionCheck(
        name="Independent subjects",
        status="not_applicable",
        detail=(
            "Repeated-measures ANOVA assumes independent subjects and one measurement "
            "per condition for each subject. This cannot be tested automatically; verify "
            "it matches the experimental design. Each condition must be one column so "
            f"rows pair across conditions.{two_group_note}"
        ),
    )


def build_checks(result: RepeatedMeasuresAnovaResult) -> list[AssumptionCheck]:
    return [
        _numeric_check(result),
        _complete_subjects_check(result),
        _error_variance_check(result),
        _normality_check(result),
        _sphericity_check(result),
        _design_check(result),
    ]
