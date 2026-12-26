"""Contingency table analysis: chi-square, Fisher exact, odds ratio, relative risk.

Tables use the first column as row labels and each remaining column as a count
column. Blank count cells count as zero. Chi-square is Pearson chi-square with
an optional Yates continuity correction for 2 by 2 tables (matching base R
``chisq.test``). Fisher exact is two-sided for 2 by 2 tables (matching base R
``fisher.test`` p-values). Odds ratio and relative risk use sample estimates
with Woolf log confidence intervals and are unavailable when any cell is zero.
"""

from __future__ import annotations

import math
import re

from scipy import stats

from app.stats.common import AssumptionCheck
from app.stats.contingency_models import (
    ChiSquareResult,
    ContingencyColumn,
    ContingencyInput,
    ContingencyInputError,
    ContingencyParams,
    ContingencyResult,
    EffectEstimate,
    FisherExactResult,
)

_COUNT_PATTERN = re.compile(r"\d+")


def _parse_count(raw: str | None, *, row_index: int, column_index: int) -> int:
    if raw is None:
        return 0
    text = raw.strip()
    if text == "":
        return 0
    if not _COUNT_PATTERN.fullmatch(text):
        raise ContingencyInputError(
            f"Count in row {row_index + 1}, column {column_index + 1} "
            "must be a non-negative whole number."
        )
    return int(text)


def parse_contingency_input(
    data: ContingencyInput,
) -> tuple[list[str], list[str], list[list[int]]]:
    if data.kind != "contingency":
        raise ContingencyInputError(
            "Contingency table analysis is supported for Contingency tables."
        )
    columns = data.columns
    if not columns or columns[0].role != "label":
        raise ContingencyInputError("The first column must be the row-label column (role label).")
    if any(column.role != "value" for column in columns[1:]):
        raise ContingencyInputError(
            "Only the first column may be a row-label column; other columns must be counts."
        )
    if len(columns) < 3:
        raise ContingencyInputError("The table needs at least two count columns.")

    column_labels = [
        column.title.strip() or f"Column {position + 1}"
        for position, column in enumerate(columns[1:])
    ]
    row_labels: list[str] = []
    counts: list[list[int]] = []
    for row_index, row in enumerate(data.rows):
        label_raw = row[0] if row else None
        label = (label_raw or "").strip() or f"Row {row_index + 1}"
        row_labels.append(label)
        row_counts: list[int] = []
        for column_index in range(1, len(columns)):
            raw = row[column_index] if column_index < len(row) else None
            row_counts.append(_parse_count(raw, row_index=row_index, column_index=column_index))
        counts.append(row_counts)
    return row_labels, column_labels, counts


def expected_counts(counts: list[list[int]]) -> list[list[float]] | None:
    """Expected counts R_i * C_j / N, or None when any row or column total is zero."""
    if not counts:
        return None
    row_totals = [sum(row) for row in counts]
    column_totals = [
        sum(row[column_index] for row in counts) for column_index in range(len(counts[0]))
    ]
    grand_total = sum(row_totals)
    if (
        grand_total <= 0
        or any(total <= 0 for total in row_totals)
        or any(total <= 0 for total in column_totals)
    ):
        return None
    return [
        [
            row_totals[row_index] * column_totals[column_index] / grand_total
            for column_index in range(len(counts[0]))
        ]
        for row_index in range(len(counts))
    ]


def pearson_residuals(counts: list[list[int]], expected: list[list[float]]) -> list[list[float]]:
    """Pearson residuals (O - E) / sqrt(E), matching base R residuals(chisq.test())."""
    return [
        [
            (count - expected_value) / math.sqrt(expected_value)
            for count, expected_value in zip(row, expected_row, strict=True)
        ]
        for row, expected_row in zip(counts, expected, strict=True)
    ]


def _unavailable_chi(note: str, yates_correction: bool) -> ChiSquareResult:
    return ChiSquareResult(available=False, yates_correction=yates_correction, note=note)


def _unavailable_fisher(note: str) -> FisherExactResult:
    return FisherExactResult(available=False, note=note)


def _unavailable_effect(note: str) -> EffectEstimate:
    return EffectEstimate(available=False, note=note)


def _chi_square(counts: list[list[int]], params: ContingencyParams) -> ChiSquareResult:
    if len(counts) < 2 or len(counts[0]) < 2:
        return _unavailable_chi(
            "Chi-square test requires at least two rows and two columns.",
            params.yates_correction,
        )
    result = stats.chi2_contingency(counts, correction=params.yates_correction)
    statistic = float(result.statistic)
    p_value = float(result.pvalue)
    return ChiSquareResult(
        available=True,
        statistic=statistic if math.isfinite(statistic) else None,
        df=int(result.dof),
        p_value=p_value if math.isfinite(p_value) else None,
        yates_correction=params.yates_correction,
    )


