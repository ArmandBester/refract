"""Parsing helpers shared by analyses that read one table column at a time."""

from __future__ import annotations

import math
from dataclasses import dataclass, field


@dataclass(frozen=True)
class ParsedColumn:
    """Numeric values from one column, with the original row indices."""

    values: list[float] = field(default_factory=list)
    row_indices: list[int] = field(default_factory=list)
    missing: int = 0
    non_numeric: int = 0


def cell_at(row: list[str | None], index: int) -> str | None:
    """Return a cell from a possibly short row."""
    return row[index] if index < len(row) else None


def classify_cell(raw: str | None) -> tuple[str, float | None]:
    """Classify one cell as missing, non_numeric, or value."""
    if raw is None or raw.strip() == "":
        return "missing", None
    try:
        value = float(raw.strip())
    except ValueError:
        return "non_numeric", None
    if not math.isfinite(value):
        return "non_numeric", None
    return "value", value


def parse_numeric_column(rows: list[list[str | None]], column_index: int) -> ParsedColumn:
    """Parse a column, ignoring missing and non-finite/non-numeric cells.

    A cell counts as missing when it is ``None`` or whitespace only. Any other cell
    that cannot be read as a finite float counts as non-numeric.
    """
    values: list[float] = []
    row_indices: list[int] = []
    missing = 0
    non_numeric = 0
    for row_index, row in enumerate(rows):
        kind, value = classify_cell(cell_at(row, column_index))
        if kind == "missing":
            missing += 1
        elif kind == "non_numeric" or value is None:
            non_numeric += 1
        else:
            values.append(value)
            row_indices.append(row_index)
    return ParsedColumn(
        values=values,
        row_indices=row_indices,
        missing=missing,
        non_numeric=non_numeric,
    )


def column_title(column: dict[str, object], index: int) -> str:
    """Return a column's title, falling back to its 1-based position."""
    title = column.get("title")
    return title if isinstance(title, str) else f"Column {index + 1}"


def power_of_two_scale(max_absolute: float) -> float:
    """Return a power of two near ``max_absolute`` for exact scaling.

    Dividing by a power of two only changes exponents, so ties and exact zeros
    are preserved while sums and squares cannot overflow.
    """
    if max_absolute <= 0.0:
        return 1.0
    _, exponent = math.frexp(max_absolute)
    return math.ldexp(1.0, min(exponent, 1023))


__all__ = [
    "ParsedColumn",
    "cell_at",
    "classify_cell",
    "column_title",
    "parse_numeric_column",
    "power_of_two_scale",
]
