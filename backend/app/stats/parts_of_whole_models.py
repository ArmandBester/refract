"""Pydantic models for parts-of-whole table analyses."""

from __future__ import annotations

from pydantic import BaseModel, Field

from app.stats.common import AssumptionCheck


class PartsOfWholeInputError(ValueError):
    """Raised when a table cannot be used for a parts-of-whole analysis."""


class PartsOfWholeColumn(BaseModel):
    title: str
    role: str = "value"
    group: str | None = None


class PartsOfWholeParams(BaseModel):
    """Explicit options for the parts-of-whole analysis (none yet)."""


class PartsOfWholeInput(BaseModel):
    table_id: int
    table_name: str
    kind: str
    columns: list[PartsOfWholeColumn]
    rows: list[list[str | None]]


class PartsOfWholeRows(BaseModel):
    total_rows: int
    used_rows: int
    ignored_rows: int


class PartsOfWholeSlice(BaseModel):
    label: str
    value: float
    proportion: float | None = None
    percent: float | None = None


class PartsOfWholeResult(BaseModel):
    table_id: int
    table_name: str
    kind: str
    params: PartsOfWholeParams
    available: bool
    total: float
    rows: PartsOfWholeRows
    slices: list[PartsOfWholeSlice]
    notes: list[str] = Field(default_factory=list)
    checks: list[AssumptionCheck]
    summary: str


__all__ = [
    "PartsOfWholeColumn",
    "PartsOfWholeInput",
    "PartsOfWholeInputError",
    "PartsOfWholeParams",
    "PartsOfWholeResult",
    "PartsOfWholeRows",
    "PartsOfWholeSlice",
]