def _fisher_exact(counts: list[list[int]]) -> FisherExactResult:
    if len(counts) != 2 or len(counts[0]) != 2:
        return _unavailable_fisher("Fisher exact test requires a 2 by 2 table.")
    table = [[counts[0][0], counts[0][1]], [counts[1][0], counts[1][1]]]
    _odds_ratio, p_value = stats.fisher_exact(table, alternative="two-sided")
    p = float(p_value)
    if not math.isfinite(p):
        return _unavailable_fisher("Fisher exact p-value is not finite.")
    return FisherExactResult(available=True, p_value=min(1.0, max(0.0, p)))


def _effect_estimate(
    counts: list[list[int]],
    *,
    kind: str,
    confidence_level: float,
) -> EffectEstimate:
    label = "Odds ratio" if kind == "odds_ratio" else "Relative risk"
    if len(counts) != 2 or len(counts[0]) != 2:
        return _unavailable_effect(f"{label} requires a 2 by 2 table.")
    a, b = counts[0]
    c, d = counts[1]
    if min(a, b, c, d) <= 0:
        return _unavailable_effect(f"{label} requires every cell to be greater than zero.")
    if kind == "odds_ratio":
        estimate = (a * d) / (b * c)
        variance = 1.0 / a + 1.0 / b + 1.0 / c + 1.0 / d
    else:
        risk_a = a / (a + b)
        risk_b = c / (c + d)
        estimate = risk_a / risk_b
        variance = 1.0 / a - 1.0 / (a + b) + 1.0 / c - 1.0 / (c + d)
    if variance <= 0.0 or estimate <= 0.0 or not math.isfinite(estimate):
        return _unavailable_effect(f"{label} is not computable for these counts.")
    z = float(stats.norm.ppf(1.0 - (1.0 - confidence_level) / 2.0))
    log_estimate = math.log(estimate)
    margin = z * math.sqrt(variance)
    return EffectEstimate(
        available=True,
        estimate=estimate,
        ci_lower=float(math.exp(log_estimate - margin)),
        ci_upper=float(math.exp(log_estimate + margin)),
    )


def format_statistic(value: float | None, digits: int = 6) -> str:
    if value is None or not math.isfinite(value):
        return "not available"
    if value == 0.0:
        return "0"
    if abs(value) < 0.0001:
        return f"{value:.3e}"
    return f"{value:.{digits}g}"


def format_p_value(value: float | None) -> str:
    if value is None or not math.isfinite(value):
        return "not available"
    if value < 0.0001:
        return f"{value:.3e}"
    return f"{value:.4f}"


def _build_checks(
    result: ContingencyResult,
) -> list[AssumptionCheck]:
    expected = result.expected
    if expected is None:
        expected_check = AssumptionCheck(
            name="Expected counts",
            status="not_applicable",
            detail="Expected counts are not available because a row or column total is zero.",
        )
    else:
        below = sum(1 for row in expected for value in row if value < 5.0)
        if below:
            expected_check = AssumptionCheck(
                name="Expected counts",
                status="warning",
                detail=f"{below} expected cell count(s) are below 5; chi-square may be unreliable.",
            )
        else:
            expected_check = AssumptionCheck(
                name="Expected counts",
                status="passed",
                detail="All expected counts are at least 5.",
            )
    rows = len(result.counts)
    columns = len(result.counts[0]) if result.counts else 0
    if rows == 2 and columns == 2:
        shape_check = AssumptionCheck(
            name="Two-by-two table",
            status="passed",
            detail="Fisher exact test, odds ratio, and relative risk are available for this table.",
        )
    else:
        shape_check = AssumptionCheck(
            name="Two-by-two table",
            status="not_applicable",
            detail="Fisher exact test, odds ratio, and relative risk require a 2 by 2 table.",
        )
    return [
        AssumptionCheck(
            name="Counts",
            status="passed",
            detail="All count cells are non-negative whole numbers.",
        ),
        expected_check,
        shape_check,
    ]


