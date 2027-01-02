"""Parsing helpers for Mean/SD/N summary-statistic table entry.

A summary-mode column table stores one summary statistic per row for each
group column. Row 0 is the mean, row 1 is the standard deviation (or standard
error, selected by ``sd_kind``), and row 2 is the sample size.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field


@dataclass(frozen=True)
class SummaryColumn:
    """Parsed summary statistics for one group column."""

    title: str
    n: int | None
    mean: float | None
    sd: float | None
    sem: float | None
    notes: list[str] = field(default_factory=list)


def _cell(rows: list[list[str | None]], row_index: int, column_index: int) -> str | None:
    if row_index >= len(rows):
        return None
    row = rows[row_index]
    if column_index >= len(row):
        return None
    return row[column_index]


def _parse_float(value: str | None) -> float | None:
    if value is None or value.strip() == "":
        return None
    try:
        parsed = float(value.strip())
    except ValueError:
        return None
    if not math.isfinite(parsed):
        return None
    return parsed


def _parse_n(value: str | None) -> int | None:
    parsed = _parse_float(value)
    if parsed is None or parsed <= 0 or not parsed.is_integer():
        return None
    return int(parsed)


def parse_summary_columns(
    rows: list[list[str | None]],
    column_indices: list[int],
    titles: list[str] | None = None,
    *,
    sd_kind: str = "sd",
) -> list[SummaryColumn]:
    """Parse summary statistics from a summary-mode column table.

    ``sd_kind`` is ``"sd"`` when row 1 contains standard deviations and
    ``"sem"`` when it contains standard errors.
    """
    if sd_kind not in {"sd", "sem"}:
        raise ValueError("sd_kind must be 'sd' or 'sem'")
    if titles is None:
        titles = [f"Column {index + 1}" for index in column_indices]

    result: list[SummaryColumn] = []
    for title_index, column_index in enumerate(column_indices):
        title = titles[title_index] if title_index < len(titles) else f"Column {column_index + 1}"
        notes: list[str] = []
        mean = _parse_float(_cell(rows, 0, column_index))
        spread = _parse_float(_cell(rows, 1, column_index))
        n = _parse_n(_cell(rows, 2, column_index))

        if mean is None:
            notes.append("Mean is missing or not numeric.")
        if spread is None:
            notes.append("Spread is missing or not numeric.")
        if n is None:
            notes.append("Sample size is missing or not a positive integer.")

        if sd_kind == "sd":
            sd = spread
            sem = None if sd is None or n is None else sd / math.sqrt(n)
        else:
            sem = spread
            sd = None if sem is None or n is None else sem * math.sqrt(n)

        if sd is not None and sd < 0:
            notes.append("Standard deviation cannot be negative.")
            sd = None
            sem = None

        result.append(
            SummaryColumn(
                title=title,
                n=n,
                mean=mean,
                sd=sd,
                sem=sem,
                notes=notes,
            )
        )
    return result


__all__ = ["SummaryColumn", "parse_summary_columns"]
