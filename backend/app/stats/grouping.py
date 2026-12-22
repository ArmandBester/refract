"""Shared grouping rules for Grouped tables.

Grouped tables use replicate columns: columns that share a non-blank ``group``
header are pooled into one group/category in first-appearance order, and each
ungrouped column is its own group. Both Grouped graphs and two-group analyses
use these helpers so the resolved groups stay consistent.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol

from app.stats.column_data import ParsedColumn, parse_numeric_column

__all__ = [
    "GroupedColumnLike",
    "ResolvedGroup",
    "parse_pooled_group",
    "resolve_grouped_columns",
]


class GroupedColumnLike(Protocol):
    title: str
    group: str | None


@dataclass(frozen=True)
class ResolvedGroup:
    key: tuple[str, int | str]
    title: str
    column_indices: tuple[int, ...]


def resolve_grouped_columns(columns: Sequence[GroupedColumnLike]) -> list[ResolvedGroup]:
    """Resolve replicate columns into first-appearance groups."""
    order: list[tuple[str, int | str]] = []
    titles_by_key: dict[tuple[str, int | str], str] = {}
    indices_by_key: dict[tuple[str, int | str], list[int]] = {}
    for index, column in enumerate(columns):
        label = column.group.strip() if column.group else ""
        if label:
            key: tuple[str, int | str] = ("group", label)
            title = label
        else:
            key = ("column", index)
            title = column.title if column.title.strip() else f"Column {index + 1}"
        if key not in titles_by_key:
            order.append(key)
            titles_by_key[key] = title
            indices_by_key[key] = []
        indices_by_key[key].append(index)
    return [
        ResolvedGroup(
            key=key,
            title=titles_by_key[key],
            column_indices=tuple(indices_by_key[key]),
        )
        for key in order
    ]


def parse_pooled_group(rows: list[list[str | None]], column_indices: Sequence[int]) -> ParsedColumn:
    """Pool valid numeric values from a group's replicate columns in column order."""
    values: list[float] = []
    row_indices: list[int] = []
    missing = 0
    non_numeric = 0
    for column_index in column_indices:
        parsed = parse_numeric_column(rows, column_index)
        values.extend(parsed.values)
        row_indices.extend(parsed.row_indices)
        missing += parsed.missing
        non_numeric += parsed.non_numeric
    return ParsedColumn(
        values=values,
        row_indices=row_indices,
        missing=missing,
        non_numeric=non_numeric,
    )
