"""Internal scene objects shared by column graph builders."""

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


__all__ = ["ColumnScene"]
