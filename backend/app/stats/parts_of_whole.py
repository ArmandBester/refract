"""Parts-of-whole analysis: slice value, proportion, and percent of total.

Tables use a label column first and one non-negative numeric value column.
Rows with a blank label and a blank value are ignored. A blank label becomes
``Row N`` (N is the 1-based row number) and a blank value counts as zero.
Proportions match base R ``prop.table(x)`` (``x / sum(x)``) and percent is 100
times the proportion. A zero total makes proportions unavailable.
"""

from __future__ import annotations

import math

from app.stats.common import AssumptionCheck
from app.stats.parts_of_whole_models import (
    PartsOfWholeColumn,
    PartsOfWholeInput,
    PartsOfWholeInputError,
    PartsOfWholeParams,
    PartsOfWholeResult,
    PartsOfWholeRows,
    PartsOfWholeSlice,
)


def _validate_columns(columns: list[PartsOfWholeColumn]) -> None:
    roles = [column.role for column in columns]
    if len(columns) != 2 or roles[0] != "label" or roles[1] != "value":
        raise PartsOfWholeInputError(
            "Parts-of-whole tables need a label column first and exactly one value column."
        )


def _cell(row: list[str | None], index: int) -> str:
    value = row[index] if index < len(row) else None
    return "" if value is None else value.strip()


def _parse_value(text: str, row_index: int) -> float:
    if text == "":
        return 0.0
    try:
        value = float(text)
    except ValueError as exc:
        raise PartsOfWholeInputError(
            f"Value in row {row_index + 1} must be a non-negative number."
        ) from exc
    if not math.isfinite(value) or value < 0.0:
        raise PartsOfWholeInputError(f"Value in row {row_index + 1} must be a non-negative number.")
    return value


def parse_parts_of_whole_input(
    data: PartsOfWholeInput,
) -> tuple[list[tuple[str, float]], int]:
    """Return used (label, value) slices and the number of ignored blank rows."""
    if data.kind != "parts_of_whole":
        raise PartsOfWholeInputError(
            "Parts-of-whole analysis is supported for Parts-of-whole tables."
        )
    _validate_columns(data.columns)
    slices: list[tuple[str, float]] = []
    ignored = 0
    for row_index, row in enumerate(data.rows):
        label = _cell(row, 0) or f"Row {row_index + 1}"
        value_text = _cell(row, 1)
        if _cell(row, 0) == "" and value_text == "":
            ignored += 1
            continue
        slices.append((label, _parse_value(value_text, row_index)))
    return slices, ignored


def format_value(value: float) -> str:
    return f"{value:.6g}"


def format_percent(percent: float) -> str:
    return f"{percent:.4g}%"


def _build_checks(result: PartsOfWholeResult) -> list[AssumptionCheck]:
    checks = [
        AssumptionCheck(
            name="Non-negative values",
            status="passed",
            detail="Every slice value is a non-negative number.",
        )
    ]
    if result.rows.ignored_rows > 0:
        checks.append(
            AssumptionCheck(
                name="Complete rows",
                status="warning",
                detail=(
                    f"{result.rows.ignored_rows} row(s) with a blank label and value were ignored."
                ),
            )
        )
    else:
        checks.append(
            AssumptionCheck(
                name="Complete rows",
                status="passed",
                detail="Every row has a label or a value.",
            )
        )
    if result.available:
        checks.append(
            AssumptionCheck(
                name="Positive total",
                status="passed",
                detail="The total of all slice values is greater than zero.",
            )
        )
    else:
        checks.append(
            AssumptionCheck(
                name="Positive total",
                status="warning",
                detail="The slice values add up to zero, so percentages are unavailable.",
            )
        )
    checks.append(
        AssumptionCheck(
            name="Mutually exclusive parts",
            status="not_applicable",
            detail=(
                "Slices must be parts of one whole and not overlap. "
                "This cannot be verified automatically."
            ),
        )
    )
    return checks


def _build_summary(result: PartsOfWholeResult) -> str:
    if result.rows.used_rows == 0:
        return (
            "Parts-of-whole analysis is not available: the table has no rows with a label or value."
        )
    if not result.available:
        return (
            "Parts-of-whole analysis is not available: the slice values add up to zero, "
            "so no proportions can be computed."
        )
    parts = ", ".join(
        f"{slice_.label} = {format_value(slice_.value)} ({format_percent(slice_.percent or 0.0)})"
        for slice_ in result.slices
    )
    return (
        f"The total of {result.rows.used_rows} slice(s) is {format_value(result.total)}. "
        f"Slices: {parts}."
    )


def compute_parts_of_whole(
    data: PartsOfWholeInput, params: PartsOfWholeParams
) -> PartsOfWholeResult:
    """Compute each slice's proportion and percent of the total."""
    parsed, ignored = parse_parts_of_whole_input(data)
    total = sum(value for _label, value in parsed)
    available = total > 0.0
    slices = [
        PartsOfWholeSlice(
            label=label,
            value=value,
            proportion=value / total if available else None,
            percent=(value / total * 100.0) if available else None,
        )
        for label, value in parsed
    ]
    notes: list[str] = []
    if ignored > 0:
        notes.append(f"{ignored} row(s) with a blank label and value were ignored.")
    result = PartsOfWholeResult(
        table_id=data.table_id,
        table_name=data.table_name,
        kind=data.kind,
        params=params,
        available=available,
        total=total,
        rows=PartsOfWholeRows(
            total_rows=len(data.rows),
            used_rows=len(parsed),
            ignored_rows=ignored,
        ),
        slices=slices,
        notes=notes,
        checks=[],
        summary="",
    )
    result.checks = _build_checks(result)
    result.summary = _build_summary(result)
    return result


__all__ = [
    "PartsOfWholeColumn",
    "PartsOfWholeInput",
    "PartsOfWholeInputError",
    "PartsOfWholeParams",
    "PartsOfWholeResult",
    "compute_parts_of_whole",
    "format_percent",
    "format_value",
    "parse_parts_of_whole_input",
]
