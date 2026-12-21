"""Internal scene objects shared by graph builders."""

from __future__ import annotations

from dataclasses import dataclass

from app.stats.column_data import ParsedColumn
from app.stats.descriptive_models import ColumnStats


@dataclass(frozen=True)
class ColumnScene:
    """One table column's parsed values and validated descriptive statistics."""

    column_index: int
    title: str
    parsed: ParsedColumn
    stats: ColumnStats


@dataclass(frozen=True)
class XySeriesScene:
    """One Y column paired row-by-row with the table's X column.

    ``rows`` keeps the table's row order; an entry is ``None`` when the row was skipped.
    """

    column_index: int
    title: str
    rows: list[tuple[float, float] | None]
    missing: int
    non_numeric: int

    @property
    def points(self) -> list[tuple[float, float]]:
        return [point for point in self.rows if point is not None]


@dataclass(frozen=True)
class GroupedGroupScene:
    """One grouped bar category pooling the values of its replicate columns."""

    group_index: int
    title: str
    column_indices: list[int]
    values: list[float]
    missing: int
    non_numeric: int
    stats: ColumnStats


__all__ = ["ColumnScene", "GroupedGroupScene", "XySeriesScene"]