def _build_summary(result: ContingencyResult) -> str:
    rows = len(result.counts)
    columns = len(result.counts[0]) if result.counts else 0
    if result.expected is None or rows < 2 or columns < 2:
        reason = (
            "every row and column needs a positive total"
            if result.expected is None
            else "the table needs at least two rows and two columns"
        )
        return f"Contingency table analysis is not available: {reason}."
    parts: list[str] = []
    chi = result.chi_square
    alpha = result.params.alpha
    is_two_by_two = rows == 2 and columns == 2
    yates_text = (
        "with Yates correction"
        if is_two_by_two and result.params.yates_correction
        else "uncorrected"
    )
    if chi.available and chi.p_value is not None and chi.statistic is not None:
        rejected = chi.p_value <= alpha
        decision = (
            f"reject independence at alpha = {alpha}; there is evidence of an association."
            if rejected
            else (
                f"do not reject independence at alpha = {alpha}; "
                "there is no evidence of an association."
            )
        )
        parts.append(
            f"Chi-square test ({yates_text}, df = {chi.df}): "
            f"chi-square = {format_statistic(chi.statistic)}, "
            f"p = {format_p_value(chi.p_value)}; {decision}"
        )
    else:
        parts.append(f"Chi-square test is not available: {chi.note}")
    if result.fisher_exact.available and result.fisher_exact.p_value is not None:
        parts.append(f"Fisher exact two-sided p = {format_p_value(result.fisher_exact.p_value)}.")
    elif rows == 2 and columns == 2:
        parts.append(f"Fisher exact test is not available: {result.fisher_exact.note}")
    else:
        parts.append(
            "Fisher exact test, odds ratio, and relative risk are not available "
            "for tables larger than 2 by 2."
        )
    if rows == 2 and columns == 2:
        confidence_percent = format_statistic(result.params.confidence_level * 100.0)
        odds = result.odds_ratio
        risk = result.relative_risk
        if odds.available and odds.estimate is not None:
            parts.append(
                f"Sample odds ratio = {format_statistic(odds.estimate)} "
                f"({confidence_percent}% CI {format_statistic(odds.ci_lower)} to "
                f"{format_statistic(odds.ci_upper)})."
            )
        else:
            parts.append(f"Odds ratio is not available: {odds.note}")
        if risk.available and risk.estimate is not None:
            parts.append(
                f"Relative risk = {format_statistic(risk.estimate)} "
                f"({confidence_percent}% CI {format_statistic(risk.ci_lower)} to "
                f"{format_statistic(risk.ci_upper)})."
            )
        else:
            parts.append(f"Relative risk is not available: {risk.note}")
    return " ".join(parts)


def compute_contingency(data: ContingencyInput, params: ContingencyParams) -> ContingencyResult:
    """Run the contingency table analysis on a table snapshot."""
    row_labels, column_labels, counts = parse_contingency_input(data)
    row_totals = [sum(row) for row in counts]
    column_totals = [
        sum(counts[row_index][column_index] for row_index in range(len(counts)))
        for column_index in range(len(column_labels))
    ]
    grand_total = sum(row_totals)
    positive_totals = (
        grand_total > 0
        and all(total > 0 for total in row_totals)
        and all(total > 0 for total in column_totals)
    )
    if positive_totals:
        expected = expected_counts(counts)
        chi_square = _chi_square(counts, params)
        fisher_exact = _fisher_exact(counts)
        odds_ratio = _effect_estimate(
            counts, kind="odds_ratio", confidence_level=params.confidence_level
        )
        relative_risk = _effect_estimate(
            counts, kind="relative_risk", confidence_level=params.confidence_level
        )
    else:
        expected = None
        note = "Every row and column needs a positive total."
        chi_square = _unavailable_chi(note, params.yates_correction)
        fisher_exact = _unavailable_fisher(note)
        odds_ratio = _unavailable_effect(note)
        relative_risk = _unavailable_effect(note)
    result = ContingencyResult(
        table_id=data.table_id,
        table_name=data.table_name,
        kind=data.kind,
        params=params,
        row_labels=row_labels,
        column_labels=column_labels,
        counts=counts,
        row_totals=row_totals,
        column_totals=column_totals,
        grand_total=grand_total,
        expected=expected,
        chi_square=chi_square,
        fisher_exact=fisher_exact,
        odds_ratio=odds_ratio,
        relative_risk=relative_risk,
        checks=[],
        summary="",
    )
    result.checks = _build_checks(result)
    result.summary = _build_summary(result)
    return result


__all__ = [
    "ContingencyColumn",
    "ContingencyInput",
    "ContingencyInputError",
    "ContingencyParams",
    "ContingencyResult",
    "compute_contingency",
    "expected_counts",
    "format_p_value",
    "format_statistic",
    "parse_contingency_input",
    "pearson_residuals",
]
